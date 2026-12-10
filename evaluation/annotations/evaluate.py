"""Small reference evaluator for eligible reviewed labels (never unknown negatives)."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np


def interval_error(frame, interval):
    lo, hi = interval
    if lo > hi:
        raise ValueError("reversed interval")
    return max(lo - frame, frame - hi, 0)


def iou_box(a, b):
    inter = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    aa = max(0, a[2] - a[0]) * max(0, a[3] - a[1])
    bb = max(0, b[2] - b[0]) * max(0, b[3] - b[1])
    return inter / (aa + bb - inter) if aa + bb - inter else None


def event_match(predicted, truth, tolerance_frames):
    """Max-cardinality chronological one-to-one match, min total interval error.
    Inputs are frame indexes and inclusive reviewed truth intervals. For an
    exhaustive reviewed window only: caller must exclude unreviewed regions."""
    p = sorted(predicted)
    t = sorted(truth)
    # DP value (matches, -total_error) lexicographically maximized.
    prev = [(0, 0)] * (len(t) + 1)
    for pred in p:
        cur = [(0, 0)] * (len(t) + 1)
        for j, ground in enumerate(t, 1):
            best = max(prev[j], cur[j - 1])
            err = interval_error(pred, ground)
            if err <= tolerance_frames:
                m, c = prev[j - 1]
                best = max(best, (m + 1, c - err))
            cur[j] = best
        prev = cur
    tp, negerr = prev[-1]
    fp = len(p) - tp
    fn = len(t) - tp
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "mae_frames": -negerr / tp if tp else None,
    }


def mask_from_rle(seg, crop, shape):
    # Native crop affine mapping; nearest-neighbor for thresholded masks.
    h, w = seg["raster_shape"]
    a = np.zeros(h * w, np.uint8)
    for start, length in seg["rle"]:
        if not (0 <= start < start + length <= len(a)):
            raise ValueError("invalid RLE")
        a[start : start + length] = 1
    left, t, r, b = crop
    m = np.zeros(shape, np.uint8)
    m[t:b, left:r] = cv2.resize(a.reshape(h, w), (r - left, b - t), interpolation=cv2.INTER_NEAREST)
    return m


JOINTS = {
    "nose": 0,
    "left_shoulder": 11,
    "right_shoulder": 12,
    "left_elbow": 13,
    "right_elbow": 14,
    "left_wrist": 15,
    "right_wrist": 16,
    "left_hip": 23,
    "right_hip": 24,
    "left_knee": 25,
    "right_knee": 26,
    "left_ankle": 27,
    "right_ankle": 28,
}


def run(root):
    with (root / "verified/shuttle-review.csv").open() as f:
        ref = {int(r["frame_index"]): r for r in csv.DictReader(f)}
    distances = []
    oracle = []
    missing = 0
    with (root / "dataset/proposals.jsonl").open() as f:
        for line in f:
            row = json.loads(line)
            gt = ref.get(row["frame_index"])
            if not gt or not gt["x_px"]:
                continue
            xy = np.array([float(gt["x_px"]), float(gt["y_px"])])
            d = [float(np.linalg.norm(np.array(c["center_xy"]) - xy)) for c in row["shuttle_candidates"]]
            distances.append(d[0] if d else None)
            oracle.append(min(d) if d else None)
            missing += not d
    n = len(distances)
    assert n == sum(bool(r["x_px"]) for r in ref.values())
    shuttle = {
        "eligible_visible_frames": n,
        "ambiguous_excluded_frames": len(ref) - n,
        "no_proposal_frames": missing,
        "rank1_localization_recall": {
            str(t): sum(d is not None and d <= t for d in distances) / n for t in (5, 10, 20)
        },
        "any_candidate_recall_upper_bound": {
            str(t): sum(d is not None and d <= t for d in oracle) / n for t in (5, 10, 20)
        },
        "rank1_median_error_px": float(np.median([d for d in distances if d is not None])) if n > missing else None,
        "scope": "reviewed visible sample; no true-negative/false-positive estimate over unreviewed frames; wide blur uncertainty retained",  # noqa: E501
    }
    manual = json.loads((root / "verified/player-pose-racket-1200.json").read_text())
    with (root / "pose/pose-proposals.jsonl").open() as f:
        pose = next(r for r in map(json.loads, f) if r["frame_index"] == 1200)
    person = []
    for truth in manual["players"]:
        cand = next((c for c in pose["candidates"] if c["region_hint"] == truth["court_side"]), None)
        rec = {
            "name": truth["name"],
            "frame_index": 1200,
            "bbox_iou": None,
            "mask_iou_approx": None,
            "joint_count": 0,
            "pck_at_10px": None,
            "mean_joint_error_px": None,
        }
        if cand:
            rec["bbox_iou"] = iou_box(cand["input_candidate_bbox_xyxy"], truth["bbox_xyxy"])
            lm = cand["landmarks"]
            if lm:
                errors = []
                for k, xy in truth["visible_pose_joints_xy"].items():
                    if xy is not None:
                        point = lm[JOINTS[k]]
                        errors.append(float(np.linalg.norm(np.array(xy) - [point["x_px"], point["y_px"]])))
                rec.update(
                    joint_count=len(errors),
                    mean_joint_error_px=float(np.mean(errors)),
                    pck_at_10px=sum(x <= 10 for x in errors) / len(errors),
                )
            if cand["segmentation"]:
                pred = mask_from_rle(cand["segmentation"], cand["crop_xyxy"], (1080, 1920))
                target = np.zeros_like(pred)
                cv2.fillPoly(target, [np.array(truth["body_outline_polygon_xy"], np.int32)], 1)
                union = np.logical_or(pred, target).sum()
                rec["mask_iou_approx"] = float(np.logical_and(pred, target).sum() / union) if union else None
        person.append(rec)
    with (root / "deliverable/strokes.jsonl").open() as f:
        shots = [r for r in map(json.loads, f) if r["direct_review_contact_interval_frames"]]
    intervals = [r["direct_review_contact_interval_frames"] for r in shots]
    preds = [r["source_frame_index"] for r in shots]
    contact_error = [interval_error(p, t) for p, t in zip(preds, intervals, strict=False)]
    metrics = {
        "status": "pilot QA, not production pipeline benchmark or final gold",
        "shuttle_heuristic": shuttle,
        "pose_and_segmentation_at_single_reviewed_frame": person,
        "external_timestamp_alignment_QA": {
            "reviewed_contacts": len(intervals),
            "mean_error_to_review_interval_frames": float(np.mean(contact_error)),
            "mean_error_to_review_interval_ms": float(np.mean(contact_error) * 1000 / 30),
            "max_error_to_review_interval_frames": max(contact_error),
            "one_to_one_timing_metrics": {str(t): event_match(preds, intervals, t) for t in (0, 1, 2, 3, 6, 10)},
            "explanation": "unaltered external alignment compared to source-reviewed contact intervals. These are not independent match detector metrics.",  # noqa: E501
        },
    }
    (root / "deliverable/pilot-metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    run(p.parse_args().root)
