"""Join every archived production packet to its source frame and reviewed scope.

This is an output-level audit. The strict semantic replay provides separate
candidate decision evidence. Unknown labels, missing evidence, and actual
false positives are deliberately different fields.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np
from compare_production import csvrows, digest, lines, load, verify_freeze

from bai_engine.schema.events import Event, current_view
from evaluation.tools.render_pipeline_diagnostic import packet_frames


def audit(run: Path, reference: Path, output: Path):
    verify_freeze(run, reference)
    receipt = load(run / "inference.json")
    media, source_sha = receipt["media"], receipt["source_sha256"]
    n = media["n_frames"]
    if (
        receipt["status"] != "analysed"
        or receipt["analysed_frames"] != n
        or receipt["frontier_frame"] != n - 1
        or receipt["annotation_input"]
        or digest(Path(receipt["source"])) != source_sha
        or digest(run / "runtime/media" / source_sha / "proxy.mp4") != receipt["proxy_sha256"]
    ):
        raise ValueError("completed isolated source and proxy required")
    src = lines(reference / "dataset/frames.jsonl")
    manifest = load(reference / "dataset/manifest.json")
    if len(src) != n or manifest["source_sha256"] != source_sha:
        raise ValueError("source frame catalogue differs")
    matrix = load(run / "final-evaluation/matrix.json")
    direct = matrix["direct_reviewed_contact_and_shots"]
    matched = {p["prediction"]["frame_idx"]: p["reference"]["shot_number"] for p in direct["all_live"]["3"]["matches"]}
    refs = direct["reference_rows"]
    matched_shots = set(matched.values())
    rally = matrix["reviewed_rally"]["reference_interval"]
    rows = [Event.model_validate(x) for x in lines(run / "events-all.jsonl")]
    live = current_view(rows)
    by_frame = defaultdict(list)
    for e in rows:
        if e.type in {"contact", "stroke", "rally_start", "rally_end", "point", "broadcast_score"}:
            by_frame[e.frame_start].append(
                {
                    "type": e.type,
                    "status": e.status.value,
                    "end": e.frame_end,
                    "id": e.event_id,
                    "supersedes": e.supersedes,
                    "physical": e.payload.get("physical_event_status"),
                    "family": e.payload.get("family"),
                }
            )
    live_contacts = {e.frame_start: e for e in live if e.type == "contact"}
    scores = {int(x["source_frame_index"]): x for x in csvrows(reference / "scoreboard/source-score-observations.csv")}
    shuttle_review = {int(x["frame_index"]): x for x in csvrows(reference / "verified/shuttle-review.csv")}
    output.mkdir(parents=True, exist_ok=False)
    packet_root = run / "runtime/sessions/Test1IndependentComparison/perception"
    paths = sorted(packet_root.glob("*.msgpack"))
    packet_hashes = {p.name: digest(p) for p in paths}
    scale = np.array([manifest["width"] / media["width"], manifest["height"] / media["height"]])
    focus = sorted(
        {frame for frame in live_contacts if rally[0] <= frame <= rally[1] and frame not in matched}
        | {int((x["interval"][0] + x["interval"][1]) // 2) for x in refs if x["shot_number"] not in matched_shots}
        | {1203}
    )
    visuals = {}
    with (
        (output / "frame-audit.jsonl").open("x") as jsonl,
        (output / "frame-audit.csv").open("x", newline="") as csvfile,
    ):
        writer = None
        for frame, _ref, ocr in packet_frames(
            paths,
            n,
            media["width"],
            media["height"],
            Fraction(media["fps_num"], media["fps_den"]),
            expected_profile=receipt["effective_profile"],
        ):
            f = frame["f"]
            original = src[f]
            if original["frame_index"] != f:
                raise ValueError("source frame order differs")
            clock = Fraction(*original["source_time_base"])
            time_s = original["source_pts"] * clock
            reviewed = next((r for r in refs if r["interval"][0] <= f <= r["interval"][1]), None)
            evaluated = (
                "matched"
                if f in matched
                else "false_positive"
                if f in live_contacts and rally[0] <= f <= rally[1]
                else "unreviewed_prediction"
                if f in live_contacts
                else "no_live_candidate"
            )
            association = frame.get("sa") or {}
            raw = [float(value) for value in np.asarray(frame["s"]) * scale] if frame.get("s") else None
            in_rally = rally[0] <= f <= rally[1]
            evidence = {
                "frame": f,
                "source_pts": original["source_pts"],
                "source_time_base": original["source_time_base"],
                "source_seconds": float(time_s),
                "scene": frame["v"],
                "shot_id": frame["sh"],
                "content_epoch": frame["ce"],
                "court_state": frame["cs"],
                "raw_shuttle_native_xy": raw,
                "raw_shuttle_support": frame["c"],
                "association_status": association.get("association_status"),
                "detector_current": bool(frame.get("do")),
                "player_observations": len(frame["p"]),
                "player_detector_matched": sum(p.get("dm") is True for p in frame["p"]),
                "pose_current": sum(p.get("pf") == f and p.get("k") is not None for p in frame["p"]),
                "racket_current": sum(p.get("rf") == f and p.get("rk") is not None for p in frame["p"]),
                "contact_reference_status": (
                    "reviewed_interval"
                    if reviewed
                    else "reviewed_rally_outside_intervals"
                    if in_rally
                    else "unreviewed"
                ),
                "reference_shot": reviewed["shot_number"] if reviewed else None,
                "reference_interval": reviewed["interval"] if reviewed else None,
                "reference_family": reviewed["family"] if reviewed else None,
                "reference_shot_matched_within_3f": reviewed["shot_number"] in matched_shots if reviewed else None,
                "candidate_evaluation": evaluated,
                "matched_reference_shot": matched.get(f),
                "shuttle_review_status": shuttle_review.get(f, {}).get("status"),
                "score_review_status": scores[f]["status"],
                "ocr_readings": ocr,
                "event_history_at_frame": by_frame[f],
            }
            jsonl.write(json.dumps(evidence, allow_nan=False) + "\n")
            flat = {k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in evidence.items()}
            if writer is None:
                writer = csv.DictWriter(csvfile, fieldnames=list(flat))
                writer.writeheader()
            writer.writerow(flat)
            if f in focus:
                image_path = reference / "dataset" / original["frame_path"]
                if digest(image_path) != original["review_jpeg_sha256"]:
                    raise ValueError("source review image changed")
                img = cv2.imread(str(image_path))
                if raw is not None:
                    xy = tuple(round(x) for x in raw)
                    cv2.circle(img, xy, 15, (0, 165, 255), 3)
                    cv2.drawMarker(img, xy, (0, 165, 255), cv2.MARKER_CROSS, 40, 3)
                for p in frame["p"]:
                    x0, y0, x1, y1 = np.rint(np.array(p["b"]) * np.tile(scale, 2)).astype(int)
                    cv2.rectangle(img, (x0, y0), (x1, y1), (255, 220, 0) if p.get("dm") else (110, 110, 110), 3)
                label = f"f{f} {float(time_s):.3f}s | {evaluated}"
                if reviewed and reviewed["shot_number"] not in matched_shots:
                    label += f" | missed reviewed hit {reviewed['shot_number']}"
                cv2.rectangle(img, (0, 0), (1920, 64), (0, 0, 0), -1)
                cv2.putText(img, label, (20, 44), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 2, cv2.LINE_AA)
                filename = f"frame-{f:06d}.jpg"
                cv2.imwrite(str(output / filename), img)
                visuals[f] = filename
    if any(digest(p) != packet_hashes[p.name] for p in paths):
        raise ValueError("source packet changed while auditing")
    verify_freeze(run, reference)
    (output / "receipt.json").write_text(
        json.dumps(
            {
                "scope": "archived production output-level audit, not independent gold",
                "frames": n,
                "source_sha256": source_sha,
                "proxy_sha256": receipt["proxy_sha256"],
                "tested_production_sha": receipt["sha"],
                "matched_frames": matched,
                "reviewed_rally": rally,
                "packet_hashes": packet_hashes,
                "visual_evidence": visuals,
                "unreviewed_frames_not_scored_as_negatives": True,
            },
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "reference", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    audit(args.run, args.reference, args.output)
