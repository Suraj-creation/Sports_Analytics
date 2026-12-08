"""Compare a completed session to a source-bound published clip reference.

This is an offline diagnostic, not an inference driver or physical-accuracy
claim. Published human anchors may have draft temporal bindings. New CFR proxy
encodings are permitted only after verifying every decoded rational timestamp.
The whole clip, including between-rally predictions, is scored.
"""

from __future__ import annotations

import argparse
import inspect
import sqlite3
from collections import Counter
from contextlib import closing
from fractions import Fraction
from pathlib import Path

from bai_engine.schema import Event
from bai_engine.schema.events import current_view
from bai_engine.schema.session import Session, SessionStatus
from evaluation.tools.pipeline_repair_completion import decode_source_pts, verify_proxy
from evaluation.tools.production_external_reference_report import (
    _root_event_id,
    derive_binding,
    digest,
    extract_predictions,
    read,
    require,
    write_new,
)
from evaluation.tools.shot_benchmark import evaluate
from scripts.benchmarking.evaluate_rallies import Rally
from scripts.benchmarking.evaluate_rallies import evaluate as evaluate_rallies


def _read_session(data_dir: Path, sid: str) -> str:
    with closing(sqlite3.connect(f"{(data_dir / 'sessions.sqlite').as_uri()}?mode=ro&immutable=1", uri=True)) as conn:
        row = conn.execute("SELECT body FROM sessions WHERE session_id=?", (sid,)).fetchone()
    require(row is not None, "unknown session")
    return row[0]


def _read_events(path: Path) -> list[tuple[int, str]]:
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro&immutable=1", uri=True)) as conn:
        return conn.execute("SELECT seq,body FROM events ORDER BY seq").fetchall()


def _require_checkpointed(paths: tuple[Path, ...]) -> None:
    for path in paths:
        wal = path.with_name(path.name + "-wal")
        require(not wal.exists() or wal.stat().st_size == 0, "open/uncheckpointed SQLite WAL")


def _complete_grid(session: Session, reference: dict) -> dict:
    media = session.media
    require(session.status == SessionStatus.ANALYSED and media is not None, "completed session required")
    n = reference["media_n_frames"]
    require(session.analysed_frames == n and session.frontier_frame == n - 1, "incomplete session frontier")
    require(session.source.sha256 == reference["media_sha256"], "source checksum mismatch")
    require(
        reference["media_sha256"] == reference["proxy_sha256"],
        "reference must already be bound to the prepared clip as source; no arbitrary rebinding",
    )
    require(
        media.n_frames == n
        and all(getattr(media, key) == reference[key] for key in ("fps_num", "fps_den", "width", "height"))
        and not media.variable_frame_rate,
        "canonical grid differs from the published clip",
    )
    require(
        session.roster is not None and session.roster.match_format == reference["match_format"],
        "session format differs from published clip",
    )
    require(
        not session.roster.participants and not session.roster.teams,
        "this machine-only unbound clip evaluator must not consume a seeded roster",
    )
    require(
        reference["status"] == "draft"
        and reference["review"]["human_verified"] is False
        and reference["exhaustive"] is True,
        "published draft/reference scope must be preserved",
    )
    rate = Fraction(media.fps_num, media.fps_den)
    require(
        reference["window_frames"] == [0, n] and reference["window_s"] == [0, float(n / rate)],
        "whole clip reference window required",
    )
    for row in reference["shots"]:
        frame = row["frame_idx"]
        require(
            type(frame) is int and 0 <= frame < n and row["time_s"] == float(Fraction(frame, 1) / rate),
            "reference anchor frame/time mismatch",
        )
    return media.model_dump(mode="json")


