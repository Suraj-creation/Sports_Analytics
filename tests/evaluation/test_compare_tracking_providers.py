"""Synthetic common-input tracker shadow tests, no models or media."""
import copy
import hashlib
import json

import numpy as np
import pytest

from bai_badminton.perception.players import PlayerTracker
from evaluation.tools.compare_tracking_providers import (
    ALGORITHMS,
    ORIGIN,
    audit_roi_projection,
    compare,
    parse_updates,
    validate_capture_receipt,
    validate_worker_binding,
)


def captures():
    rows = []
    for epoch, base in ((0, 0), (1, 45)):
        tracker = PlayerTracker(30)
        for offset in (0, 3, 4, 7, 12):
            frame = base + offset
            boxes = [[10.0 + offset, 10.0, 30.0 + offset, 50.0], [50.0 - offset, 5.0, 70.0 - offset, 45.0]]
            if offset == 4:
                boxes = []
            elif offset == 7:
                boxes = boxes[:1]
            scores = [0.9] * len(boxes)
            observed = tracker.update(np.asarray(boxes, float).reshape(-1, 4), np.asarray(scores, float), frame)
            rows.append(dict(
                origin=ORIGIN, epoch=epoch, frame_idx=frame, fps=30, boxes=boxes, scores=scores,
                baseline=[[tid, box.tolist(), score] for tid, box, score in observed],
            ))
    return rows


def test_same_inputs_preserve_production_output_and_repeated_alternative_outputs():
    rows = captures()
    before = copy.deepcopy(rows)
    metrics = compare(parse_updates(rows), repeats=2)
    assert rows == before
    assert set(metrics) == set(ALGORITHMS)
    assert metrics["production_bytetrack"]["baseline_capture_exact"] is True
    relative = metrics["production_bytetrack"]["baseline_relative_association"]
    assert relative["only_baseline_assigned"] == relative["only_candidate_assigned"] == 0
    assert relative["baseline_episodes_with_multiple_candidate_episodes"] == 0
    assert relative["candidate_episodes_with_multiple_baseline_episodes"] == 0
    assert relative["physical_identity_truth"] is False
    for result in metrics.values():
        assert result["exact_repeat_parity"] is True
        assert result["HOTA"] is None and result["IDF1"] is None
        assert result["unique_current_box_rows"] == result["assigned_rows"]
        assert result["update_ms"]["sample_count"] == len(rows) * 2
        assert result["outputs"][2]["assigned"] == ()
        assert result["outputs"][7]["assigned"] == ()


@pytest.mark.parametrize("field,value", [
    ("origin", "post_tracker_boxes"),
    ("fps", float("nan")),
    ("epoch", -1),
    ("frame_idx", 0.5),
    ("boxes", [[0, 0, 0, 1]]),
    ("scores", [True, 0.9]),
])
def test_reject_invalid_or_nonfresh_tracker_inputs(field, value):
    rows = captures()
    rows[0][field] = value
    with pytest.raises(ValueError):
        parse_updates(rows)


def test_reject_reordered_updates_and_mismatched_production_output():
    rows = captures()
    with pytest.raises(ValueError, match="strictly increasing"):
        parse_updates([rows[1], rows[0]])
    rows[0]["baseline"] = []
    with pytest.raises(ValueError, match="production tracker output differs"):
        compare(parse_updates(rows), repeats=2)


def test_duplicate_detector_geometry_is_not_claimed_unique():
    tracker = PlayerTracker(30)
    boxes = [[10.0, 10.0, 30.0, 50.0]] * 2
    scores = [0.9, 0.8]
    output = tracker.update(np.asarray(boxes, float), np.asarray(scores, float), 0)
    rows = [dict(
        origin=ORIGIN, epoch=0, frame_idx=0, fps=30, boxes=boxes, scores=scores,
        baseline=[[tid, box.tolist(), score] for tid, box, score in output],
    )]
    result = compare(parse_updates(rows), repeats=2)["production_bytetrack"]
    assert result["assigned_rows"] == 2
    assert result["unique_current_box_rows"] == 0
    assert result["duplicate_current_box_rows"] == 2


def test_shadow_requires_complete_source_bound_worker():
    updates = parse_updates(captures())
    primary = dict(sha256="source", frames=60, session_id="recording", fps_num=30, fps_den=1)
    worker = dict(
        status="complete", input_and_models_unchanged=True, primary_manifest_sha256="manifest",
        session_id="recording", state={
            "source": {"sha256": "source"}, "status": "analysed",
            "analysed_frames": 60, "frontier_frame": 59,
        },
    )
    validate_worker_binding(primary, worker, "manifest", b"capture", updates, "source")
    for changed in ("status", "input_and_models_unchanged", "primary_manifest_sha256", "session_id"):
        with pytest.raises(ValueError, match="completed source-bound"):
            validate_worker_binding(primary, {**worker, changed: None}, "manifest", b"capture", updates, "source")
    with pytest.raises(ValueError, match="FPS"):
        validate_worker_binding({**primary, "fps_num": 25}, worker, "manifest", b"capture", updates, "source")


def test_capture_receipt_exactly_binds_worker_capture_and_primary():
    updates = parse_updates(captures())
    primary, worker, capture = b"primary", json.dumps({"source_manifest_sha256": "source"}).encode(), b"capture"
    digest = lambda data: hashlib.sha256(data).hexdigest()  # noqa: E731
    receipt = {
        "status": "complete",
        "primary_manifest_sha256": digest(primary),
        "worker_manifest_sha256": digest(worker),
        "tracker_capture_sha256": digest(capture),
        "tracker_capture_rows": len(updates),
        "implementation_source_manifest_sha256": "source",
    }
    validate_capture_receipt(receipt, primary, worker, capture, updates)
    with pytest.raises(ValueError, match="does not bind"):
        validate_capture_receipt(receipt, primary, worker, b"changed", updates)


def test_projection_audit_counts_only_captured_roi_inputs_and_checks_complete_coverage(tmp_path):
    import msgpack

    rows = captures()
    updates = parse_updates(rows)
    inverse = np.eye(3)
    inverse[2] = [1.0, 0.0, -20.0]
    frames = []
    for idx in range(60):
        frames.append({"f": idx, "g": np.eye(3).ravel().tolist(), "do": idx in {r.frame_idx for r in updates}})
    packet = {"ci": {"layout_court_reference": np.linalg.inv(inverse).tolist()}, "frames": frames}
    path = tmp_path / "seg_00000.msgpack"
    path.write_bytes(msgpack.packb(packet, use_bin_type=True))
    result = audit_roi_projection(tmp_path, updates, 60)
    assert result["captured_detector_frames"] == 10
    assert result["rows"]["backend_placeholder_horizon_rows"] == 2  # first box at both epoch births
    assert result["rows"]["finite_denominator_rows"] == sum(len(row.boxes) for row in updates)
    with pytest.raises(ValueError, match="complete canonical"):
        audit_roi_projection(tmp_path, updates, 61)
