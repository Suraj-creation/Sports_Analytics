from __future__ import annotations

from fractions import Fraction

import numpy as np

from bai_engine.schema import Event
from bai_engine.schema.events import EventStatus, Provenance
from evaluation.tools.render_pipeline_diagnostic import (
    LedgerReview,
    ObservedTrail,
    court_segments,
    observed_pose,
    observed_shuttle,
    render_frame,
)


def row(frame, *, epoch=1, association=None, raw=None, **extra):
    return {
        "f": frame,
        "sh": 0,
        "ce": epoch,
        "cs": "VALID",
        "sa": association,
        "s": raw,
        **extra,
    }


def association(frame, status="tracked", *, xy=(10, 20)):
    return {
        "frame_idx": frame,
        "status": "observed",
        "association_status": status,
        "epoch": 1,
        "hypothesis_id": 2,
        "selected_xy": xy,
    }


def event(kind, frame, *, status=EventStatus.PROVISIONAL, supersedes=None, payload=None):
    return Event(
        type=kind,
        frame_start=frame,
        frame_end=frame,
        pts_us=frame * 33333,
        session_id="REVIEWTEST",
        status=status,
        supersedes=supersedes,
        provenance=Provenance(model="test-fixture"),
        payload=payload or {},
    )


def test_pose_only_current_frame_coco():
    joints = [[20, 30, 0.9]] * 17
    assert observed_pose({"pf": 3, "k": joints}, 3).shape == (17, 3)
    assert observed_pose({"pf": 3, "k": joints}, 4) is None
    assert observed_pose({"pf": 3, "k": joints[:16]}, 3) is None


def test_raw_selected_and_no_fabricated_contact_track():
    raw, selected, why = observed_shuttle(row(3, raw=(20, 30)), 90, 80)
    assert raw == (20, 30) and selected is None and why == "no association evidence"
    raw, selected, _ = observed_shuttle(row(3, raw=(20, 30), association=association(3)), 90, 80)
    assert raw == (20, 30) and selected == (10, 20)
    stale = row(3, raw=(20, 30), association=association(2))
    assert observed_shuttle(stale, 90, 80)[1] is None
    rejected = row(3, raw=(20, 30), association={**association(3), "status": "ambiguous"})
    assert observed_shuttle(rejected, 90, 80)[1] is None
    assert observed_shuttle(row(1, raw=(np.inf, 10)), 90, 80)[0] is None


def test_observed_trail_breaks_when_gap_context_or_reacquisition():
    trail = ObservedTrail()
    assert trail.update(row(0, association=association(0)), (1, 2)) == [(1, 2)]
    assert trail.update(row(1, association=association(1)), (2, 3)) == [(1, 2), (2, 3)]
    assert trail.update(row(2), None) == []
    assert trail.update(row(3, association=association(3)), (3, 4)) == [(3, 4)]
    assert trail.update(row(4, association=association(4, "reacquisition")), (4, 5)) == [(4, 5)]
    assert trail.update(row(5, association=association(5), epoch=2), (5, 6)) == [(5, 6)]
    assert trail.update(row(6, association=association(6), r=True), (5, 6)) == []
    assert trail.update(row(7, association=association(7), cs="LOST"), (5, 6)) == []


def test_unassociated_raw_link_is_distinct_and_never_bridge():
    trail = ObservedTrail(raw_unassociated=True)
    assert trail.update(row(0), (1, 2)) == [(1, 2)]
    assert trail.update(row(1), (2, 3)) == [(1, 2), (2, 3)]
    assert trail.update(row(2, association=association(2)), (2, 3)) == []
    assert trail.update(row(3), None) == []
    assert trail.update(row(4), (1, 2)) == [(1, 2)]
    assert trail.update(row(6), (2, 3)) == [(2, 3)]


def test_matching_valid_geometry_not_airborne_homography():
    h = [[20, 0, 640], [0, 20, 360], [0, 0, 1]]
    calib = event("calibration", 0, payload={"cam_ref": 1, "H": h})
    r = row(2, g=np.eye(3).ravel().tolist())
    assert court_segments(r, 1, [calib], 1280, 720)
    assert not court_segments(r, 2, [calib], 1280, 720)
    assert not court_segments({**r, "cs": "REACQUIRING"}, 1, [calib], 1280, 720)
    assert not court_segments({**r, "r": True}, 1, [calib], 1280, 720)
    assert not court_segments({**r, "g": [0.0] * 9}, 1, [calib], 1280, 720)


def test_folded_ledger_excludes_retracted_and_unconfirmed_points():
    original = event("contact", 5)
    withdrawn = event("contact", 5, status=EventStatus.RETRACTED, supersedes=original.event_id)
    provisional = event("point", 6)
    valid = event("point", 7, status=EventStatus.CONFIRMED)
    ledger = LedgerReview([original, withdrawn, provisional, valid])
    assert ledger.at(5)[0] == []
    assert ledger.withdrawn[5] == [withdrawn]
    assert ledger.at(6)[-1] is None
    assert ledger.at(7)[-1] == valid


def test_frame_without_observation_does_not_invent_overlay():
    original = np.zeros((720, 1280, 3), dtype=np.uint8)
    annotated, counts = render_frame(
        original,
        row(0),
        None,
        LedgerReview([]),
        [],
        ObservedTrail(),
        ObservedTrail(raw_unassociated=True),
        Fraction(30),
    )
    assert annotated.shape == (720, 1800, 3)
    assert np.array_equal(annotated[:, :1280], original)
    assert counts["raw_shuttle_frames"] == counts["selected_shuttle_frames"] == 0
    assert counts["frames_with_court_outline"] == 0


def test_recent_candidate_display_never_moves_event_or_revives_retraction():
    old = event("contact", 5)
    keep = event("stroke", 10)
    withdrawn = event("contact", 5, status=EventStatus.RETRACTED, supersedes=old.event_id)
    ledger = LedgerReview([old, withdrawn, keep])
    assert ledger.recent_candidates(9) == []  # no future event or old retraction
    assert ledger.recent_candidates(11) == [keep]
    assert ledger.at(11)[0] == []  # the held display is not a new event
    assert ledger.recent_candidates(29) == []  # past the readability window
