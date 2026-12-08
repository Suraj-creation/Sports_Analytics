from dataclasses import replace
from pathlib import Path

import pytest
from synthetic_support import bind_labelled_synthetic_singles

from bai_badminton.engine import BadmintonMatchEngine, EngineConfig
from bai_badminton.events.match_phase import PhaseParams
from bai_badminton.testing.synth import make_match
from bai_engine.schema import Event, EventStatus, Provenance
from bai_engine.store import EventStore

WINNERS = ["P1", "P2", "P2", "P1", "P1", "P1", "P2", "P1"]


@pytest.fixture
def run(tmp_path: Path) -> tuple[BadmintonMatchEngine, EventStore, list[Event]]:
    m = make_match(WINNERS)
    store = EventStore(tmp_path / "e.sqlite", "S1")
    seen: list[Event] = []
    eng = BadmintonMatchEngine(
        "S1", EngineConfig(fps=m.fps, frame_width=1280, frame_height=720,
                           phase=PhaseParams(allow_heuristic_official=True)), store, emit=seen.extend
    )
    bind_labelled_synthetic_singles(eng)
    eng.set_calibration(0, m.homography)
    for ch in m.chunks:
        # The synthetic generator supplies current-image joints on every frame.
        # Give those actual fixture observations their canonical source stamps;
        # an unstamped pose must not support the initial launch/contact.
        frames = [
            replace(frame, persons=[replace(person, pose_frame_idx=frame.frame_idx) for person in frame.persons])
            for frame in ch.frames
        ]
        eng.ingest(replace(ch, frames=frames))
    eng.flush()
    return eng, store, seen


def test_rallies_points_and_score(run: tuple[BadmintonMatchEngine, EventStore, list[Event]]) -> None:
    eng, store, _ = run
    rallies = store.query(types=["rally_end"])
    assert len(rallies) == len(WINNERS)
    got = [r.payload["winner"] for r in rallies]
    assert got == WINNERS
    points = store.query(types=["point"])
    assert len(points) == len(WINNERS)
    final = eng.public_state()
    assert final["score"] == {"P1": WINNERS.count("P1"), "P2": WINNERS.count("P2")}
    assert final["server"] == WINNERS[-1]
    # every point cites its rally_end as evidence and parent
    ids = {r.event_id for r in rallies}
    assert all(p.parent_id in ids for p in points)


def test_contacts_and_strokes(run: tuple[BadmintonMatchEngine, EventStore, list[Event]]) -> None:
    _, store, _ = run
    contacts = store.query(types=["contact"])
    strokes = store.query(types=["stroke"])
    assert len(strokes) >= 0.8 * len(contacts) > 0
    assert all(c.status in (EventStatus.CONFIRMED, EventStatus.PROVISIONAL) for c in contacts)
    # each stroke references its contact
    cids = {c.payload.get("stroke_event_id") for c in contacts}
    assert sum(1 for s in strokes if s.event_id in cids) >= 0.8 * len(strokes)
    serves = [s for s in strokes if s.payload["is_serve"]]
    assert len(serves) == len(WINNERS)
    assert all(s.payload["serve_evidence"]["status"] == "estimated" for s in serves)


def test_unstamped_synthetic_pose_does_not_recover_service_launch(tmp_path: Path) -> None:
    m = make_match(["P1"])
    with EventStore(tmp_path / "unstamped.sqlite", "S1") as store:
        eng = BadmintonMatchEngine(
            "S1", EngineConfig(fps=m.fps, frame_width=1280, frame_height=720,
                               phase=PhaseParams(allow_heuristic_official=True)), store,
        )
        bind_labelled_synthetic_singles(eng)
        eng.set_calibration(0, m.homography)
        for chunk in m.chunks:
            eng.ingest(chunk)
        eng.flush()
        strokes = store.query(types=["stroke"])
        assert strokes
        assert not any(s.payload["is_serve"] for s in strokes)
        assert strokes[0].payload["serve_evidence"]["reason"] == "observed_incoming_flight"


def test_states_and_checkpoints(run: tuple[BadmintonMatchEngine, EventStore, list[Event]]) -> None:
    eng, store, _ = run
    snaps = store.states("match")
    assert len(snaps) == len(WINNERS)
    mid = snaps[3]
    assert store.state_at(mid.frame_idx + 1).state == mid.state  # type: ignore[union-attr]
    assert store.states("checkpoint")


def test_emit_callback_receives_seq(run: tuple[BadmintonMatchEngine, EventStore, list[Event]]) -> None:
    _, store, seen = run
    assert [e.seq for e in seen] == list(range(1, store.last_seq() + 1))


