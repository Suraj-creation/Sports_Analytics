"""Controls for the opt-in pre-NMS sampled-motion eligibility policy."""

import json

import numpy as np
import pytest

from bai_badminton.components import DomainContext, register_domain_components
from bai_badminton.events.contact import ContactResolvedMotionGuard, detect_contacts, score_frame
from bai_badminton.observations import PlayerSeries, WindowObs
from bai_badminton.perception.shuttle_post import Track
from bai_badminton.perception_types import RacketObservation
from bai_badminton.rules.bwf import MatchConfig
from bai_engine.components import ComponentRegistry
from bai_engine.trace import trace_session


def window(before, after, *, n_players=1, scale=1.0):
    xy = np.array([np.array(before if i <= 4 else after) * (i - 4) for i in range(9)]) * scale
    players = {}
    for index in range(n_players):
        player = PlayerSeries.empty(9)
        player.bbox[:] = np.array([-10, -15, 10, 85]) * scale + np.array([index * 300, 0, index * 300, 0]) * scale
        players[str(index)] = player
    return WindowObs(100, 30, Track.from_arrays(xy[:, 0], xy[:, 1], np.ones(9, bool)), players)


@pytest.mark.parametrize("value", [0.0, -1.0, float("nan"), float("inf"), True])
def test_invalid_cell_scale_refused(value):
    with pytest.raises(ValueError):
        ContactResolvedMotionGuard(value)


def test_small_motion_turn_not_a_resolved_impact_candidate():
    w = window((0.8, -0.2), (-1.0, 0.3))
    assert detect_contacts(w, enforce_alternation=False)
    assert detect_contacts(w, enforce_alternation=False, motion_guard=ContactResolvedMotionGuard(2.5)) == []


def test_fresh_equipment_overlap_is_not_discarded_for_slow_motion():
    w = window((0.8, -0.2), (-1.0, 0.3))
    w.players["0"].racket[4] = RacketObservation((0, 0), (10, 12), 0.0, 0.9, 9)
    guarded = detect_contacts(w, enforce_alternation=False, motion_guard=ContactResolvedMotionGuard(2.5))
    assert [c.frame for c in guarded] == [104]
    assert guarded[0].evidence.inputs.review is None
    assert guarded[0].scores["racket_overlap"] == 1
    assert guarded[0].evidence.impact.reliability.value != "confirmed"


@pytest.mark.parametrize("n_players", [1, 4])
def test_fast_launch_preserves_baseline_numerical_score_and_candidates(n_players):
    w = window((0.6, 0), (10, 0), n_players=n_players)
    baseline = detect_contacts(w, enforce_alternation=False)
    guarded = detect_contacts(w, enforce_alternation=False, motion_guard=ContactResolvedMotionGuard(2.5))
    assert baseline
    assert [(c.frame, c.player_id, c.p) for c in guarded] == [(c.frame, c.player_id, c.p) for c in baseline]
    assert guarded[0].scores["proximity_candidates"] == n_players
    assert guarded[0].evidence.inputs.observation_status is None


@pytest.mark.parametrize("scale", [0.5, 1.0, 2.0])
def test_cell_scale_is_in_analysis_pixels_and_partition_invariant(scale):
    w = window((10, -2), (-12, 3), scale=scale)
    policy = ContactResolvedMotionGuard(2.5 * scale)
    kwargs = {"enforce_alternation": False, "motion_guard": policy}
    full = detect_contacts(w, **kwargs)
    partitioned = detect_contacts(w, start=0, stop=4, **kwargs) + detect_contacts(w, start=4, **kwargs)
    baseline = detect_contacts(w, enforce_alternation=False)
    assert len(full) == 1
    assert [c.frame for c in full] == [c.frame for c in baseline]
    assert [(c.frame, c.p) for c in full] == [(c.frame, c.p) for c in partitioned]


def test_current_observation_and_scene_barrier_not_relaxed():
    w = window((10, -2), (-12, 3))
    w.shuttle.interp[4] = True
    assert score_frame(w, 4) is None
    guarded = detect_contacts(w, motion_guard=ContactResolvedMotionGuard(2.5), enforce_alternation=False)
    assert all(c.frame != 104 for c in guarded)
    w.shuttle.interp[4] = False
    w.break_before[4] = True
    assert score_frame(w, 4) is None


def test_pre_nms_trace_reports_rejected_retained_and_missing_rows_without_changing_results(tmp_path):
    slow = window((0.8, -0.2), (-1.0, 0.3))
    fast = window((10, -2), (-12, 3))
    guard = ContactResolvedMotionGuard(2.5)
    kwargs = {"enforce_alternation": False, "motion_guard": guard}
    untraced = detect_contacts(fast, **kwargs)
    with trace_session(tmp_path, "test", "a" * 64):
        assert detect_contacts(slow, **kwargs) == []
        observed = detect_contacts(fast, **kwargs)
    assert [(c.frame, c.p) for c in untraced] == [(c.frame, c.p) for c in observed]
    records = [json.loads(row) for path in tmp_path.glob("*.jsonl") for row in path.read_text().splitlines()]
    assert records and all(r["source_sha256"] == "a" * 64 for r in records)
    decisions = [d for r in records for d in r["attributes"]["decisions"]]
    assert {d["reason"] for d in decisions} >= {"motion_at_or_below_cell_without_racket", "resolved_motion"}
    assert any(d["reason"] == "no_current_motion_candidate" for d in decisions)


@pytest.mark.parametrize(("discipline", "n_players"), [("singles", 2), ("doubles", 4)])
def test_registered_guard_adds_sensitivity_without_changing_peaks_or_provenance(discipline, n_players):
    registry = ComponentRegistry()
    register_domain_components(registry)
    context = DomainContext(30.0, 1280, 720, MatchConfig(discipline=discipline))
    sensitivity = 2.5 / np.sqrt(12)
    handle = registry.create(
        "contact",
        "contact-resolved-motion-evidence-v1",
        context=context,
        configuration={"params": {"observation_cell_px": 2.5, "spatial_sigma_px": sensitivity}},
        match_format=discipline,
    )
    fast = window((10, -2), (-12, 3), n_players=n_players)
    baseline = detect_contacts(fast, motion_guard=ContactResolvedMotionGuard(2.5), enforce_alternation=False)
    actual = handle.instance.detect(fast, enforce_alternation=False)
    assert baseline and [(c.frame, c.p, c.scores) for c in actual] == [(c.frame, c.p, c.scores) for c in baseline]
    assert actual[0].evidence.inputs.motion.spatial_sigma_px == sensitivity
    assert actual[0].evidence.inputs.observation_status is None
    assert actual[0].evidence.impact.reliability.value == "insufficient"
    assert handle.instance.detect(window((0.8, -0.2), (-1.0, 0.3)), enforce_alternation=False) == []
