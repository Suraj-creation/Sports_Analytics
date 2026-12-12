"""Produce a side-by-side matrix for two completed Test 1 backend runs.

The original matching, evidence status and denominators remain authoritative.
Supplemental distinct displayed-score states do not replace appearance clusters.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from compare_production import csvrows, digest, lines, load, verify_freeze


def fraction(count, denominator):
    return f"{count}/{denominator}" if denominator else "N/A"


def decimal(value, digits=2):
    return "N/A" if value is None else f"{value:.{digits}f}"


def percent(value):
    return "N/A" if value is None else f"{100 * value:.1f}%"


def distinct_score_states(matrix_root, reference):
    """Count unique game + exact displayed pair, not independent points."""
    rows = {int(x["source_frame_index"]): x for x in csvrows(reference / "scoreboard/source-score-observations.csv")}

    def state(row):
        return (row["game"], int(row["an_score"]), int(row["intanon_score"]))

    eligible = {
        state(x)
        for x in rows.values()
        if x["cluster_id"] != "-1" and all(x[k] for k in ("game", "an_score", "intanon_score"))
    }
    hits = {
        state(rows[x["frame"]])
        for x in load(matrix_root / "ocr-readings.json")
        if x["exact"] is True and all(rows[x["frame"]][k] for k in ("game", "an_score", "intanon_score"))
    }
    return {"reference_states": len(eligible), "correctly_read_states": len(eligible & hits)}


def read_completed(run, reference):
    verify_freeze(run, reference)
    receipt = load(run / "inference.json")
    root = run / "final-evaluation"
    matrix = load(root / "matrix.json")
    n = receipt["media"]["n_frames"]
    if (
        receipt["status"] != "analysed"
        or receipt["annotation_input"]
        or receipt["analysed_frames"] != n
        or receipt["frontier_frame"] != n - 1
        or matrix["run"]["frames"] != n
        or matrix["run"]["sha"] != receipt["sha"]
        or matrix["run"]["profile"] != receipt["profile"]["name"]
        or matrix["source_binding"]["exact_pts_frames"] != n
        or not matrix["source_binding"]["source_proxy_full_rational_pts_equal"]
    ):
        raise ValueError("requires full recorded backend analysis and exact source timebase")
    return receipt, root, matrix


def failure_trace(run, root, matrix):
    """Expose exact matching, underlying ledger events, and independent gates."""
    direct = matrix["direct_reviewed_contact_and_shots"]
    match = direct["all_live"]["3"]["matches"]
    by_id = {event["event_id"]: event for event in lines(run / "events-all.jsonl")}
    live = lines(run / "events-current.jsonl")
    matched = {row["prediction"]["event_id"]: row for row in match}
    matched_shots = {row["reference"]["shot_number"] for row in match}
    lo, hi = matrix["reviewed_rally"]["reference_interval"]
    rows = []
    for p in load(root / "actual-contact-stroke-predictions.json"):
        frame = p["frame_idx"]
        if not lo <= frame <= hi:
            continue
        event_id = p["event_id"]
        e = by_id[event_id]
        physical = e["payload"].get("physical_evidence") or {}
        # The measured extractor has already resolved stroke-to-contact
        # supersession; a stroke may reference the provisional contact ID.
        stroke_id = p.get("stroke_event_id")
        related = by_id[stroke_id]["payload"] if stroke_id is not None else {}
        rows.append(
            {
                "frame": frame,
                "event_id": event_id,
                "timing_evaluation": "matched" if event_id in matched else "false_positive",
                "reference": matched[event_id]["reference"] if event_id in matched else None,
                "physical_reliability": e["payload"].get("physical_event_status"),
                "physical_inputs": physical.get("inputs"),
                "impact_reasons": (physical.get("impact") or {}).get("reasons"),
                "trajectory_reasons": (physical.get("trajectory") or {}).get("reasons"),
                "rally_admission": e["payload"].get("rally_admission"),
                "stroke_family": p["family"],
                "stroke_context": {
                    k: related.get(k)
                    for k in (
                        "flight_endpoint",
                        "flight_time_s",
                        "speed_px_s",
                        "hitter_court_xy",
                        "is_serve",
                        "classification_context_source",
                        "classification_abstention_reason",
                    )
                },
            }
        )
    fn = []
    for ref in direct["reference_rows"]:
        if ref["shot_number"] in matched_shots:
            continue
        lo_ref, hi_ref = ref["interval"]
        nearby = [
            {"frame": e["frame_start"], "id": e["event_id"], "status": e["status"], "supersedes": e["supersedes"]}
            for e in by_id.values()
            if e["type"] == "contact" and lo_ref - 3 <= e["frame_start"] <= hi_ref + 3
        ]
        fn.append({"reference": ref, "nearby_ledger_events_including_retractions": nearby})
    stroke_rows = [event["payload"] for event in live if event["type"] == "stroke"]
    return {
        "scope": "Timing match ±3 frames only in the one reviewed rally; other events unreviewed.",
        "reviewed_candidates": rows,
        "false_negatives": fn,
        "full_stroke_diagnostics": {
            "count": len(stroke_rows),
            "missing_supported_endpoint": sum(x.get("flight_time_s") is None for x in stroke_rows),
            "missing_outgoing_speed": sum(x.get("speed_px_s") is None for x in stroke_rows),
            "missing_hitter_court_geometry": sum(x.get("hitter_court_xy") is None for x in stroke_rows),
            "abstention_reasons": dict(Counter(x.get("classification_abstention_reason", "none") for x in stroke_rows)),
            "note": "Missing-input counts can overlap; absence of geometry can be legitimate at serves.",
        },
        "full_rally_rule_checks": dict(
            Counter(e["payload"].get("rule_check") for e in live if e["type"] == "rally_end")
        ),
    }


def compact(arm, root, reference):
    run, cov = arm["run"], arm["frame_coverage"]
    court = arm["direct_court_anchor"]
    people = {p["court_side"]: p for p in arm["direct_player_pose_racket"]}
    shuttle = arm["direct_reviewed_shuttle"]
    n_joints = sum(x["annotated_visible_joints"] for x in people.values())
    good_joints = sum(v <= 10 for x in people.values() for v in x["current_joint_errors_px"].values())
    racket = next((x["racket"] for x in people.values() if x.get("racket")), None)
    event = arm["event_evidence_coverage"]
    direct = arm["direct_reviewed_contact_and_shots"]
    match = direct["all_live"]["3"]
    det, cls, joint = match["detection"], match["class_on_matched_known"], match["joint_contact_family"]
    phys = direct["physically_supported_only"]["3"]["detection"]
    side = direct.get("exploratory_geometry_side_attribution", {})
    ext = arm["external_human_anchor_alignment_diagnostic"]["timing_and_class_agreement"]["10"]["detection"]
    rally = arm["reviewed_rally"]
    ocr = arm["displayed_score_ocr"]
    direct_ocr = ocr["by_reference_status"]["single_review_exact_frame"]
    prop_ocr = ocr["by_reference_status"]["appearance_propagated_diagnostic"]
    states = distinct_score_states(root, reference)
    move = arm["movement_proposal_agreement"]
    return {
        "frames": fraction(run["frames"], cov["frames"]),
        "pts": fraction(arm["source_binding"]["exact_pts_frames"], run["frames"]),
        "seconds": decimal(run["elapsed_seconds"], 1),
        "fps": decimal(run["end_to_end_fps"]),
        "court_px": decimal(court["stats"]["mean"] if court else None),
        "court_template": fraction(
            cov["pipeline_valid_on_independent_template_matches"], cov["independent_court_template_matches"]
        ),
        "court_valid": fraction(cov["valid_court"], cov["frames"]),
        "far_box_iou": percent(people.get("far", {}).get("bbox_iou")),
        "near_box_iou": percent(people.get("near", {}).get("bbox_iou")),
        "pose": fraction(good_joints, n_joints),
        "racket": (
            decimal(racket["raw_head_error_px"]) + " px"
            if racket and racket["raw_head_error_px"] is not None
            else "Not detected"
        ),
        "detector_frames": fraction(cov["detector_frame"], cov["frames"]),
        "pose_frames": fraction(cov["current_pose_frame"], cov["frames"]),
        "racket_frames": fraction(cov["racket_current_frame"], cov["frames"]),
        "raw_shuttle_frames": fraction(cov["raw_shuttle_frame"], cov["frames"]),
        "raw_shuttle": percent(shuttle["raw"]["recall_within_native_px"]["10"]),
        "raw_shuttle_error": decimal(shuttle["raw"]["localization_error_px"]["mean"]),
        "associated_shuttle": percent((shuttle["selected"].get("recall_within_native_px") or {}).get("10")),
        "associated_shuttle_frames": fraction(cov["selected_observed_association_frame"], cov["frames"]),
        "movement_coverage": fraction(
            move["uniquely_matched_current_detection_rows"], move["independent_comparison_rows"]
        ),
        "movement_error": decimal(move["ground_proxy_error_m"]["mean"]),
        "contacts": str(event["contacts_total"]),
        "tp_fp_fn": f"{det['tp']} / {det['fp']} / {det['fn']}",
        "precision": percent(det["precision"]),
        "recall": percent(det["recall"]),
        "f1": percent(det["f1"]),
        "physical_tp_fp_fn": f"{phys['tp']} / {phys['fp']} / {phys['fn']}",
        "side_joint": fraction(side.get("matching_side", 0), direct["reference_contacts"]),
        "named_hitter": "N/A (no binding)",
        "class_on_match": fraction(cls["correct"], cls["support"]),
        "class_resolved_on_match": fraction(cls["resolved"], cls["support"]),
        "class_joint": fraction(joint["tp"], joint["references"]),
        "unknown_strokes": str(event["stroke_class_counts"].get("unknown", 0)),
        "rally_iou": percent(rally["best_iou"]),
        "rally_segments": "; ".join(f"{x['frame_start']}–{x['frame_end']}" for x in rally["overlapping_predictions"])
        or "None",
        "anchors": fraction(ext["matched"], ext["reference_support"]),
        "ocr_reviewed": fraction(direct_ocr["exact"], direct_ocr["eligible_emitted_reads"]),
        "ocr_propagated": fraction(prop_ocr["exact"], prop_ocr["eligible_emitted_reads"]),
        "ocr_clusters": fraction(ocr["correctly_read_reference_clusters"], ocr["reference_appearance_clusters"]),
        "ocr_states": fraction(states["correctly_read_states"], states["reference_states"]),
        "ocr_new_score_seen": "Yes" if ocr["reviewed_rally_post_score_seen"] else "No",
        "broadcast": str(event["broadcast_score_events"]),
        "points": str(event["accepted_point_count"]),
        "rally_winners": str(event["rally_winner_slots_present"]),
        "dense": "N/A",
    }


ROWS = (
    ("Media", "frames", "Analysed canonical frames", "Complete backend run"),
    ("Media", "pts", "Exactly aligned source timestamps", "All source/proxy frames; rational PTS"),
    ("Runtime", "seconds", "Execution time (seconds)", "Offline CPU with trace; not live latency"),
    ("Runtime", "fps", "Throughput (frames/s)", "Same video, actual CPU execution"),
    ("Court", "court_px", "Mean corner error (native px)", "Four corners in one reviewed frame"),
    ("Court", "court_template", "Valid vs independent court proposals", "Conditional diagnostic, not dense gold"),
    ("Court", "court_valid", "Valid court frames", "Coverage, not accuracy"),
    ("Player", "far_box_iou", "Far player box IoU", "One reviewed frame"),
    ("Player", "near_box_iou", "Near player box IoU", "One reviewed frame"),
    ("Player", "detector_frames", "Fresh detector frames", "Coverage; not detection accuracy"),
    ("Pose", "pose", "Visible joints within 10 native px", "23 reviewed joints in one frame"),
    ("Pose", "pose_frames", "Fresh pose frames", "Coverage; not pose accuracy"),
    ("Racket", "racket", "Far racket head at frame 1200", "One approximate reviewed head; dense accuracy N/A"),
    ("Racket", "racket_frames", "Current racket observations", "Coverage; not verified racket contacts"),
    (
        "Shuttle",
        "raw_shuttle",
        "Raw localization within 10 native px",
        "44 visible reviewed frames; 3 ambiguous excluded",
    ),
    (
        "Shuttle",
        "raw_shuttle_error",
        "Mean raw localization error (px)",
        "Conditional on observed visible reviewed positions",
    ),
    ("Shuttle", "raw_shuttle_frames", "Raw detection coverage", "Presence of model output, not dense recall"),
    (
        "Shuttle",
        "associated_shuttle",
        "Selected association within 10 native px",
        "Same 44 points; not physical identity",
    ),
    (
        "Shuttle",
        "associated_shuttle_frames",
        "Current associated observations",
        "Coverage; association may be unavailable",
    ),
    ("Movement", "movement_coverage", "Comparable foot-projection rows", "Model-to-model diagnostic only"),
    ("Movement", "movement_error", "Mean foot-projection disagreement (m)", "Not physical ground truth or speed"),
    ("Contact", "contacts", "All live candidate contact events", "Unreviewed full-video events cannot be called false"),
    ("Contact", "tp_fp_fn", "TP / FP / FN (±3 frames)", "13 directly reviewed impacts in one rally"),
    ("Contact", "precision", "Precision (±3 frames)", "One reviewed rally"),
    ("Contact", "recall", "Recall (±3 frames)", "One reviewed rally"),
    ("Contact", "f1", "F1 (±3 frames)", "One reviewed rally"),
    ("Impact", "physical_tp_fp_fn", "Physically supported TP / FP / FN", "Probable or confirmed; same 13 references"),
    ("Hitter", "side_joint", "Joint timing + geometric side", "Side hypothesis only, not named identity"),
    ("Hitter", "named_hitter", "Named hitter accuracy", "No independent episode/name binding"),
    ("Shot class", "class_on_match", "Correct on matched known families", "Unknowns are not correct"),
    ("Shot class", "class_resolved_on_match", "Resolved on matched known families", "Coverage, not accuracy"),
    ("Shot class", "class_joint", "Joint timing + correct family", "All independently reviewed known families"),
    ("Shot class", "unknown_strokes", "Unknown stroke events", "Explicit abstentions; full video"),
    ("Rally", "rally_iou", "Best reviewed rally IoU", "One reference interval: 831–1251"),
    ("Rally", "rally_segments", "Overlapping predicted rally intervals", "Inclusive canonical frame numbers"),
    ("Contact", "anchors", "Matched approximate external anchors", "±10 frames, not exhaustive negatives"),
    ("OCR", "ocr_reviewed", "Exact direct representative reads", "Only exact-frame observations; N/A if none"),
    (
        "OCR",
        "ocr_propagated",
        "Exact eligible propagated reads",
        "Conditional on emitted reads, not full score accuracy",
    ),
    ("OCR", "ocr_clusters", "Recovered appearance clusters", "Same 56 reviewed clusters"),
    ("OCR", "ocr_states", "Distinct displayed score states", "Supplemental: unique (game, score pair)"),
    ("OCR", "ocr_new_score_seen", "Reviewed rally post-score seen", "Not evidence of an accepted point"),
    ("Score", "broadcast", "Visible broadcast-score events", "May repeat or omit states; not accepted points"),
    ("Score", "rally_winners", "Rally winner slots assigned", "Requires supported slot binding"),
    ("Score", "points", "Accepted points", "No full-match accepted-score denominator"),
    (
        "Dense evaluation",
        "dense",
        "Identity / masks / physical speed / live latency",
        "Insufficient independent reference",
    ),
)


def report_pair(baseline, candidate, reference, output):
    a_receipt, a_root, a = read_completed(baseline, reference)
    b_receipt, b_root, b = read_completed(candidate, reference)
    a_contacts = a["direct_reviewed_contact_and_shots"]
    b_contacts = b["direct_reviewed_contact_and_shots"]
    if (
        a_receipt["source_sha256"] != b_receipt["source_sha256"]
        or a_receipt["proxy_sha256"] != b_receipt["proxy_sha256"]
        or a_receipt["media"] != b_receipt["media"]
        or a_contacts["reference_rows"] != b_contacts["reference_rows"]
        or digest(baseline / "annotation-freeze.sha256") != digest(candidate / "annotation-freeze.sha256")
        or load(baseline / "metric-protocol.json")["metrics"] != load(candidate / "metric-protocol.json")["metrics"]
    ):
        raise ValueError("paired report requires identical source/proxy and frozen annotation populations/metrics")
    values = (
        compact(a, a_root, reference),
        compact(b, b_root, reference),
    )
    output.mkdir(parents=True, exist_ok=False)
    header = ("Component", "Metric", "Frozen incumbent", "Fresh challenger", "Scope")
    matrix = [(component, title, values[0][key], values[1][key], scope) for component, key, title, scope in ROWS]
    with (output / "paired-matrix.csv").open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(matrix)
    lines = [
        "# Test 1 iteration 2 — measured full backend comparison",
        "",
        "One exposed edited singles recording; development evidence, not held-out validation.",
        "Fresh CPU inference in both arms, original reference and scoring rules frozen.",
        "",
        "| " + " | ".join(header) + " |",
        "|---|---|---:|---:|---|",
        *("| " + " | ".join(row) + " |" for row in matrix),
    ]
    (output / "paired-matrix.md").write_text("\n".join(lines) + "\n")
    (output / "paired-matrix.json").write_text(
        json.dumps(
            {
                "source_sha256": a_receipt["source_sha256"],
                "proxy_sha256": a_receipt["proxy_sha256"],
                "incumbent_receipt_sha256": digest(baseline / "inference.json"),
                "challenger_receipt_sha256": digest(candidate / "inference.json"),
                "incumbent_matrix_sha256": digest(a_root / "matrix.json"),
                "challenger_matrix_sha256": digest(b_root / "matrix.json"),
                "rows": [dict(zip(header, row, strict=True)) for row in matrix],
            },
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )
    (output / "paired-failure-trace.json").write_text(
        json.dumps(
            {
                "incumbent": failure_trace(baseline, a_root, a),
                "challenger": failure_trace(candidate, b_root, b),
            },
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("baseline", "candidate", "reference", "output"):
        parser.add_argument(f"--{arg}", type=Path, required=True)
    args = parser.parse_args()
    report_pair(*(getattr(args, x).resolve() for x in ("baseline", "candidate", "reference", "output")))