def published_rally_intervals(full_reference: dict, documents: list[dict], live: list[Event]) -> dict:
    """Evaluate published interval proposals without guessing team or score identity.

    A partition can cover surrounding negative spans; its manually published
    interval is distinct from the partition bounds. Validate the exact full
    clip shot population and coordinate grid before using partition intervals.
    """
    n = full_reference["media_n_frames"]
    rate = Fraction(full_reference["fps_num"], full_reference["fps_den"])
    cursor, combined, truth, raw_rows = 0, [], [], []
    for document in sorted(documents, key=lambda d: d["window_frames"][0]):
        require(document["proxy_sha256"] == full_reference["media_sha256"], "partition media differs")
        require(document["reference_provenance"] == full_reference["reference_provenance"], "mixed provenance")
        require(
            all(document[k] == full_reference[k] for k in ("media_n_frames", "fps_num", "fps_den", "width", "height"))
            and document["status"] == "draft"
            and document["review"]["human_verified"] is False,
            "partition reference binding differs",
        )
        lo, hi = document["window_frames"]
        require(lo == cursor and lo < hi <= n, "gapped/overlapping partition")
        cursor = hi
        combined.extend(document["shots"])
        interval = document["published_rally_interval"]
        start, end = interval["start_frame"], interval["end_frame"]
        require(
            type(start) is int and type(end) is int and lo <= start < end <= hi,
            "invalid published rally interval",
        )
        truth.append(Rally(start, end, float(start / rate), float(end / rate)))
        raw_rows.append(
            {
                "window_id": document["window_id"],
                **interval,
                "published_outcome": document.get("published_rally_outcome"),
            }
        )
    require(cursor == n, "partitions do not cover complete clip")
    require(
        sorted(combined, key=lambda row: row["frame_idx"])
        == sorted(full_reference["shots"], key=lambda row: row["frame_idx"]),
        "partition shot population differs from frozen full-clip reference",
    )
    predicted = []
    for event in sorted((e for e in live if e.type == "rally_end"), key=lambda e: (e.frame_start, e.frame_end)):
        start, end = event.frame_start, event.frame_end
        require(0 <= start < end <= n, "invalid predicted rally interval")
        predicted.append(Rally(start, end, float(start / rate), float(end / rate)))
    metrics, comparison = evaluate_rallies(truth, predicted, float(rate))
    return {
        "scope": "published interval agreement; half-open comparator; draft alignment; not physical rally truth",
        "published_reference_rows": raw_rows,
        "metrics": metrics,
        "comparison": comparison,
    }


