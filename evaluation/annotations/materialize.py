"""Join source-bound evidence without upgrading unreviewed predictions to gold."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np


def read_csv(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def jsonl(path):
    with path.open() as f:
        for line in f:
            yield json.loads(line)


def dump(path, x):
    path.write_text(json.dumps(x, indent=2, allow_nan=False) + "\n")


def project(homography, xy):
    p = homography @ np.array([*xy, 1.0])
    if abs(p[2]) < 1e-9:
        return None
    return (p[:2] / p[2]).tolist()


def frame_index(row):
    return int(row["frame_index"])


def run(root):
    out = root / "deliverable"
    out.mkdir(exist_ok=False)
    dataset = root / "dataset"
    manifest = json.loads((dataset / "manifest.json").read_text())
    n = manifest["decoded_frame_count"]
    court = json.loads((root / "court/court-anchor.json").read_text())
    homography = np.array(court["pixels_to_ground_m"])
    reviews = {(int(x["game"]), int(x["reference_rally"])): x for x in read_csv(root / "verified/rally-review.csv")}
    contact = {int(x["shot_number"]): x for x in read_csv(root / "verified/rally-1-2-contacts.csv")}
    shuttle = {int(x["frame_index"]): x for x in read_csv(root / "verified/shuttle-review.csv")}
    manual_rally = json.loads((root / "verified/rally-1-2.json").read_text())
    alignment = json.loads((root / "alignment/rally-alignment.json").read_text())
    active = [None] * n
    rally_rows = []
    for x in alignment:
        k = (x["game"], x["reference_rally"])
        review = reviews.get(k)
        status = review["status"] if review else "unmapped"
        row = {
            **x,
            "review_status": status,
            "review_note": review["notes"] if review else "No alignment candidate retained",
            "review_sheet": review["review_sheet"] if review else None,
            "start_interval_frames": None,
            "end_interval_frames": None,
            "verified_winner": None,
        }
        if k == (1, 2):
            row.update(
                start_interval_frames=manual_rally["serve_contact_interval_frames"],
                end_interval_frames=manual_rally["terminal_floor_contact_interval_frames"],
                verified_winner=manual_rally["winner"],
                review_status="single_visual_review_full_rally",
            )
        if status == "anchor_match":
            start = x["source_first_hit_frame"]
            end = x["source_last_hit_frame"]
            if k == (1, 2):
                start = 831
                end = 1251
            for i in range(start, end + 1):
                assert active[i] is None, ("Overlapping rally coverage", i)
                active[i] = k
        rally_rows.append(row)
    dump(out / "rallies.json", rally_rows)
    strokes = []
    for s in jsonl(root / "alignment/strokes-external-alignment-proposals.jsonl"):
        k = (s["game"], s["reference_rally"])
        review = reviews.get(k)
        status = review["status"] if review else "unmapped"
        s["rally_anchor_review_status"] = status
        s["direct_review_contact_interval_frames"] = None
        s["direct_review_contact_interval_seconds"] = None
        if k == (1, 2):
            c = contact[s["stroke_number"]]
            interval = [int(c[x]) for x in ("first_frame", "last_frame")]
            s["direct_review_contact_interval_frames"] = interval
            s["direct_review_contact_interval_seconds"] = [i / 30 for i in interval]
            s["contact_visibility"] = "single_visual_review_inferred_impact_interval"
            s["direct_review_evidence"] = c["contact_evidence"]
            s["direct_review_sheet"] = c["review_sheet"]
            s["status"] = "single_visual_review_with_external_class_corroboration"
        strokes.append(s)
    with (out / "strokes.jsonl").open("w") as f:
        for x in strokes:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    with (out / "strokes.csv").open("w", newline="") as f:
        keys = [
            "game",
            "reference_rally",
            "stroke_number",
            "hitter_external_name",
            "shot_type",
            "shot_type_raw",
            "source_frame_index",
            "source_seconds",
            "direct_review_contact_interval_frames",
            "direct_review_contact_interval_seconds",
            "status",
            "rally_anchor_review_status",
            "contact_visibility",
            "reference_line",
            "external_original_frame",
        ]
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(strokes)
    scores = read_csv(root / "scoreboard/source-score-observations.csv")
    count = Counter()
    movement_count = 0
    # Pose and foot proxies are safe only within a single court/anchor-matched
    # rally and contiguous frame windows. The name is an episode mapping, not
    # a person re-identification classifier output. No interpolation across
    # camera cuts, missing poses, or rally boundaries.
    last = {"near": None, "far": None}
    hist = {"near": [], "far": []}
    with (out / "frame-evidence.jsonl").open("w") as fe, (out / "movement-proposals.csv").open("w", newline="") as mv:
        movement = csv.writer(mv)
        movement.writerow(
            [
                "frame_index",
                "source_pts",
                "source_seconds",
                "game",
                "reference_rally",
                "side",
                "name_hypothesis",
                "foot_midpoint_x_px",
                "foot_midpoint_y_px",
                "ground_proxy_x_m",
                "ground_proxy_y_m",
                "window_seconds",
                "ground_proxy_speed_mps",
                "status",
            ]
        )
        streams = [
            jsonl(dataset / "frames.jsonl"),
            jsonl(dataset / "proposals.jsonl"),
            jsonl(root / "court/court-frames.jsonl"),
            jsonl(root / "pose/pose-proposals.jsonl"),
        ]
        for i, (fr, pr, cr, po) in enumerate(zip(*streams, strict=True)):
            assert all(frame_index(x) == i for x in (fr, pr, cr, po))
            assert fr["source_pts"] == pr["source_pts"] == po["source_pts"]
            count["frames"] += 1
            score = scores[i]
            assert int(score["source_frame_index"]) == i
            count["court_template_matched"] += cr["court_id"] is not None
            count["score_read_or_propagated"] += bool(score["game"])
            count["score_single_visual_review"] += score["status"] == "single_visual_review"
            count["person_candidates"] += len(pr["person_candidates"])
            count["frames_with_person_candidate"] += bool(pr["person_candidates"])
            count["frames_with_shuttle_candidates"] += bool(pr["shuttle_candidates"])
            count["shuttle_candidates"] += len(pr["shuttle_candidates"])
            count["pose_detections"] += sum(x["landmarks"] is not None for x in po["candidates"])
            count["mask_proposals"] += sum(x["segmentation"] is not None for x in po["candidates"])
            count["frames_with_two_pose_proposals"] += sum(x["landmarks"] is not None for x in po["candidates"]) == 2
            review = shuttle.get(i)
            rally = active[i]
            count["shuttle_reviewed_frames"] += review is not None
            count["shuttle_reviewed_visible"] += bool(review and review["x_px"])
            count["anchor_matched_rally_frames"] += rally is not None
            contacts = [num for num, c in contact.items() if int(c["first_frame"]) <= i <= int(c["last_frame"])]
            frame = {
                "frame_index": i,
                "source_pts": fr["source_pts"],
                "source_seconds": fr["source_seconds"],
                "source_path": fr["frame_path"],
                "court_status": "single_visual_review" if i == 1200 else cr["status"],
                "person_candidate_count": len(pr["person_candidates"]),
                "pose_candidate_count": sum(x["landmarks"] is not None for x in po["candidates"]),
                "mask_candidate_count": sum(x["segmentation"] is not None for x in po["candidates"]),
                "shuttle_candidate_count": len(pr["shuttle_candidates"]),
                "shuttle_direct_review": review if review else None,
                "score": {k: int(score[k]) for k in ("game", "an_score", "intanon_score")} if score["game"] else None,
                "score_status": score["status"],
                "rally_anchor_match": list(rally) if rally else None,
                "contact_interval_membership": contacts,
                "contact_status": "single_visual_review_interval" if contacts else "unreviewed_no_negative_assertion",
                "person_pose_racket_direct_review": "verified/player-pose-racket-1200.json" if i == 1200 else None,
            }
            fe.write(json.dumps(frame) + "\n")
            for side in ("near", "far"):
                candidates = [c for c in po["candidates"] if c["region_hint"] == side and c["landmarks"] is not None]
                # Reset on any missing, geometry failure, rally change, cut
                # or insufficient foot landmark visibility.
                if not rally or not cr["court_id"] or len(candidates) != 1 or pr["changed_fraction"] > 0.075:
                    hist[side] = []
                    last[side] = None
                    continue
                lm = candidates[0]["landmarks"]
                foot = [lm[k] for k in (29, 30, 31, 32) if lm[k]["visibility"] >= 0.65 and lm[k]["presence"] >= 0.65]
                if len(foot) < 2:
                    hist[side] = []
                    last[side] = None
                    continue
                xy = np.mean([[p["x_px"], p["y_px"]] for p in foot], axis=0).tolist()
                ground = project(homography, xy)
                if (
                    ground is None
                    or not (-1 <= ground[0] <= 7.1 and -1.5 <= ground[1] <= 14.9)
                    or (side == "near" and ground[1] < 6.0)
                    or (side == "far" and ground[1] > 7.4)
                ):
                    hist[side] = []
                    last[side] = None
                    continue
                if last[side] != (rally, i - 1):
                    hist[side] = []
                hist[side].append((i, ground))
                last[side] = (rally, i)
                hist[side] = hist[side][-7:]
                speed = None
                window = None
                if len(hist[side]) == 7:
                    window = (i - hist[side][0][0]) / 30
                    v = float(np.linalg.norm(np.array(ground) - hist[side][0][1]) / window)
                    if v <= 12:
                        speed = v  # reject impossible proxy jumps, no clipping
                name = (
                    ("An Se Young" if side == "far" else "Ratchanok Intanon")
                    if rally[0] == 1
                    else ("An Se Young" if side == "near" else "Ratchanok Intanon")
                )
                movement.writerow(
                    [
                        i,
                        fr["source_pts"],
                        fr["source_seconds"],
                        *rally,
                        side,
                        name,
                        *xy,
                        *ground,
                        window,
                        speed,
                        "machine_ground_projection_proxy_not_measured_speed",
                    ]
                )
                movement_count += 1
                count["movement_speed_proposals"] += speed is not None
    assert count["frames"] == n
    count["movement_position_proposals"] = movement_count
    count["external_rallies"] = len(alignment)
    count["external_alignment_proposals"] = sum(x["source_first_hit_frame"] is not None for x in alignment)
    count["anchor_matched_rallies"] = sum(x["status"] == "anchor_match" for x in reviews.values())
    count["partial_rallies"] = sum(x["status"] == "partial" for x in reviews.values())
    count["rejected_rallies"] = sum(x["status"] == "rejected" for x in reviews.values())
    count["external_stroke_proposals"] = len(strokes)
    count["anchor_matched_external_strokes"] = sum(x["rally_anchor_review_status"] == "anchor_match" for x in strokes)
    count["direct_review_contact_intervals"] = len(contact)
    count["direct_review_rally"] = 1
    count["direct_review_pose_frames"] = 1
    count["direct_review_racket_frames"] = 1
    dump(out / "coverage.json", dict(count))
    dump(
        out / "dataset-manifest.json",
        {
            "schema_version": "1.0",
            "source_sha256": manifest["source_sha256"],
            "source_bytes": manifest["source_bytes"],
            "native_resolution": [1920, 1080],
            "fps": [30, 1],
            "frame_count": n,
            "source_clock": manifest["source_time_base"],
            "review_status": "pilot: source-bound single review and external human reference, not dual-adjudicated full-match gold",  # noqa: E501
            "production_pipeline_used": False,
            "coverage": "coverage.json",
            "source_frame_manifest": "../dataset/manifest.json",
            "proposal_pose_manifest": "../pose/manifest.json",
            "direct_gold_eligibility": "only reviewed observations; second independent reviewer needed for final gold",
            "source_frame_index_convention": "zero-based display order; exact source_pts authoritative",
            "reference_license": "see ../reference/shuttleset/provenance.json",
            "prohibitions": [
                "no pretending absent/unobservable are negative labels",
                "no physical shuttle speed from single uncalibrated view",
                "no emotion inference",
                "no reuse of tuned Test1 as an independent held-out match",
            ],
        },
    )
    print(json.dumps(dict(count), indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    run(p.parse_args().root)
