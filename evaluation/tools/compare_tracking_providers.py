"""Read-only common-input online person-association shadow comparison.

Inputs must be exact *fresh detector rows before tracking*, including empty
detector calls and production resets, not carried or post-tracker boxes.
Outputs describe anonymous assignment continuity and cost, not physical ID
accuracy. No models, video decoding, threshold tuning or production changes.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import sys
from collections import Counter
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

ORIGIN = "fresh_detector_postprocess_roi_admitted"
ALGORITHMS = ("production_bytetrack", "ocsort", "botsort_motion", "cbiou")


@dataclass(frozen=True)
class Update:
    epoch: int
    frame_idx: int
    fps: float
    boxes: tuple[tuple[float, ...], ...]
    scores: tuple[float, ...]
    baseline: tuple[tuple[int, tuple[float, ...], float], ...]


def _finite_number(value):
    return type(value) in (int, float) and isfinite(value)


def _box(value):
    if (
        not isinstance(value, (list, tuple))
        or len(value) != 4
        or not all(_finite_number(v) for v in value)
        or value[2] <= value[0]
        or value[3] <= value[1]
    ):
        raise ValueError("finite positive xyxy boxes required")
    return tuple(float(v) for v in value)


def _score(value):
    if not _finite_number(value) or not 0 <= value <= 1:
        raise ValueError("finite unit-interval support required")
    return float(value)


def parse_updates(rows) -> tuple[Update, ...]:
    """Validate ordered capture rows and require the actual baseline output."""
    records = []
    prior = None
    for row in rows:
        if row.get("origin") != ORIGIN:
            raise ValueError("fresh pre-tracking ROI-admitted detector input required")
        epoch, frame, fps = (row.get(name) for name in ("epoch", "frame_idx", "fps"))
        if (
            type(epoch) is not int
            or epoch < 0
            or type(frame) is not int
            or frame < 0
            or not _finite_number(fps)
            or fps <= 0
        ):
            raise ValueError("valid epoch/frame/fps required")
        if prior is not None and (epoch < prior.epoch or frame <= prior.frame_idx or fps != prior.fps):
            raise ValueError("single source with strictly increasing canonical frames and ordered resets required")
        boxes = tuple(_box(value) for value in row["boxes"])
        scores = tuple(_score(value) for value in row["scores"])
        if len(boxes) != len(scores):
            raise ValueError("aligned detector boxes and scores required")
        baseline = []
        ids = set()
        for tid, box, score in row["baseline"]:
            if type(tid) is not int or tid < 0 or tid in ids:
                raise ValueError("unique observed baseline track IDs required")
            ids.add(tid)
            baseline.append((tid, _box(box), _score(score)))
        prior = Update(epoch, frame, float(fps), boxes, scores, tuple(baseline))
        records.append(prior)
    if not records:
        raise ValueError("no captured detector calls")
    return tuple(records)


def _make_tracker(name, fps):
    from bai_badminton.perception.players import PlayerTracker

    if name == "production_bytetrack":
        # Includes the project's observation-count birth adapter.
        return PlayerTracker(fps)
    from trackers import BoTSORTTracker, CBIoUTracker, OCSORTTracker

    classes = {"ocsort": OCSORTTracker, "botsort_motion": BoTSORTTracker, "cbiou": CBIoUTracker}
    params = dict(frame_rate=fps, lost_track_buffer=30, minimum_consecutive_frames=1, high_conf_det_threshold=0.5)
    if name != "ocsort":
        params["track_activation_threshold"] = 0.4
    if name == "botsort_motion":
        # Input stream does not supply current images or registered geometry;
        # no hidden CMC, embeddings or extra thermal/runtime cost.
        params["enable_cmc"] = False
    return classes[name](**params)


def _update(tracker, row, name):
    boxes = np.asarray(row.boxes, dtype=np.float64).reshape(-1, 4)
    scores = np.asarray(row.scores, dtype=np.float64)
    if name == "production_bytetrack":
        output = tracker.update(boxes, scores, row.frame_idx)
    else:
        import supervision as sv

        detections = sv.Detections(
            xyxy=boxes.astype(np.float32),
            confidence=scores.astype(np.float32),
            class_id=np.zeros(len(boxes), int),
        )
        result = tracker.update(detections, timestamp=row.frame_idx / row.fps)
        output = [
            (int(result.tracker_id[i]), result.xyxy[i], float(result.confidence[i]))
            for i in range(len(result))
            if result.tracker_id is not None and result.tracker_id[i] >= 0
        ]
    return tuple((int(tid), _box(box.tolist()), _score(float(score))) for tid, box, score in output)


def _digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def compare(updates, *, repeats=3):
    if type(repeats) is not int or repeats < 2:
        raise ValueError("at least two deterministic repeats required")
    comparison, assignments = {}, {}
    for name in ALGORITHMS:
        output_runs, samples = [], []
        for _ in range(repeats):
            tracker, epoch = None, None
            outputs = []
            for row in updates:
                if tracker is None or row.epoch != epoch:
                    tracker, epoch = _make_tracker(name, row.fps), row.epoch
                start = perf_counter()
                assigned = _update(tracker, row, name)
                samples.append((perf_counter() - start) * 1000)
                if name == "production_bytetrack" and assigned != row.baseline:
                    raise ValueError(f"captured production tracker output differs at frame {row.frame_idx}")
                outputs.append((row.epoch, row.frame_idx, assigned))
            output_runs.append(outputs)
        hashes = [_digest(output) for output in output_runs]
        if len(set(hashes)) != 1:
            raise ValueError(f"{name} nondeterministic shadow replay")
        episodes = Counter()
        population = Counter()
        unique_rows = ambiguous_rows = unmatched_rows = total = 0
        observations = []
        detector_ids = {}
        for row, (epoch, frame, assigned) in zip(updates, output_runs[0], strict=True):
            population[len(assigned)] += 1
            # Exact float32 identity of current detector boxes is not a physical
            # athlete ID. Duplicated detection geometry cannot be disambiguated.
            raw = Counter(
                tuple(np.asarray(box, np.float32).tolist()) for box in row.boxes
            )
            unique_indices = {
                tuple(np.asarray(box, np.float32).tolist()): index
                for index, box in enumerate(row.boxes)
                if raw[tuple(np.asarray(box, np.float32).tolist())] == 1
            }
            seen_detector_indices = set()
            for tid, box, _score_value in assigned:
                episodes[(epoch, tid)] += 1
                key = tuple(np.asarray(box, np.float32).tolist())
                matches = raw[key]
                total += 1
                if matches == 1:
                    position = unique_indices[key]
                    if position in seen_detector_indices:
                        raise ValueError("tracker assigned one unique current detector row twice")
                    seen_detector_indices.add(position)
                    detector_ids[(epoch, frame, position)] = tid
                    unique_rows += 1
                elif matches > 1:
                    ambiguous_rows += 1
                else:
                    unmatched_rows += 1
            observations.append({"epoch": epoch, "frame_idx": frame, "assigned": assigned})
        assignments[name] = detector_ids
        comparison[name] = {
            "exact_repeat_parity": True,
            "output_sha256": hashes[0],
            "baseline_capture_exact": True if name == "production_bytetrack" else None,
            "assigned_rows": total,
            "unique_current_box_rows": unique_rows,
            "duplicate_current_box_rows": ambiguous_rows,
            "nonexact_current_box_rows": unmatched_rows,
            "assigned_count_distribution": dict(sorted(population.items())),
            "anonymous_episode_count": len(episodes),
            "episode_observation_counts": sorted(episodes.values()),
            "update_ms": {
                "sample_count": len(samples),
                "p50": float(np.percentile(samples, 50)),
                "p95": float(np.percentile(samples, 95)),
                "mean": float(np.mean(samples)),
            },
            "HOTA": None,
            "IDF1": None,
            "physical_identity_accuracy": None,
            "outputs": observations,
        }
    # Baseline-relative disagreements are useful diagnostic selectors, not
    # identity switch/merge ground truth. IDs may be arbitrary across trackers.
    baseline = assignments["production_bytetrack"]
    for name, candidate in assignments.items():
        common = baseline.keys() & candidate.keys()
        candidate_by_baseline, baseline_by_candidate = {}, {}
        for key in common:
            epoch = key[0]
            left, right = (epoch, baseline[key]), (epoch, candidate[key])
            candidate_by_baseline.setdefault(left, set()).add(right)
            baseline_by_candidate.setdefault(right, set()).add(left)
        comparison[name]["baseline_relative_association"] = {
            "unique_current_detector_rows_in_common": len(common),
            "only_baseline_assigned": len(baseline.keys() - candidate.keys()),
            "only_candidate_assigned": len(candidate.keys() - baseline.keys()),
            "baseline_episodes_with_multiple_candidate_episodes": sum(
                len(values) > 1 for values in candidate_by_baseline.values()
            ),
            "candidate_episodes_with_multiple_baseline_episodes": sum(
                len(values) > 1 for values in baseline_by_candidate.values()
            ),
            "physical_identity_truth": False,
        }
    return comparison


def validate_worker_binding(primary, worker, primary_sha256, capture, updates, source_sha):
    """Reject partial workers and mismatched source/timebase before comparison.

    The receipt proves complete native coverage; every captured detector call
    remains a sample (not all 3600 video frames), and replay/excluded frames
    may legitimately have no detector invocation.
    """
    state = worker.get("state") or {}
    n_frames = primary.get("frames")
    if (
        worker.get("status") != "complete"
        or worker.get("input_and_models_unchanged") is not True
        or worker.get("primary_manifest_sha256") != primary_sha256
        or primary.get("sha256") != source_sha
        or state.get("source", {}).get("sha256") != source_sha
        or worker.get("session_id") != primary.get("session_id")
        or state.get("status") != "analysed"
        or type(n_frames) is not int
        or state.get("analysed_frames") != n_frames
        or state.get("frontier_frame") != n_frames - 1
        or any(row.frame_idx >= n_frames for row in updates)
    ):
        raise ValueError("completed source-bound worker coverage required")
    rate = primary["fps_num"] / primary["fps_den"]
    if any(row.fps != rate for row in updates):
        raise ValueError("detector capture FPS differs from frozen canonical source")
    if worker.get("tracker_capture_sha256") not in (None, hashlib.sha256(capture).hexdigest()):
        raise ValueError("detector capture digest differs from worker receipt")


def validate_capture_receipt(receipt, primary_bytes, worker_bytes, capture, updates):
    worker = json.loads(worker_bytes)
    expected = {
        "status": "complete",
        "primary_manifest_sha256": hashlib.sha256(primary_bytes).hexdigest(),
        "worker_manifest_sha256": hashlib.sha256(worker_bytes).hexdigest(),
        "tracker_capture_sha256": hashlib.sha256(capture).hexdigest(),
        "tracker_capture_rows": len(updates),
        "implementation_source_manifest_sha256": worker["source_manifest_sha256"],
    }
    if any(receipt.get(key) != value for key, value in expected.items()):
        raise ValueError("completed tracker capture receipt does not bind all inputs")


def audit_roi_projection(cache_dir, updates, n_frames):
    """Diagnose the new horizon guard from retained calibration and admitted raw boxes.

    Capture occurs after ROI admission: previously rejected detector proposals
    are not available. Never claim full detector projection coverage.
    """
    import msgpack

    hashes, contexts = {}, {}
    observed = set()
    for path in sorted(cache_dir.glob("seg_*.msgpack")):
        raw = path.read_bytes()
        hashes[path.name] = hashlib.sha256(raw).hexdigest()
        packet = msgpack.unpackb(raw, raw=False)
        reference = packet["ci"].get("layout_court_reference")
        for frame in packet["frames"]:
            idx = frame["f"]
            if idx in contexts:
                raise ValueError("overlapping perception cache frames")
            contexts[idx] = (reference, frame.get("g"))
            if frame.get("do") is True:
                observed.add(idx)
    if set(contexts) != set(range(n_frames)):
        raise ValueError("complete canonical perception cache coverage required")
    captured = {item.frame_idx for item in updates}
    if observed - captured:
        raise ValueError("observed detector calls missing from captured pre-tracking input")
    counters = Counter()
    minimum_abs_w = None
    for item in updates:
        reference, relative = contexts[item.frame_idx]
        if reference is None or relative is None:
            counters["rows_without_reconstructable_current_roi"] += len(item.boxes)
            continue
        try:
            inverse = np.linalg.inv(np.asarray(relative).reshape(3, 3) @ np.asarray(reference).reshape(3, 3))
        except (ValueError, np.linalg.LinAlgError):
            counters["invalid_inverse_rows"] += len(item.boxes)
            continue
        if not np.isfinite(inverse).all():
            counters["invalid_inverse_rows"] += len(item.boxes)
            continue
        for box in item.boxes:
            feet = ((box[0] + box[2]) / 2, box[3])
            w = float(inverse[2, 0] * feet[0] + inverse[2, 1] * feet[1] + inverse[2, 2])
            if not isfinite(w):
                counters["nonfinite_denominator_rows"] += 1
                continue
            counters["finite_denominator_rows"] += 1
            minimum_abs_w = abs(w) if minimum_abs_w is None else min(minimum_abs_w, abs(w))
            if abs(w) <= np.finfo(np.float32).eps:
                counters["backend_placeholder_horizon_rows"] += 1
    if hashes != {path.name: _file_digest(path) for path in sorted(cache_dir.glob("seg_*.msgpack"))}:
        raise ValueError("perception cache changed during read-only projection audit")
    return {
        "scope": "post-ROI-admitted raw detector rows only; rejected proposals unavailable",
        "observed_detector_frames": len(observed),
        "captured_detector_frames": len(captured),
        "capture_frames_not_marked_observed": len(captured - observed),
        "source_cache_sha256": hashes,
        "minimum_abs_finite_denominator": minimum_abs_w,
        "rows": {str(key): value for key, value in counters.items()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", required=True, type=Path)
    parser.add_argument("--source-proxy", required=True, type=Path)
    parser.add_argument("--expected-proxy-sha256", required=True)
    parser.add_argument("--worker-manifest", required=True, type=Path)
    parser.add_argument("--primary-manifest", required=True, type=Path)
    parser.add_argument("--capture-receipt", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("new output required")
    watches = {
        path: _file_digest(path)
        for path in (
            Path(__file__),
            ROOT / "sports/badminton/src/bai_badminton/perception/players.py",
            ROOT / "sports/badminton/src/bai_badminton/perception/_bytetrack.py",
        )
    }
    source_sha = _file_digest(args.source_proxy)
    if source_sha != args.expected_proxy_sha256:
        raise ValueError("source proxy hash differs from frozen run provenance")
    capture = args.capture.read_bytes()
    updates = parse_updates(json.loads(line) for line in capture.splitlines() if line)
    if args.capture.resolve() != args.worker_manifest.resolve().parent / "tracker-inputs.jsonl":
        raise ValueError("capture must belong to the completed worker directory")
    primary_bytes, worker_bytes = args.primary_manifest.read_bytes(), args.worker_manifest.read_bytes()
    primary, worker = json.loads(primary_bytes), json.loads(worker_bytes)
    receipt_bytes = args.capture_receipt.read_bytes()
    validate_capture_receipt(json.loads(receipt_bytes), primary_bytes, worker_bytes, capture, updates)
    validate_worker_binding(
        primary, worker, hashlib.sha256(primary_bytes).hexdigest(), capture, updates, source_sha
    )
    metrics = compare(updates)
    projection_audit = audit_roi_projection(
        args.worker_manifest.parent / "data/sessions" / worker["session_id"] / "perception",
        updates, primary["frames"],
    )
    if (
        args.capture.read_bytes() != capture
        or _file_digest(args.source_proxy) != source_sha
        or args.primary_manifest.read_bytes() != primary_bytes
        or args.worker_manifest.read_bytes() != worker_bytes
        or args.capture_receipt.read_bytes() != receipt_bytes
        or any(_file_digest(path) != digest for path, digest in watches.items())
    ):
        raise ValueError("frozen input changed")
    result = {
        "schema": "current_detector_tracker_shadow:v1",
        "source_sha256": source_sha,
        "captured_detector_update_sha256": hashlib.sha256(capture).hexdigest(),
        "primary_manifest_sha256": hashlib.sha256(primary_bytes).hexdigest(),
        "completed_worker_manifest_sha256": hashlib.sha256(worker_bytes).hexdigest(),
        "tracker_capture_receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
        "source_proxy": str(args.source_proxy),
        "capture": str(args.capture),
        "tool_sha256": watches[Path(__file__)],
        "player_tracker_source_sha256": watches[ROOT / "sports/badminton/src/bai_badminton/perception/players.py"],
        "activation_adapter_source_sha256": watches[
            ROOT / "sports/badminton/src/bai_badminton/perception/_bytetrack.py"
        ],
        "packages": {key: importlib.metadata.version(key) for key in ("trackers", "supervision", "numpy")},
        "detector_updates": len(updates),
        "detector_rows": sum(len(row.boxes) for row in updates),
        "roi_projection_audit": projection_audit,
        "epochs": len({row.epoch for row in updates}),
        "scope": ORIGIN,
        "common_config": {
            "lost_track_buffer_30fps_frames": 30,
            "minimum_consecutive_frames": 1,
            "high_conf_det_threshold": 0.5,
            "track_activation_threshold": 0.4,
            "ocsort_activation": "not exposed by installed constructor",
            "other_association_policy": "algorithm defaults, not retuned",
            "time": "canonical timestamp seconds",
            "appearance_or_cmc": False,
        },
        "not_accuracy_or_promotion": True,
        "trackers": metrics,
    }
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(args.output)


def _file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


if __name__ == "__main__":
    main()