def test_analytics(run: tuple[BadmintonMatchEngine, EventStore, list[Event]]) -> None:
    eng, _, _ = run
    a = eng.analytics.to_public()
    assert a["rallies"] == len(WINNERS)
    assert a["players"]["P1"]["points_won"] == WINNERS.count("P1")
    # The synthetic stream supplies positions without per-frame camera-quality
    # or identity-continuity evidence, so physical movement remains unavailable.
    assert a["players"]["P1"]["distance_m"] is None
    assert eng.analytics.heatmaps.to_public("P1", "presence")["total"] == 0
    hl = eng.analytics.highlights(k=3)
    assert len(hl) <= 3


def test_winner_correction_refolds(run: tuple[BadmintonMatchEngine, EventStore, list[Event]]) -> None:
    eng, store, _ = run
    first = store.query(types=["rally_end"])[0]
    eng.correct_rally_winner(first.event_id, "P2", Provenance(model="human"))
    rallies = store.query(types=["rally_end"])
    assert rallies[0].payload["winner"] == "P2" and rallies[0].status is EventStatus.HUMAN_VERIFIED
    assert len(store.query(types=["point"])) == len(WINNERS)
    expect = ["P2", *WINNERS[1:]]
    assert eng.public_state()["score"] == {"P1": expect.count("P1"), "P2": expect.count("P2")}
    last_point = store.query(types=["point"])[-1]
    assert last_point.payload["state_after"]["score"] == eng.public_state()["score"]


def test_uncalibrated_rallies_have_unknown_winner(tmp_path: Path) -> None:
    m = make_match(["P1", "P2"])
    store = EventStore(tmp_path / "e.sqlite", "S1")
    eng = BadmintonMatchEngine("S1", EngineConfig(fps=m.fps, frame_width=1280, frame_height=720), store)
    for ch in m.chunks:
        eng.ingest(ch)
    eng.flush()
    rallies = store.query(types=["rally_end"])
    assert len(rallies) == 2
    assert all(r.payload["winner"] is None and r.payload["rule_check"] == "uncalibrated" for r in rallies)
    assert store.query(types=["point"]) == []


@pytest.mark.parametrize("end_reason", ["flush", "cut"])
def test_recording_ending_mid_rally_does_not_award_a_point(tmp_path: Path, end_reason: str) -> None:
    from dataclasses import replace

    from bai_badminton.perception_types import ChunkPerception
    from bai_badminton.testing.synth import make_rally, to_frames

    rally = make_rally(n_shots=10)
    # The shuttle is still in flight; neither a landing nor a scored outcome is observed.
    frames = to_frames(rally, 0)[:190]
    if end_reason == "cut":
        frames[-1] = replace(frames[-1], replay=True)
    store = EventStore(tmp_path / "partial.sqlite", "S1")
    eng = BadmintonMatchEngine("S1", EngineConfig(fps=30, frame_width=1280, frame_height=720), store)
    eng.set_calibration(0, rally.homography)
    eng.ingest(ChunkPerception(start=0, end=len(frames) - 1, frames=frames))
    eng.flush()
    ends = store.query(types=["rally_end"])
    assert len(ends) == 1 and ends[0].payload["end_reason"] == end_reason
    assert ends[0].payload["winner"] is None
    assert ends[0].payload["outcome"] == "unknown"
    assert ends[0].payload["rule_check"] == "incomplete_rally"
    assert store.query(types=["point"]) == []
    assert eng.public_state()["score"] == {"P1": 0, "P2": 0}


def test_cancelled_short_rally_retracts_contacts_and_strokes(tmp_path: Path) -> None:
    from bai_badminton.perception_types import ChunkPerception
    from bai_badminton.testing.synth import make_rally, to_frames

    r = make_rally(n_shots=3, shot_frames=12, lead_in=30, tail=60)  # ~1.2 s of play < 2 s minimum
    frames = to_frames(r, 0)
    store = EventStore(tmp_path / "e.sqlite", "S1")
    eng = BadmintonMatchEngine("S1", EngineConfig(fps=30, frame_width=1280, frame_height=720), store)
    eng.set_calibration(0, r.homography)
    eng.ingest(ChunkPerception(start=0, end=len(frames) - 1, frames=frames))
    eng.flush()
    assert store.query(types=["rally_end"]) == []
    assert store.query(types=["contact"]) == []
    assert store.query(types=["stroke"]) == [], "strokes of a cancelled rally must be retracted"


