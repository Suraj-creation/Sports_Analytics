"""Compare an isolated current production run against the frozen Test 1 pilot.

Single-review samples, external alignment diagnostics and model proposals stay
separate. Missing/unknown/unreviewed reference labels are never negatives.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np
from evaluate import interval_error, iou_box

from bai_badminton.court import REFERENCE_POINTS
from bai_engine.schema.events import Event, current_view
from evaluation.tools.pipeline_repair_completion import decode_source_pts, verify_proxy
from evaluation.tools.production_external_reference_report import _root_event_id, extract_predictions
from evaluation.tools.render_pipeline_diagnostic import packet_frames
from evaluation.tools.shuttleset_reference import _SHOT_TYPES


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(path):
    return json.loads(path.read_text())


def lines(path):
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def csvrows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def put(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False, default=str) + "\n")


def ratio(a, b):
    return a / b if b else None


def stat(values):
    v = np.asarray(values, dtype=float)
    return {
        "count": len(v),
        "mean": float(v.mean()) if len(v) else None,
        "median": float(np.median(v)) if len(v) else None,
        "p95": float(np.percentile(v, 95)) if len(v) else None,
        "max": float(v.max()) if len(v) else None,
        "rmse": float(np.sqrt((v * v).mean())) if len(v) else None,
    }


def prf(tp, pred, truth):
    return {
        "tp": tp,
        "predictions": pred,
        "references": truth,
        "fp": pred - tp,
        "fn": truth - tp,
        "precision": ratio(tp, pred),
        "recall": ratio(tp, truth),
        "f1": ratio(2 * tp, pred + truth),
    }


def matching(pred, refs, tol):
    """Chronological maximum-cardinality, minimum total distance to intervals."""
    p = len(pred)
    n = len(refs)
    scores = np.zeros((p + 1, n + 1), dtype=np.int32)
    errors = np.zeros((p + 1, n + 1), dtype=np.int32)
    paths = np.zeros((p + 1, n + 1), dtype=np.uint8)
    paths[1:, 0] = 1
    paths[0, 1:] = 2
    for i in range(1, p + 1):
        for j in range(1, n + 1):
            options = [(scores[i - 1, j], -errors[i - 1, j], 1), (scores[i, j - 1], -errors[i, j - 1], 2)]
            e = interval_error(pred[i - 1]["frame_idx"], refs[j - 1]["interval"])
            if e <= tol:
                options.append((scores[i - 1, j - 1] + 1, -errors[i - 1, j - 1] - e, 3))
            s, ne, which = max(options)
            scores[i, j] = s
            errors[i, j] = -ne
            paths[i, j] = which
    pairs = []
    i = p
    j = n
    while i or j:
        k = paths[i, j]
        if k == 3:
            pairs.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif k == 1:
            i -= 1
        elif k == 2:
            j -= 1
        else:
            raise AssertionError("invalid matching trace")
    return pairs[::-1]


def score_events(pred, refs, tols, exhaustive):
    results = {}
    for t in tols:
        pairs = matching(pred, refs, t)
        e = [interval_error(pred[i]["frame_idx"], refs[j]["interval"]) for i, j in pairs]
        known = [(pred[i], refs[j]) for i, j in pairs if refs[j]["family"] is not None]
        confusion = Counter((q["family"], p["family"]) for p, q in known)
        correct = sum(p["family"] == q["family"] for p, q in known)
        native_labels = sorted({q["family"] for q in refs if q["family"] is not None})
        classes = {}
        for c in native_labels:
            tp = sum(p["family"] == q["family"] == c for p, q in known)
            support = sum(q["family"] == c for q in refs)
            guessed = sum(p["family"] == c for p in pred)
            classes[c] = (
                prf(tp, guessed, support) if exhaustive else {"matched_correct": tp, "reference_support": support}
            )
        results[str(t)] = {
            "detection": prf(len(pairs), len(pred), len(refs))
            if exhaustive
            else {
                "matched": len(pairs),
                "reference_support": len(refs),
                "reference_recall": ratio(len(pairs), len(refs)),
                "unmatched_predictions_not_scored_as_false_positive": len(pred) - len(pairs),
            },
            "distance_to_interval_frames": stat(e),
            "class_on_matched_known": {
                "support": len(known),
                "correct": correct,
                "accuracy": ratio(correct, len(known)),
                "resolved": sum(p["family"] != "unknown" for p, q in known),
            },
        }
        # A matched but unknown stroke is an abstention, not a correct class.
        results[str(t)]["class_on_matched_known"]["resolved"] = sum(p["family"] != "unknown" for p, q in known)
        results[str(t)]["class_on_matched_known"]["selective_accuracy"] = ratio(
            correct, sum(p["family"] != "unknown" for p, q in known)
        )
        results[str(t)]["joint_contact_family"] = (
            prf(correct, len(pred), sum(q["family"] is not None for q in refs))
            if exhaustive
            else {
                "correct": correct,
                "reference_support": sum(q["family"] is not None for q in refs),
                "reference_joint_recall": ratio(correct, sum(q["family"] is not None for q in refs)),
            }
        )
        results[str(t)]["per_class"] = classes
        results[str(t)]["confusion"] = [
            {"reference": k[0], "predicted": k[1], "count": v} for k, v in sorted(confusion.items())
        ]
        results[str(t)]["matches"] = [
            {
                "reference": refs[j],
                "prediction": pred[i],
                "distance_frames": interval_error(pred[i]["frame_idx"], refs[j]["interval"]),
            }
            for i, j in pairs
        ]
    return results


def contact_evidence_details(event):
    payload = event.payload
    evidence = payload.get("physical_evidence") or {}
    inputs = evidence.get("inputs") or {}
    context = inputs.get("participant_context") or {}
    target = inputs.get("attribution_target")
    at_frame = [
        x
        for x in context.get("observations", [])
        if target
        and x.get("participant_id") == target
        and x.get("frame") == event.frame_start
        and isinstance(x.get("court_y"), (int, float))
    ]
    side = None
    if len(at_frame) == 1 and abs(at_frame[0]["court_y"]) > 1e-6:
        side = "far" if at_frame[0]["court_y"] > 0 else "near"
    return {
        "physical_impact_reasons": (evidence.get("impact") or {}).get("reasons", []),
        "trajectory_reasons": (evidence.get("trajectory") or {}).get("reasons", []),
        "physical_attribution_reasons": (evidence.get("attribution") or {}).get("reasons", []),
        "geometric_side_hypothesis": side,
        "observed_racket_contact": payload.get("racket_contact_observed"),
        "observation_status": inputs.get("observation_status"),
    }


def norm_name(name):
    x = re.sub("[^A-Z]", "", str(name).upper())
    if x in {"ANSEYOUNG", "ANSY", "ANSEY", "ANSEYOUN"}:
        return "An Se Young"
    if x in {"INTANON", "RATCHANOKINTANON", "RINTANON", "INTANONR", "RATCHANOK"}:
        return "Ratchanok Intanon"
    return None


def decode_ocr(rows):
    d = {}
    for name, points in rows:
        normalized = norm_name(name)
        if normalized is None or normalized in d or not isinstance(points, int) or not 0 <= points <= 30:
            return None
        d[normalized] = points
    return [d["An Se Young"], d["Ratchanok Intanon"]] if len(d) == 2 else None


def current_xy(observation):
    if observation is None:
        return None
    a = np.asarray(observation, dtype=float)
    return a if a.shape == (2,) and np.isfinite(a).all() else None


def project_h(h, points):
    pts = np.asarray(points, dtype=float)
    x = np.c_[pts, np.ones(len(pts))] @ h.T
    if not np.isfinite(x).all() or np.any(np.abs(x[:, 2]) < 1e-8):
        return None
    return x[:, :2] / x[:, 2:]


def court_h(frame, ref, calibrations):
    if frame["cs"] != "VALID" or frame.get("r") or frame.get("l"):
        return None
    matches = [e for e in calibrations if e.frame_start <= frame["f"] and e.payload.get("cam_ref") == ref]
    if not matches:
        return None
    e = max(matches, key=lambda e: (e.frame_start, e.seq or 0))
    h = np.asarray(e.payload.get("H"), float)
    if h.shape != (3, 3):
        return None
    if ref is not None:
        g = frame.get("g")
        if g is None:
            return None
        h = np.asarray(g, float).reshape(3, 3) @ h
    elif frame.get("g") is not None or e.payload.get("shot_id") != frame.get("sh") or e.payload.get("mode") != "static":
        return None
    return h if np.isfinite(h).all() and np.linalg.matrix_rank(h) == 3 else None


COCO = {
    "nose": 0,
    "left_shoulder": 5,
    "right_shoulder": 6,
    "left_elbow": 7,
    "right_elbow": 8,
    "left_wrist": 9,
    "right_wrist": 10,
    "left_hip": 11,
    "right_hip": 12,
    "left_knee": 13,
    "right_knee": 14,
    "left_ankle": 15,
    "right_ankle": 16,
}


def compare_person(frame, truth, scale):
    from scipy.optimize import linear_sum_assignment

    people = frame["p"]
    m = len(people)
    ious = np.asarray(
        [[iou_box(np.array(p["b"]) * np.tile(scale, 2), q["bbox_xyxy"]) or 0 for p in people] for q in truth]
    )
    assignments = {}
    if m:
        for i, j in zip(*linear_sum_assignment(-ious), strict=True):
            if ious[i, j] >= 0.1:
                assignments[i] = j
    result = []
    for i, q in enumerate(truth):
        j = assignments.get(i)
        p = people[j] if j is not None else None
        annotated = sum(x is not None for x in q["visible_pose_joints_xy"].values())
        entry = {
            "reference_name": q["name"],
            "court_side": q["court_side"],
            "bbox_iou": float(ious[i, j]) if p else None,
            "track_id": p["t"] if p else None,
            "detector_matched": bool(p and p.get("dm")),
            "fresh_pose": bool(p and p.get("pf") == frame["f"]),
            "annotated_visible_joints": annotated,
            "current_joint_errors_px": {},
            "joint_predicted": 0,
            "racket": None,
        }
        if p and p.get("pf") == frame["f"] and p.get("k") is not None:
            k = np.asarray(p["k"], dtype=float)
            if k.shape == (17, 3):
                for key, xy in q["visible_pose_joints_xy"].items():
                    if xy is not None and k[COCO[key], 2] >= 0.3:
                        entry["current_joint_errors_px"][key] = float(np.linalg.norm(k[COCO[key], :2] * scale - xy))
                entry["joint_predicted"] = len(entry["current_joint_errors_px"])
        errs = list(entry["current_joint_errors_px"].values())
        entry["joint_error_stats"] = stat(errs)
        entry["pck10_end_to_end"] = ratio(sum(v <= 10 for v in errs), annotated)
        entry["pck10_conditional"] = ratio(sum(v <= 10 for v in errs), len(errs))
        gt = q["racket"]["head_center_xy"]
        if gt:
            pred = None
            if p and p.get("rf") == frame["f"] and p.get("rk"):
                pred = current_xy(p["rk"].get("center"))
            entry["racket"] = {
                "reference_head_xy": gt,
                "raw_current_head_xy": (pred * scale).tolist() if pred is not None else None,
                "raw_head_error_px": float(np.linalg.norm(pred * scale - gt)) if pred is not None else None,
                "note": "raw geometry only, not semantic contact admission",
            }
        result.append(entry)
    return result


def timeline(run, receipt, reference):
    m = receipt["media"]
    manifest = load(reference / "dataset/manifest.json")
    assert receipt["source_sha256"] == manifest["source_sha256"] == digest(Path(receipt["source"]))
    assert m["n_frames"] == manifest["decoded_frame_count"] and (m["fps_num"], m["fps_den"]) == tuple(manifest["fps"])
    assert (m["source_width"], m["source_height"]) == (manifest["width"], manifest["height"])
    source_times, rows = decode_source_pts(Path(receipt["source"]), m)
    reference_frames = lines(reference / "dataset/frames.jsonl")
    assert len(reference_frames) == len(rows)
    for a, b in zip(reference_frames, rows, strict=True):
        assert [a["frame_index"], a["source_pts"], *a["source_time_base"]] == b
    proxy = run / "runtime/media" / receipt["source_sha256"] / "proxy.mp4"
    assert digest(proxy) == receipt["proxy_sha256"]
    return verify_proxy(proxy, m, {}, source_times)


def trace_metrics(run, prefix=None):
    grouped = defaultdict(list)
    errors = Counter()
    for p in sorted((run / "trace").glob("*.jsonl")):
        with p.open() as f:
            for line in f:
                try:
                    x = json.loads(line)
                except json.JSONDecodeError:
                    continue  # only while an explicit prefix is still writing
                if prefix is not None and (x.get("frame_end") is None or x["frame_end"] >= prefix):
                    continue
                grouped[x["component"]].append(float(x["duration_ms"]))
                errors[x["component"]] += bool(x.get("error"))
    result = {k: {**stat(v), "sum_ms_inclusive": sum(v), "error_spans": errors[k]} for k, v in grouped.items()}
    resources = []
    p = run / "resource-samples.jsonl"
    if p.exists():
        with p.open() as f:
            for line in f:
                try:
                    resources.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    summary = {
        "component_host_wall_spans_ms": result,
        "warning": "Nested spans overlap, so component sums must not be added. Offline VOD host timings, not live publication latency.",  # noqa: E501
        "process_peak_rss_kib_from_sampled_kernel_hwm": max(
            (x["kernel_high_water_rss_kib"] for x in resources if x.get("kernel_high_water_rss_kib") is not None),
            default=None,
        ),
        "resource_sample_count": len(resources),
    }
    # Some isolated runs sampled current RSS without retaining the kernel
    # high-water mark. The maximum sampled RSS is a lower bound, not HWM.
    if resources and summary["process_peak_rss_kib_from_sampled_kernel_hwm"] is None:
        summary["process_max_sampled_rss_kib"] = max(
            (x["rss_kib"] for x in resources if x.get("rss_kib") is not None), default=None
        )
    return summary


def verify_freeze(run, reference):
    for line in (run / "annotation-freeze.sha256").read_text().splitlines():
        h, path = line.split("  ", 1)
        p = Path(path)
        assert p.resolve().is_relative_to(reference.resolve()) and digest(p) == h, f"Frozen label changed: {p}"
    h, p = (run / "metric-protocol.sha256").read_text().strip().split("  ", 1)
    assert Path(p) == run / "metric-protocol.json" and digest(Path(p)) == h


def run_compare(run, reference, output, prefix_snapshot=False):
    verify_freeze(run, reference)
    output.mkdir(exist_ok=False)
    if prefix_snapshot:
        # Read a committed session frontier and snapshot the append-only event
        # ledger from SQLite using a read-only connection. No pipeline mutation.
        with sqlite3.connect((run / "runtime/sessions.sqlite").as_uri() + "?mode=ro", uri=True) as con:
            state = json.loads(
                con.execute("SELECT body FROM sessions WHERE session_id=?", ("Test1IndependentComparison",)).fetchone()[
                    0
                ]
            )
        assert state["status"] == "analysing" and state["frontier_frame"] >= 1500
        n = state["frontier_frame"] + 1
        receipt = load(run / "preflight.json")
        m = state["media"]
        receipt.update(
            media=m,
            frontier_frame=n - 1,
            analysed_frames=n,
            elapsed_seconds=__import__("time").time() - receipt["start_unix"],
            status="prefix_snapshot",
            proxy_sha256=digest(run / "runtime/media" / receipt["source_sha256"] / "proxy.mp4"),
            degraded=state.get("meta", {}).get("degraded", []),
            effective_profile=receipt["profile"],
        )
        packet = __import__("msgpack").unpackb(
            next(
                (run / "runtime/sessions/Test1IndependentComparison/perception").glob("seg_00000.msgpack")
            ).read_bytes(),
            raw=False,
        )
        receipt.update(
            perception_models=packet["models"],
            perception_runtimes=packet["ci"].get("runtimes", {}),
            effective_profile=packet["ci"]["profile"],
        )
        with sqlite3.connect(
            (run / "runtime/sessions/Test1IndependentComparison/events.sqlite").as_uri() + "?mode=ro", uri=True
        ) as con:
            events = [json.loads(x[0]) for x in con.execute("SELECT body FROM events ORDER BY seq")]
        all_events = [Event.model_validate(x) for x in events if x["frame_end"] < n]
        live = current_view(all_events)
        receipt["event_counts"] = dict(Counter(e.type for e in live))
        put(output / "prefix-snapshot-receipt.json", receipt)
        put(output / "prefix-events.json", events)
    else:
        receipt = load(run / "inference.json")
        assert receipt["status"] == "analysed"
        m = receipt["media"]
        n = m["n_frames"]
        assert receipt["analysed_frames"] == n and receipt["frontier_frame"] == n - 1
        all_events = [Event.model_validate(x) for x in lines(run / "events-all.jsonl")]
        live = current_view(all_events)
        actual = [Event.model_validate(x) for x in lines(run / "events-current.jsonl")]
        assert {x.event_id for x in live} == {x.event_id for x in actual}
    assert receipt["annotation_input"] is False
    request_path = run / "tuning-request.json"
    if request_path.is_file():
        request = load(request_path)
        for key in (
            "sha",
            "branch",
            "source_sha256",
            "profile_name",
            "profile_sha256",
            "core_source_sha256",
            "runner_sha256",
        ):
            if key not in request or request[key] != receipt.get(key):
                raise ValueError(f"prepared trial identity changed: {key}")
        if request["annotation_freeze_sha256"] != digest(run / "annotation-freeze.sha256") or request[
            "metric_protocol_sha256"
        ] != digest(run / "metric-protocol.json"):
            raise ValueError("prepared trial reference policy changed")
    binding = timeline(run, receipt, reference)
    put(output / "timebase-validation.json", binding)
    assert all(e.session_id == "Test1IndependentComparison" for e in all_events)
    pred = extract_predictions(
        live,
        {e.event_id: e for e in all_events},
        {
            "media_n_frames": n,
            "fps_num": m["fps_num"],
            "fps_den": m["fps_den"],
            "session_id": "Test1IndependentComparison",
            "media_sha256": receipt["source_sha256"],
            "window_s": [0, n * m["fps_den"] / m["fps_num"]],
        },
        _root_event_id,
    )["shots"]
    by_id = {e.event_id: e for e in all_events}
    for x in pred:
        x.update(contact_evidence_details(by_id[x["event_id"]]))
    put(output / "actual-contact-stroke-predictions.json", pred)
    rally = load(reference / "verified/rally-1-2.json")
    lo, hi = rally["serve_contact_interval_frames"][0], rally["terminal_floor_contact_interval_frames"][1]
    raw = csvrows(reference / "deliverable/strokes.csv")
    raw_by_shot = {(int(x["game"]), int(x["reference_rally"]), int(x["stroke_number"])): x for x in raw}
    reviewed = []
    for x in csvrows(reference / "verified/rally-1-2-contacts.csv"):
        r = raw_by_shot[(int(x["game"]), int(x["reference_rally"]), int(x["shot_number"]))]
        reviewed.append(
            {
                "interval": [int(x["first_frame"]), int(x["last_frame"])],
                "shot_number": int(x["shot_number"]),
                "family": _SHOT_TYPES.get(r["shot_type_raw"]),
                "source_class": x["shot_class"],
                "hitter": x["hitter_name"],
            }
        )
    direct_pred = [x for x in pred if lo <= x["frame_idx"] <= hi]
    metrics = {
        "scope": "current main CPU production inference versus frozen single-review pilot, not certified full-match gold",  # noqa: E501
        "run_status": receipt["status"],
        "source_binding": binding,
        "run": {
            "sha": receipt["sha"],
            "profile": receipt["profile"]["name"],
            "elapsed_seconds": receipt["elapsed_seconds"],
            "frames": n,
            "end_to_end_fps": n / receipt["elapsed_seconds"],
            "event_counts": receipt["event_counts"],
            "degraded": receipt["degraded"],
            "models": receipt["perception_models"],
            "runtimes": receipt["perception_runtimes"],
        },
        "direct_reviewed_contact_and_shots": {
            "scope": [lo, hi],
            "reference_contacts": len(reviewed),
            "reference_rows": reviewed,
            "all_live": score_events(direct_pred, reviewed, [0, 1, 3, 6, 10], True),
            "confirmed_only": score_events(
                [x for x in direct_pred if x["contact_status"] != "provisional"], reviewed, [0, 1, 3, 6, 10], True
            ),
            "physically_supported_only": score_events(
                [x for x in direct_pred if x["physical_event_status"] in ("probable", "confirmed")],
                reviewed,
                [0, 1, 3, 6, 10],
                True,
            ),
            "named_hitter_accuracy": None,
            "named_hitter_reason": "no independent full roster/episode name binding supplied; P1/P2 and track IDs are not names",  # noqa: E501
        },
    }
    # Exploratory geometric-side diagnostic, not named physical identity:
    # source-only reviewed frame 1200 establishes the two visible sides in
    # this one reviewed rally; no cross-rally/person binding is asserted.
    side_truth = {
        q["name"]: q["court_side"] for q in load(reference / "verified/player-pose-racket-1200.json")["players"]
    }
    pairs = metrics["direct_reviewed_contact_and_shots"]["all_live"]["3"]["matches"]
    side_pairs = [
        q
        for q in pairs
        if q["prediction"].get("geometric_side_hypothesis") is not None and q["reference"]["hitter"] in side_truth
    ]
    side_correct = sum(
        q["prediction"]["geometric_side_hypothesis"] == side_truth[q["reference"]["hitter"]] for q in side_pairs
    )
    metrics["direct_reviewed_contact_and_shots"]["exploratory_geometry_side_attribution"] = {
        "matched_contacts": len(pairs),
        "resolved_side_hypotheses": len(side_pairs),
        "matching_side": side_correct,
        "accuracy_resolved": ratio(side_correct, len(side_pairs)),
        "accuracy_all_matched": ratio(side_correct, len(pairs)),
        "joint_side_contact_recall": ratio(side_correct, len(reviewed)),
        "scope": "single reviewed rally only; source visual frame 1200 side mapping plus exact event-frame target-court participant geometry; not named identity",  # noqa: E501
    }
    external = [
        {
            "interval": [int(x["source_frame_index"])] * 2,
            "game": int(x["game"]),
            "rally": int(x["reference_rally"]),
            "shot_number": int(x["stroke_number"]),
            "family": _SHOT_TYPES.get(x["shot_type_raw"]),
            "hitter": x["hitter_external_name"],
        }
        for x in raw
        if x["rally_anchor_review_status"] == "anchor_match"
        and (not prefix_snapshot or int(x["source_frame_index"]) < n - 30)
    ]
    external.sort(key=lambda x: x["interval"])
    metrics["external_human_anchor_alignment_diagnostic"] = {
        "reference_anchors": len(external),
        "timing_and_class_agreement": score_events(pred, external, [6, 10, 15], False),
        "limitation": "Approximate aligned human anchors, not exhaustive negatives or exact impact labels; 13-contact direct results separate.",  # noqa: E501
    }
    rally_predictions = [e for e in live if e.type == "rally_end"]
    intersections = []
    for e in rally_predictions:
        a, b = e.frame_start, e.frame_end
        inter = max(0, min(b, hi) - max(a, lo) + 1)
        if inter:
            intersections.append(
                {
                    "id": e.event_id,
                    "frame_start": a,
                    "frame_end": b,
                    "iou": inter / (max(b, hi) - min(a, lo) + 1),
                    "start_error_frames": interval_error(a, rally["serve_contact_interval_frames"]),
                    "end_error_frames": interval_error(b, rally["terminal_floor_contact_interval_frames"]),
                    "winner_slot": e.payload.get("winner"),
                    "winner_source": e.payload.get("winner_source"),
                    "official": e.payload.get("official"),
                    "point_events": [
                        p.model_dump(mode="json") for p in live if p.type == "point" and p.parent_id == e.event_id
                    ],
                }
            )
    metrics["reviewed_rally"] = {
        "reference_interval": [lo, hi],
        "reference_winner": rally["winner"],
        "overlapping_predictions": intersections,
        "best_iou": max((x["iou"] for x in intersections), default=0),
        "full_match_rally_precision_recall": None,
    }
    scale = np.array([1920 / m["width"], 1080 / m["height"]])
    shuttle_rows = {int(x["frame_index"]): x for x in csvrows(reference / "verified/shuttle-review.csv")}
    score_rows = {
        int(x["source_frame_index"]): x for x in csvrows(reference / "scoreboard/source-score-observations.csv")
    }
    court_ref = load(reference / "court/court-anchor.json")
    court_proposals = {x["frame_index"]: x["status"] for x in lines(reference / "court/court-frames.jsonl")}
    person_ref = load(reference / "verified/player-pose-racket-1200.json")
    cal = [e for e in live if e.type == "calibration"]
    packet_paths = sorted((run / "runtime/sessions/Test1IndependentComparison/perception").glob("*.msgpack"))
    if prefix_snapshot:
        packet_paths = packet_paths[: n // 60]
    coverage = Counter()
    shuttle_samples = []
    ocr_results = []
    manual_person = None
    manual_court = None
    movement_refs = defaultdict(list)
    for x in csvrows(reference / "deliverable/movement-proposals.csv"):
        movement_refs[int(x["frame_index"])].append(x)
    moving = []
    view_frame = None
    for frame, ref, ocr in packet_frames(
        packet_paths,
        n,
        m["width"],
        m["height"],
        Fraction(m["fps_num"], m["fps_den"]),
        expected_profile=receipt["effective_profile"],
    ):
        f = frame["f"]
        coverage["frames"] += 1
        coverage["valid_court"] += frame["cs"] == "VALID" and not frame["r"] and not frame["l"]
        coverage["detector_frame"] += bool(frame.get("do"))
        coverage["any_person"] += bool(frame["p"])
        coverage["two_or_more_people"] += len(frame["p"]) >= 2
        coverage["current_pose_frame"] += any(p.get("pf") == f and p.get("k") is not None for p in frame["p"])
        coverage["raw_shuttle_frame"] += frame.get("s") is not None
        assoc = frame.get("sa") or {}
        raw_xy = current_xy(frame.get("s"))
        selected = (
            current_xy(assoc.get("selected_xy"))
            if assoc.get("frame_idx") == f
            and assoc.get("status") == "observed"
            and assoc.get("association_status") in ("tracked", "reacquisition")
            else None
        )
        coverage["association_result_frame"] += bool(assoc)
        coverage["selected_observed_association_frame"] += selected is not None
        coverage["racket_current_frame"] += any(p.get("rf") == f and p.get("rk") is not None for p in frame["p"])
        h = court_h(frame, ref, cal)
        if court_proposals[f] == "anchor_pixel_match_proposal":
            coverage["independent_court_template_matches"] += 1
            coverage["pipeline_valid_on_independent_template_matches"] += h is not None
        if f in shuttle_rows:
            row = shuttle_rows[f]
            q = current_xy([float(row["x_px"]), float(row["y_px"])]) if row["x_px"] else None
            if q is not None:
                shuttle_samples.append(
                    {
                        "frame": f,
                        "reference_xy": q.tolist(),
                        "uncertainty_px": float(row["uncertainty_px"]),
                        "raw_xy": (raw_xy * scale).tolist() if raw_xy is not None else None,
                        "selected_xy": (selected * scale).tolist() if selected is not None else None,
                        "raw_error_px": float(np.linalg.norm(raw_xy * scale - q)) if raw_xy is not None else None,
                        "selected_error_px": float(np.linalg.norm(selected * scale - q))
                        if selected is not None
                        else None,
                        "court": frame["cs"],
                        "association_status": assoc.get("association_status"),
                    }
                )
        if f == person_ref["frame_index"]:
            view_frame = frame
            manual_person = compare_person(frame, person_ref["players"], scale)
            if h is not None:
                corners = project_h(h, [REFERENCE_POINTS[k] for k in court_ref["corner_order"]])
                if corners is not None:
                    corners *= scale
                    gt = np.asarray(court_ref["corners_xy"])
                    err = np.linalg.norm(corners - gt, axis=1)
                    manual_court = {
                        "frame": f,
                        "predicted_corners_xy": corners.tolist(),
                        "reference_corners_xy": gt.tolist(),
                        "corner_error_px": err.tolist(),
                        "stats": stat(err),
                    }
        score = score_rows[f]
        for observation in ocr:
            guess = decode_ocr(observation["r"])
            expected = (
                [int(score["an_score"]), int(score["intanon_score"])]
                if score["an_score"] != "" and score["intanon_score"] != ""
                else None
            )
            ocr_results.append(
                {
                    "frame": f,
                    "reference_status": score["status"],
                    "reference_cluster_id": score["cluster_id"],
                    "reference": expected,
                    "raw_rows": observation["r"],
                    "predicted": guess,
                    "exact": guess == expected if guess is not None and expected is not None else None,
                }
            )
        # Agreement only: proxy floor positions use a bbox bottom, not measured feet.
        if h is not None and movement_refs.get(f):
            inv = np.linalg.inv(h)
            for q in movement_refs[f]:
                side = q["side"]
                candidates = []
                for p in frame["p"]:
                    if not p.get("dm"):
                        continue
                    b = p["b"]
                    foot = np.array([(b[0] + b[2]) / 2, b[3]])
                    gp = project_h(inv, [foot])
                    if gp is None:
                        continue
                    if ("far" if gp[0, 1] > 0 else "near") != side:
                        continue
                    candidates.append((p, foot, gp[0]))
                # Never choose a person using proximity to reference when multiple possibilities.
                if len(candidates) != 1:
                    continue
                p, foot, gp = candidates[0]
                xy = np.array([float(q["foot_midpoint_x_px"]), float(q["foot_midpoint_y_px"])])
                independent_m = np.array([float(q["ground_proxy_x_m"]) - 3.05, 6.7 - float(q["ground_proxy_y_m"])])
                moving.append(
                    {
                        "frame": f,
                        "side": side,
                        "pixel_agreement_error": float(np.linalg.norm(foot * scale - xy)),
                        "ground_proxy_agreement_error_m": float(np.linalg.norm(gp - independent_m)),
                    }
                )
    assert coverage["frames"] == n
    metrics["frame_coverage"] = {
        **coverage,
        "note": "coverage counts, not accuracy; selected association may be unconfigured in cpu-dev",
    }
    metrics["direct_reviewed_shuttle"] = {
        "reference_visible": len(shuttle_samples),
        "unknown_excluded": len(shuttle_rows) - len(shuttle_samples),
        "reference_scope": "single-review visible positives only",
    }
    for kind in ("raw", "selected"):
        if kind == "selected" and not coverage["association_result_frame"]:
            metrics["direct_reviewed_shuttle"][kind] = {
                "status": "not configured or no association results",
                "recall_within_native_px": None,
            }
            continue
        errs = [x[kind + "_error_px"] for x in shuttle_samples if x[kind + "_error_px"] is not None]
        metrics["direct_reviewed_shuttle"][kind] = {
            "observations": len(errs),
            "coverage": ratio(len(errs), len(shuttle_samples)),
            "localization_error_px": stat(errs),
            "recall_within_native_px": {
                str(t): ratio(sum(e <= t for e in errs), len(shuttle_samples)) for t in (5, 10, 20)
            },
        }
    metrics["direct_player_pose_racket"] = manual_person
    metrics["direct_court_anchor"] = manual_court
    score_metrics = {}
    for scope, eligible in [
        (
            "single_review_exact_frame",
            [x for x in ocr_results if x["reference_status"] == "single_visual_review" and x["reference"] is not None],
        ),
        (
            "appearance_propagated_diagnostic",
            [x for x in ocr_results if x["reference_status"] != "single_visual_review" and x["reference"] is not None],
        ),
    ]:
        resolved = [x for x in eligible if x["predicted"] is not None]
        correct = sum(x["exact"] is True for x in resolved)
        score_metrics[scope] = {
            "eligible_emitted_reads": len(eligible),
            "resolved_named_pairs": len(resolved),
            "exact": correct,
            "conditional_accuracy": ratio(correct, len(resolved)),
            "exact_with_abstentions": ratio(correct, len(eligible)),
        }
    all_cluster_ids = {
        x["cluster_id"] for f, x in score_rows.items() if f < n and x["an_score"] != "" and x["cluster_id"] != "-1"
    }
    correct_clusters = {x["reference_cluster_id"] for x in ocr_results if x["exact"] is True}
    stable = []
    for e in live:
        if e.type != "broadcast_score":
            continue
        ref_score = score_rows[e.frame_start]
        expected = (
            [int(ref_score["an_score"]), int(ref_score["intanon_score"])] if ref_score["an_score"] != "" else None
        )
        guess = decode_ocr([(x["name"], x["points"]) for x in e.payload.get("rows", [])])
        stable.append(
            {
                "frame": e.frame_start,
                "reference": expected,
                "predicted": guess,
                "exact": guess == expected if guess is not None and expected is not None else None,
                "player_mapping": e.payload.get("player_mapping"),
            }
        )
    stable_eligible = [x for x in stable if x["reference"] is not None]
    stable_correct = sum(x["exact"] is True for x in stable_eligible)
    metrics["displayed_score_ocr"] = {
        "emitted_readings": len(ocr_results),
        "by_reference_status": score_metrics,
        "reference_appearance_clusters": len(all_cluster_ids),
        "correctly_read_reference_clusters": len(all_cluster_ids & correct_clusters),
        "cluster_recovery_rate": ratio(len(all_cluster_ids & correct_clusters), len(all_cluster_ids)),
        "confirmed_broadcast_events": {
            "count": len(stable),
            "reference_eligible": len(stable_eligible),
            "exact": stable_correct,
            "exact_with_abstention": ratio(stable_correct, len(stable_eligible)),
            "named_slot_mapping_count": sum(x["player_mapping"] is not None for x in stable),
        },
        "reviewed_rally_post_score_seen": any(
            x["predicted"] == rally["post_score"]
            and rally["score_transition_interval_frames"][0]
            <= x["frame"]
            < rally["score_transition_interval_frames"][1] + 60
            for x in ocr_results
        ),
        "scope": "same-frame OCR reads/cluster recovery against appearance-propagated observations; no whole-match reconstructed score accuracy inferred",  # noqa: E501
    }
    put(output / "broadcast-score-events-comparison.json", stable)
    metrics["movement_proposal_agreement"] = {
        "independent_comparison_rows": sum(len(x) for f, x in movement_refs.items() if f < n),
        "uniquely_matched_current_detection_rows": len(moving),
        "foot_proxy_error_px": stat([x["pixel_agreement_error"] for x in moving]),
        "ground_proxy_error_m": stat([x["ground_proxy_agreement_error_m"] for x in moving]),
        "speed_ground_truth": None,
        "status": "independent model-to-model agreement, not physical position/speed accuracy",
    }
    metrics["event_evidence_coverage"] = {
        "contacts_total": len(pred),
        "contact_status_counts": dict(Counter(x["contact_status"] for x in pred)),
        "physical_contact_status_counts": dict(Counter(x["physical_event_status"] for x in pred)),
        "impact_reason_counts": dict(Counter(reason for x in pred for reason in x["physical_impact_reasons"])),
        "stroke_class_counts": dict(Counter(x["family"] for x in pred)),
        "raw_actor_binding_present": sum(x["raw_actor_id"] is not None for x in pred),
        "rally_end_count": len(rally_predictions),
        "rally_winner_slots_present": sum(e.payload.get("winner") is not None for e in rally_predictions),
        "accepted_point_count": sum(e.type == "point" for e in live),
        "broadcast_score_events": sum(e.type == "broadcast_score" for e in live),
    }
    metrics["runtime_trace"] = trace_metrics(run, n if prefix_snapshot else None)
    metrics["not_evaluable"] = {
        "identity_IDF1_HOTA": "no dense independent physical identity labels",
        "segmentation": "no production segmentation mask in packet schema and only single approximate source polygon",
        "racket_dense": "one reviewed head sample",
        "physical_shuttle_speed": "monocular 30 fps no calibrated physical trajectory",
        "player_speed": "independent speed proxies, not physical reference",
        "full_match_rally_precision_recall": "not exhaustive reviewed boundaries",
        "full_match_point_score": "edited source with omitted rallies and no adjudicated points",
        "tactical_accuracy": "no dense independent adjudicated tactical labels",
        "live_latency": "offline CPU VOD run, no physical capture clock",
    }
    put(output / "matrix.json", metrics)
    put(output / "shuttle-samples.json", shuttle_samples)
    put(output / "ocr-readings.json", ocr_results)
    put(output / "movement-agreement-rows.json", moving)

    # Source-bound side-by-side visual diagnostic for direct sample. Ground
    # truth and current outputs are different colors and never merged.
    def frame_img(f):
        return cv2.imread(str(reference / "dataset/frames" / f"{f // 1000:03d}" / f"frame-{f:06d}.jpg"))

    def mark(img, xy, color, label):
        if xy is not None:
            x, y = map(lambda z: int(round(z)), xy)
            cv2.drawMarker(img, (x, y), color, cv2.MARKER_CROSS, 22, 3)
            cv2.putText(img, label, (x + 12, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    im = frame_img(1200)
    for q in person_ref["players"]:
        a, b, c, d = map(int, q["bbox_xyxy"])
        cv2.rectangle(im, (a, b), (c, d), (0, 255, 0), 3)
        mark(im, q["racket"]["head_center_xy"], (0, 255, 0), "review racket")
    if view_frame:
        for p in view_frame["p"]:
            a, b, c, d = (np.array(p["b"]) * np.tile(scale, 2)).astype(int)
            cv2.rectangle(im, (a, b), (c, d), (0, 165, 255), 3)
    if manual_court:
        for x, y in zip(manual_court["reference_corners_xy"], manual_court["predicted_corners_xy"], strict=True):
            mark(im, x, (0, 255, 0), "review")
            mark(im, y, (0, 165, 255), "pipeline")
    cv2.imwrite(str(output / "court-player-racket-1200.jpg"), im)
    for row in shuttle_samples:
        im = frame_img(row["frame"])
        mark(im, row["reference_xy"], (0, 255, 0), "review")
        mark(im, row["raw_xy"], (0, 165, 255), "pipeline raw")
        mark(im, row["selected_xy"], (255, 100, 0), "pipeline selected")
        cv2.imwrite(str(output / f"shuttle-{row['frame']:06d}.jpg"), im)
    verify_freeze(run, reference)
    from report_comparison import run as report

    report(output)
    print(
        json.dumps(
            {
                k: v
                for k, v in metrics.items()
                if k not in ("direct_reviewed_contact_and_shots", "external_human_anchor_alignment_diagnostic")
            },
            indent=2,
            default=str,
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--reference", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--prefix-snapshot", action="store_true")
    a = p.parse_args()
    run_compare(a.run.resolve(), a.reference.resolve(), a.output.resolve(), a.prefix_snapshot)
