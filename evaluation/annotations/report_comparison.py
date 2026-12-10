"""Human-readable measured matrix from compare_production's JSON artifact."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def fmt(x, dec=2):
    return "N/A" if x is None else f"{x:.{dec}f}"


def pc(x):
    return "N/A" if x is None else f"{x * 100:.1f}%"


def read(path):
    return json.loads(path.read_text())


def run(path):
    d = read(path / "matrix.json")
    r = d["run"]
    c = d["frame_coverage"]
    n = r["frames"]
    sh = d["direct_reviewed_shuttle"]
    direct = d["direct_reviewed_contact_and_shots"]["all_live"]
    main = direct["3"]
    ct = main["detection"]
    cl = main["class_on_matched_known"]
    court = d["direct_court_anchor"]
    persons = d["direct_player_pose_racket"] or []
    rr = d["reviewed_rally"]
    ocr = d["displayed_score_ocr"]["by_reference_status"]
    prop = ocr["appearance_propagated_diagnostic"]
    single = ocr["single_review_exact_frame"]
    ex = d["external_human_anchor_alignment_diagnostic"]
    xe = ex["timing_and_class_agreement"]["10"]
    move = d["movement_proposal_agreement"]
    event = d.get("event_evidence_coverage", {})
    rows = [
        (
            "Source/canonical identity",
            "exact rational PTS / complete source frames",
            f"{d['source_binding']['exact_pts_frames']}",
            "verified source/proxy media; no time offset fitted",
        ),
        (
            "Court geometry",
            "4 reviewed native-image corners",
            f"{fmt(court['stats']['mean'] if court else None)} px mean error",
            "single-frame approximate visual reference",
        ),
        (
            "Court coverage",
            "independent anchor pixel-match proposals",
            f"{c['pipeline_valid_on_independent_template_matches']}/{c['independent_court_template_matches']}",
            "diagnostic agreement, not fully reviewed court truth",
        ),
        (
            "Player detection",
            "reviewed two boxes at frame 1200",
            ", ".join(f"{q['court_side']}: IoU {fmt(q['bbox_iou'], 3)}" for q in persons),
            "exact current detection freshness separately recorded",
        ),
        (
            "Pose",
            "23 manually visible COCO joints in one frame",
            f"{sum(sum(v <= 10 for v in q['current_joint_errors_px'].values()) for q in persons)}/{sum(q['annotated_visible_joints'] for q in persons)} within 10 px",  # noqa: E501
            "single-frame sample only",
        ),
        ("Player segmentation", "no production instance mask in packet", "N/A", "not a measured failure rate"),
        (
            "Shuttle localization",
            "44 directly reviewed visible positives",
            f"{round(sh['raw']['recall_within_native_px']['10'] * sh['reference_visible'])}/{sh['reference_visible']} within 10 px; mean {fmt(sh['raw']['localization_error_px']['mean'])} px",  # noqa: E501
            "3 ambiguous excluded; no unreviewed negatives",
        ),
        (
            "Shuttle association",
            "current observed association frames",
            str(c["selected_observed_association_frame"]),
            "association unavailable in this profile if no results; not localization recall",
        ),
        (
            "Racket localization",
            "far racket head at reviewed frame 1200",
            ", ".join(
                "not detected"
                if q["racket"]["raw_head_error_px"] is None
                else fmt(q["racket"]["raw_head_error_px"]) + " px"
                for q in persons
                if q["racket"]
            )
            or "N/A",
            "raw current ellipse only; no dense racket truth",
        ),
        (
            "Contact timing",
            "13 reviewed impacts, ±3 frames",
            f"{ct['tp']} TP, {ct['fp']} FP, {ct['fn']} FN; F1 {pc(ct['f1'])}",
            "kinematic candidate event evaluation; physical confirmed separately",
        ),
        (
            "Shot class",
            "known native12 families of matched contacts ±3 frames",
            f"{cl['correct']}/{cl['support']} correct; {cl['resolved']} resolved",
            "unknown is an abstention and not correct",
        ),
        (
            "Named hitter",
            "independent named episode mapping",
            "N/A",
            "no roster binding; track/slot not person identity",
        ),
        (
            "Rally boundary",
            "one fully reviewed active interval",
            f"best IoU {pc(rr['best_iou'])}; {len(rr['overlapping_predictions'])} overlaps",
            "last contact and terminal floor touch separate",
        ),
        (
            "Point outcome",
            "reviewed rally; predicted overlapping rally point events",
            str(sum(len(x["point_events"]) for x in rr["overlapping_predictions"])),
            "named winner/point evaluation unavailable if no binding; no invented score",
        ),
        (
            "Scoreboard OCR",
            "direct representative frames with emitted reading",
            f"{single['exact']}/{single['eligible_emitted_reads']}",
            "no overlap is N/A, not 0% accuracy",
        ),
        (
            "Scoreboard OCR diagnostic",
            "emitted reads at appearance-propagated stable frames",
            f"{prop['exact']}/{prop['eligible_emitted_reads']}; {pc(prop['exact_with_abstentions'])}",
            "not independently adjudicated per-frame labels",
        ),
        (
            "Score state coverage",
            "reviewed representative appearance clusters",
            f"{d['displayed_score_ocr'].get('correctly_read_reference_clusters', 'N/A')}/{d['displayed_score_ocr'].get('reference_appearance_clusters', 'N/A')}",  # noqa: E501
            "correct read within independently propagated cluster; not score transition accuracy",
        ),
        (
            "Reviewed rally score update",
            "source-visible 0:1 → 1:1 interval",
            str(d["displayed_score_ocr"].get("reviewed_rally_post_score_seen", "N/A")),
            "raw named score read within source interval plus one configured sampling period; not accepted point",
        ),
        (
            "External human stroke anchors",
            "approximate timed anchors, ±10 frames",
            f"{xe['detection']['matched']}/{xe['detection']['reference_support']}; recall {pc(xe['detection']['reference_recall'])}",  # noqa: E501
            "external alignment diagnostic; unmatched predictions not false positives",
        ),
        (
            "Movement proxy agreement",
            "unique current person detection vs independent model pose-foot proposal",
            f"{move['uniquely_matched_current_detection_rows']}/{move['independent_comparison_rows']}; {fmt(move['ground_proxy_error_m']['mean'])} m mean",  # noqa: E501
            "not actual physical speed or verified body ground point",
        ),
        (
            "True shuttle/player 3D speed",
            "no calibrated independent 3D or speed truth",
            "N/A",
            "cannot measure from this pilot",
        ),
        (
            "Offline end-to-end runtime",
            f"{n} processed frames",
            f"{fmt(r['end_to_end_fps'])} fps; {fmt(r['elapsed_seconds'])} s",
            "CPU-dev only, not real-time capture latency",
        ),
    ]
    with (path / "measured-matrix.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["component", "reference_population", "observed_result", "evidence_limit"])
        w.writerows(rows)
    t = [
        "# Test 1: current production pipeline vs independent annotation pilot",
        "",
        f"**Run status:** {d['run_status']}. **Code:** `{r['sha']}`. **Profile:** `{r['profile']}`. **Analysed:** {n} frames.",  # noqa: E501
        "This is a real evaluation against frozen source-bound single-review evidence and separate external alignment diagnostics; **not a certified full-match gold benchmark**. No annotation was provided to inference.",  # noqa: E501
        "",
        "| Component | Reference population | Measured result | Evidence limit |",
        "|---|---|---|---|",
    ]
    for row in rows:
        t.append("| " + " | ".join(str(v).replace("|", "/") for v in row) + " |")
    t.extend(
        [
            "",
            "## Contact timing: reviewed rally (13 impacts)",
            "",
            "| Tolerance (frames) | TP | FP | FN | Precision | Recall | F1 | Matched mean error (frames) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for a, m in direct.items():
        q = m["detection"]
        t.append(
            f"| {a} | {q['tp']} | {q['fp']} | {q['fn']} | {pc(q['precision'])} | {pc(q['recall'])} | {pc(q['f1'])} | {fmt(m['distance_to_interval_frames']['mean'])} |"  # noqa: E501
        )
    t.extend(
        [
            "",
            "## Shot family at ±3 frames",
            "",
            "| Native family | Reviewed support | Predicted | Correct | End-to-end recall | F1 |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for k, v in main["per_class"].items():
        t.append(f"| {k} | {v['references']} | {v['predictions']} | {v['tp']} | {pc(v['recall'])} | {pc(v['f1'])} |")
    t.extend(
        [
            "",
            "## Direct contact matches (±3 frames)",
            "",
            "| Shot no. | Reviewed interval | Reference family | Pipeline frame | Prediction | Error frames | Physical status |",  # noqa: E501
            "|---:|---|---|---:|---|---:|---|",
        ]
    )
    matches = {x["reference"]["shot_number"]: x for x in main["matches"]}
    reference_by_num = {q["shot_number"]: q for q in d["direct_reviewed_contact_and_shots"].get("reference_rows", [])}
    # All missing references remain clearly visible, even if never matched.
    for i in range(1, d["direct_reviewed_contact_and_shots"]["reference_contacts"] + 1):
        q = matches.get(i)
        if q is None:
            ref = reference_by_num.get(i)
            t.append(
                f"| {i} | {ref['interval'] if ref else 'see frozen reviewed contact CSV'} | {ref['family'] if ref else '—'} | — | missed | — | — |"  # noqa: E501
            )
            continue
        a, b = q["reference"], q["prediction"]
        t.append(
            f"| {i} | {a['interval']} | {a['family']} | {b['frame_idx']} | {b['family']} | {q['distance_frames']} | {b['physical_event_status']} |"  # noqa: E501
        )
    extra = d["direct_reviewed_contact_and_shots"].get("physically_supported_only")
    if extra:
        v = extra["3"]["detection"]
        t.append(
            f'\nPhysical-evidence-supported contacts at ±3 frames: {v["tp"]}/{v["references"]}, {v["predictions"]} predicted, F1 {pc(v["f1"])}. Event status "confirmed" alone does not imply physical impact support.'  # noqa: E501
        )
    side = d["direct_reviewed_contact_and_shots"].get("exploratory_geometry_side_attribution")
    if side:
        t.append(
            f"\nExploratory geometric-side attribution (not named identity): {side['matching_side']}/{side['resolved_side_hypotheses']} resolved side hypotheses match; {side['matched_contacts']} matched impacts."  # noqa: E501
        )
    t.extend(["", "## Full/prefix coverage and evidence", "", "| Measure | Count |", "|---|---:|"])
    for k, v in c.items():
        if isinstance(v, int):
            t.append(f"| {k} | {v} |")
    for k, v in event.items():
        t.append(f"| {k} | {v!s} |")
    t.extend(["", "## Runtime trace", "", "| Stage | Spans | Mean ms | p95 ms |", "|---|---:|---:|---:|"])
    for k, v in sorted(d.get("runtime_trace", {}).get("component_host_wall_spans_ms", {}).items()):
        t.append(f"| {k} | {v['count']} | {fmt(v['mean'])} | {fmt(v['p95'])} |")
    t.append("\nNested spans overlap; the elapsed time is the actual host wall time, not a sum of all stages.")
    t.extend(["", "## Not evaluable with this annotation pilot", ""])
    for k, v in d["not_evaluable"].items():
        t.append(f"- **{k}:** {v}.")
    t.extend(
        [
            "",
            "## First downstream failure",
            "",
            "In this CPU profile, TrackNetV3 produces accurate raw visible shuttle locations in the reviewed window. The selected association provider does not emit typed evidence. Current contact candidates therefore retain insufficient physical impact evidence (see the event payloads), which flows into unknown shot classifications and fragmented rallies. No acceptance of a point is manufactured from a visible broadcast score. Treat these as measured profile-specific observations, not a conclusion about untested CUDA performance.",  # noqa: E501
            "See matrix.json for all tolerance matches, per-class confusion, exact evidence, the event export, and source-frame visual overlays.",  # noqa: E501
        ]
    )
    (path / "measured-matrix.md").write_text("\n".join(t) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path", type=Path)
    run(p.parse_args().path)