def evaluate_snapshot(
    data_dir: Path,
    sid: str,
    reference_path: Path,
    expected_reference_sha256: str,
    output: Path,
    *,
    partition_paths: tuple[Path, ...] = (),
    partition_binding: Path | None = None,
    expected_partition_binding_sha256: str | None = None,
) -> dict:
    """Read closed complete session and refuse mismatched/changed evidence."""
    data_dir = data_dir.resolve(strict=True)
    reference_path = reference_path.resolve(strict=True)
    output = output.resolve()
    require(sid.isalnum(), "invalid session ID")
    require(not output.exists() and data_dir not in output.parents, "new output outside session data required")
    catalogue = data_dir / "sessions.sqlite"
    event_path = data_dir / "sessions" / sid / "events.sqlite"
    # Closed, stable SQLite snapshots only; do not rely on database bytes while a
    # writer's uncheckpointed WAL contains the actual rows. Immutable mode also
    # avoids sqlite's usual side-effect of creating a shared-memory file.
    _require_checkpointed((catalogue, event_path))
    dependencies = {
        Path(inspect.getfile(f)).resolve()
        for f in (decode_source_pts, extract_predictions, evaluate, evaluate_rallies, current_view)
    }
    watches = {
        str(p): digest(p) for p in (catalogue, event_path, reference_path, Path(__file__), *sorted(dependencies))
    }
    require(watches[str(reference_path)] == expected_reference_sha256, "frozen reference checksum mismatch")
    reference = read(reference_path)
    source = data_dir / "media" / reference["media_sha256"] / "source.mp4"
    proxy = source.with_name("proxy.mp4")
    raw_session = _read_session(data_dir, sid)
    session = Session.model_validate_json(raw_session)
    require(session.session_id == sid, "session ID mismatch")
    media = _complete_grid(session, reference)
    watches.update({str(p): digest(p) for p in (source, proxy)})
    require(watches[str(source)] == reference["media_sha256"], "actual source bytes differ")
    times, _ = decode_source_pts(source, media)
    pts_receipt = verify_proxy(proxy, media, {}, times)
    require(pts_receipt["origin_rational_seconds"] == "0", "canonical origin must be zero")
    rows = _read_events(event_path)
    events = [Event.model_validate_json(body).with_seq(seq) for seq, body in rows]
    require(all(e.session_id == sid for e in events), "foreign event session")
    require(len({e.event_id for e in events}) == len(events), "duplicate event ID")
    require(
        not any(e.status.value == "human_verified" or e.provenance.model == "human" for e in events),
        "human-edited event ledger not eligible for machine-only diagnostic",
    )
    live = current_view(events)
    labels = derive_binding(reference, sid, watches[str(source)], watches[str(proxy)])
    predictions = extract_predictions(live, {e.event_id: e for e in events}, labels, _root_event_id)
    rate = Fraction(media["fps_num"], media["fps_den"])
    contact_scores = {
        str(tol): evaluate(labels, predictions, tolerance_s=float(Fraction(tol, 1) / rate), allow_draft=True)
        for tol in (1, 3, 6)
    }
    rally_scores = None
    if partition_paths:
        require(partition_binding is not None and expected_partition_binding_sha256, "partition hash binding required")
        binding_path = partition_binding.resolve(strict=True)
        watches[str(binding_path)] = digest(binding_path)
        require(watches[str(binding_path)] == expected_partition_binding_sha256, "partition-binding checksum mismatch")
        binding = read(binding_path)
        require(binding["proxy_sha256"] == reference["media_sha256"], "partition binding differs from source")
        require(
            {p.name for p in partition_paths} == set(binding["label_files_sha256"])
            and len(partition_paths) == len(binding["label_files_sha256"]),
            "partition population mismatch",
        )
        documents = []
        for path in partition_paths:
            path = path.resolve(strict=True)
            watches[str(path)] = digest(path)
            require(watches[str(path)] == binding["label_files_sha256"][path.name], "partition checksum mismatch")
            documents.append(read(path))
        rally_scores = published_rally_intervals(reference, documents, live)
    require(raw_session == _read_session(data_dir, sid) and rows == _read_events(event_path), "session changed")
    _require_checkpointed((catalogue, event_path))
    for path, expected in watches.items():
        require(digest(Path(path)) == expected, "input changed during evaluation: " + path)
    _require_checkpointed((catalogue, event_path))
    report = {
        "schema": "published-clip-completed-snapshot-v1",
        "scope": "whole completed clip, published anchors, draft alignment; not new inference or physical GT",
        "accuracy_claim_eligible": False,
        "session_id": sid,
        "input_files_sha256": watches,
        "canonical_timeline": pts_receipt,
        "contact_scores_by_tolerance_frames": contact_scores,
        "rally_agreement": rally_scores,
        "event_counts": dict(Counter(e.type for e in live)),
        "official_rally_candidates": sum(e.type == "rally_end" and e.payload.get("official") is True for e in live),
        "known_rally_winners": sum(e.type == "rally_end" and e.payload.get("winner") is not None for e in live),
        "point_events": sum(e.type == "point" for e in live),
        "winner_and_score_accuracy": {
            "value": None,
            "status": "unavailable_without_independent_team_identity_and_score_binding",
            "note": "Published winner/score snapshots and machine slot hypotheses are not interchangeable.",
        },
        "prediction_population": "all live contacts including provisional; no rally truth gate",
        "input_session": session.model_dump(mode="json"),
    }
    output.mkdir(parents=True, exist_ok=False)
    write_new(output / "reference_rebound.json", labels)
    write_new(output / "predictions.json", predictions)
    report["output_sha256"] = {p.name: digest(p) for p in output.iterdir()}
    write_new(output / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--session", required=True)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--reference-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--partition", action="append", type=Path, default=[])
    parser.add_argument("--partition-binding", type=Path)
    parser.add_argument("--partition-binding-sha256")
    args = parser.parse_args()
    evaluate_snapshot(
        args.data_dir,
        args.session,
        args.reference,
        args.reference_sha256,
        args.output,
        partition_paths=tuple(args.partition),
        partition_binding=args.partition_binding,
        expected_partition_binding_sha256=args.partition_binding_sha256,
    )


if __name__ == "__main__":
    main()