def _stroke_speeds(tmp_path: Path, name: str, *, ocr: bool) -> dict[int, float | None]:
    from bai_badminton.perception_types import ScoreReading

    m = make_match(WINNERS, fps=60.0)  # a 4 s OCR wait is 240 frames: longer than the ~150-frame window
    store = EventStore(tmp_path / f"{name}.sqlite", "S1")
    eng = BadmintonMatchEngine("S1", EngineConfig(fps=m.fps, frame_width=1280, frame_height=720), store)
    bind_labelled_synthetic_singles(eng)
    eng.set_calibration(0, m.homography)
    if ocr:
        eng.on_ocr(ScoreReading(frame_idx=0, rows=(("A", 0), ("B", 0)), conf=0.9))
    for ch in m.chunks:
        eng.ingest(ch)
    eng.flush()
    return {s.frame_start: s.payload.get("speed_px_s") for s in store.query(types=["stroke"])}


def test_late_classification_reads_the_right_shuttle_samples(tmp_path: Path) -> None:
    """Regression ("index -235 is out of bounds for axis 0 with size 135"): once the scoreboard OCR has
    spoken a rally is only finalised ``ocr_wait_s`` after it ends, by which time the shuttle window has
    moved on.  The last stroke's post-contact kinematics were read at a *negative* index — a crash when
    the index outran the window, silent wrap-around garbage when it did not.  Speed is a property of the
    shuttle track, so it must not depend on when the stroke happens to be classified."""
    prompt = _stroke_speeds(tmp_path, "prompt", ocr=False)
    late = _stroke_speeds(tmp_path, "late", ocr=True)
    assert prompt.keys() == late.keys() and prompt
    for f, v in prompt.items():
        assert late[f] == pytest.approx(v, rel=1e-6), f"stroke at frame {f}"


def test_missing_shuttle_kinematics_are_persisted_as_unknown(tmp_path: Path) -> None:
    m = make_match(["P1", "P2"])
    store = EventStore(tmp_path / "missing-kinematics.sqlite", "S1")
    eng = BadmintonMatchEngine("S1", EngineConfig(fps=m.fps, frame_width=1280, frame_height=720), store)
    bind_labelled_synthetic_singles(eng)
    eng.set_calibration(0, m.homography)
    eng._post_contact_kinematics = lambda frame, next_frame=None: (None, None)
    for chunk in m.chunks:
        eng.ingest(chunk)
    eng.flush()
    strokes = [event for event in store.query(types=["stroke"]) if not event.payload["is_serve"]]
    assert strokes
    assert all(event.payload["stroke"] == "unknown" for event in strokes)
    assert all(event.confidence is None and event.band.value == "unknown" for event in strokes)
    assert all(event.payload["classification_abstention_reason"] == "missing_required_evidence" for event in strokes)


def test_interpolated_shuttle_points_do_not_supply_shot_speed(tmp_path: Path) -> None:
    import numpy as np

    from bai_badminton.perception.shuttle_post import Track

    store = EventStore(tmp_path / "interpolated.sqlite", "S1")
    eng = BadmintonMatchEngine("S1", EngineConfig(fps=30, frame_width=1280, frame_height=720), store)
    track = Track.from_arrays(np.arange(6, dtype=float) * 10, np.arange(6, dtype=float), np.ones(6, dtype=bool))
    track.interp[1:] = True
    eng._shuttle_around = lambda frame: (track, 0)
    assert eng._post_contact_kinematics(0) == (None, None)


def test_contacts_and_strokes_retain_track_at_contact_frame(tmp_path: Path) -> None:
    from bai_engine.schema import TrackObject

    m = make_match(["P1", "P2"])
    store = EventStore(tmp_path / "track-provenance.sqlite", "S1")
    eng = BadmintonMatchEngine("S1", EngineConfig(fps=m.fps, frame_width=1280, frame_height=720), store)
    bind_labelled_synthetic_singles(eng)
    eng.set_calibration(0, m.homography)
    tracks = {}
    for chunk in m.chunks:
        eng.ingest(chunk)
        for sample in eng.drain_tracks():
            if sample.obj == TrackObject.PLAYER:
                tracks[(sample.frame_idx, sample.player_id)] = sample.track_id
    eng.flush()
    strokes = store.query(types=["stroke"])
    assert strokes
    for stroke in strokes:
        if stroke.actors.player_id is None:
            assert stroke.actors.track_id is None
            continue
        expected = tracks[(stroke.frame_start, stroke.actors.player_id)]
        assert stroke.actors.track_id == expected
        contact = store.get(stroke.payload["contact_event_id"])
        assert contact is not None and contact.actors.track_id == expected
