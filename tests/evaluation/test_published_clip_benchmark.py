"""Published clip timings are scored without forcing identities or rebinding bytes."""

import hashlib
import json
import sqlite3

import pytest

from bai_engine.schema import Event, EventStatus, Provenance
from bai_engine.schema.session import MediaInfo, ParticipantRoster, Session, SessionStatus, Source, SourceKind
from evaluation.tools import published_clip_benchmark as benchmark


def event(kind, start, end=None, **payload):
    return Event(
        session_id="NEW",
        type=kind,
        frame_start=start,
        frame_end=start if end is None else end,
        pts_us=start * 1_000_000 // 30,
        status=EventStatus.CONFIRMED,
        provenance=Provenance(model="test"),
        payload=payload,
    )


def fixture(tmp_path, monkeypatch):
    source_bytes, proxy_bytes = b"frozen input", b"new encoding"
    sha = hashlib.sha256(source_bytes).hexdigest()
    media = tmp_path / "media" / sha
    media.mkdir(parents=True)
    (media / "source.mp4").write_bytes(source_bytes)
    (media / "proxy.mp4").write_bytes(proxy_bytes)
    session = Session(
        session_id="NEW",
        title="fixture",
        source=Source(kind=SourceKind.UPLOAD, uri="source.mp4", sha256=sha),
        roster=ParticipantRoster(match_format="doubles"),
        media=MediaInfo(fps_num=30, fps_den=1, n_frames=30, width=1280, height=720, duration_us=1_000_000),
        analysed_frames=30,
        frontier_frame=29,
        status=SessionStatus.ANALYSED,
    )
    with sqlite3.connect(tmp_path / "sessions.sqlite") as conn:
        conn.execute("CREATE TABLE sessions (session_id TEXT, body TEXT)")
        conn.execute("INSERT INTO sessions VALUES (?,?)", ("NEW", session.model_dump_json()))
    directory = tmp_path / "sessions" / "NEW"
    directory.mkdir(parents=True)
    contact = event("contact", 10)
    provisional = event("contact", 25).model_copy(update={"status": EventStatus.PROVISIONAL})
    events = [
        contact,
        event("stroke", 10, stroke="smash", contact_event_id=contact.event_id),
        event("rally_end", 5, 20),
        provisional,
    ]
    with sqlite3.connect(directory / "events.sqlite") as conn:
        conn.execute("CREATE TABLE events (seq INTEGER, body TEXT)")
        conn.executemany("INSERT INTO events VALUES (?,?)", [(i, e.model_dump_json()) for i, e in enumerate(events, 1)])
    reference = {
        "schema_version": 1,
        "session_id": "OLD",
        "media_sha256": sha,
        "proxy_sha256": sha,
        "timebase": "canonical_media_seconds",
        "window_s": [0, 1.0],
        "window_frames": [0, 30],
        "fps_num": 30,
        "fps_den": 1,
        "width": 1280,
        "height": 720,
        "media_n_frames": 30,
        "match_format": "doubles",
        "status": "draft",
        "split": "diagnostic",
        "exhaustive": True,
        "review": {"human_verified": False},
        "reference_provenance": {"origin": "test"},
        "shots": [{"time_s": 10 / 30, "frame_idx": 10, "family": "smash", "player_id": "A", "team_id": "AB"}],
    }
    path = tmp_path / "reference.json"
    path.write_text(json.dumps(reference))

    def decoded(source, grid):
        assert source == media / "source.mp4"
        assert grid["n_frames"] == 30
        return [i / 30 for i in range(30)], []

    def verified(proxy, grid, decisions, times):
        assert proxy == media / "proxy.mp4" and not decisions and len(times) == 30
        return {"frames_decoded": 30, "source_proxy_full_rational_pts_equal": True, "origin_rational_seconds": "0"}

    monkeypatch.setattr(benchmark, "decode_source_pts", decoded)
    monkeypatch.setattr(benchmark, "verify_proxy", verified)
    return session, path, reference, events


def test_completed_snapshot_reencoded_proxy_and_all_live_contacts(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    _, path, _, _ = fixture(data, monkeypatch)
    original = path.read_bytes()
    result = benchmark.evaluate_snapshot(data, "NEW", path, benchmark.digest(path), tmp_path / "result")
    assert path.read_bytes() == original
    metrics = result["contact_scores_by_tolerance_frames"]["3"]
    assert set(result["contact_scores_by_tolerance_frames"]) == {"1", "3", "6"}
    assert result["contact_scores_by_tolerance_frames"]["1"]["tolerance_s"] == pytest.approx(1 / 30)
    assert metrics["truth_count"] == 1
    # Keep the provisional, out-of-rally prediction as an extra.
    assert metrics["matched"] == 1 and metrics["false_positives"] == 1
    assert metrics["team_attribution"]["unresolved"] == 1
    assert result["winner_and_score_accuracy"]["value"] is None
    assert result["accuracy_claim_eligible"] is False
    rebound = json.loads((tmp_path / "result/reference_rebound.json").read_text())
    assert rebound["media_sha256"] != rebound["proxy_sha256"]
    assert rebound["shots"] == json.loads(original)["shots"]
    with pytest.raises(ValueError, match="new output"):
        benchmark.evaluate_snapshot(data, "NEW", path, benchmark.digest(path), tmp_path / "result")


def test_frozen_hash_and_pts_are_required(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    _, path, _, _ = fixture(data, monkeypatch)
    with pytest.raises(ValueError, match="checksum"):
        benchmark.evaluate_snapshot(data, "NEW", path, "0" * 64, tmp_path / "bad")
    monkeypatch.setattr(benchmark, "verify_proxy", lambda *_: {"origin_rational_seconds": "1"})
    with pytest.raises(ValueError, match="origin"):
        benchmark.evaluate_snapshot(data, "NEW", path, benchmark.digest(path), tmp_path / "bad")
    assert not (tmp_path / "bad").exists()


def test_uncheckpointed_database_refused(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    _, path, _, _ = fixture(data, monkeypatch)
    wal = data / "sessions.sqlite-wal"
    wal.write_bytes(b"uncheckpointed changes")
    with pytest.raises(ValueError, match="uncheckpointed"):
        benchmark.evaluate_snapshot(data, "NEW", path, benchmark.digest(path), tmp_path / "result")
    assert wal.read_bytes() == b"uncheckpointed changes"
    assert not (tmp_path / "result").exists()


def test_incomplete_session_and_seeded_roster_rejected(tmp_path, monkeypatch):
    session, _, reference, _ = fixture(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="incomplete"):
        benchmark._complete_grid(session.model_copy(update={"analysed_frames": 29}), reference)
    roster = ParticipantRoster.model_validate({"match_format": "doubles", "teams": [{"team_id": "AB"}]})
    with pytest.raises(ValueError, match="seeded roster"):
        benchmark._complete_grid(session.model_copy(update={"roster": roster}), reference)


def test_rally_reference_uses_manual_intervals_not_partition_extent(tmp_path, monkeypatch):
    _, _, labels, events = fixture(tmp_path, monkeypatch)
    partition = {
        **labels,
        "window_id": "first",
        "published_rally_interval": {"start_frame": 5, "end_frame": 20},
        "published_rally_outcome": {"source_point_winner": "AB"},
    }
    report = benchmark.published_rally_intervals(labels, [partition], events)
    assert report["metrics"]["detection"]["f1"] == 1
    assert report["published_reference_rows"][0]["start_frame"] == 5
    mismatch = {**partition, "shots": []}
    with pytest.raises(ValueError, match="shot population"):
        benchmark.published_rally_intervals(labels, [mismatch], events)
    gap = {**partition, "window_frames": [1, 30]}
    with pytest.raises(ValueError, match="gapped"):
        benchmark.published_rally_intervals(labels, [gap], events)
