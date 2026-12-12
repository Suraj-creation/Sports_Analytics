"""Compare fresh source-bound development prefixes without modifying the frozen pilot.

The original annotation freeze and scorer remain authoritative. This is a
paired diagnostic, not full-match or held-out accuracy. No inference is run.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

import numpy as np
from compare_production import (
    compare_person,
    contact_evidence_details,
    csvrows,
    current_xy,
    decode_ocr,
    digest,
    lines,
    load,
    matching,
    score_events,
    verify_freeze,
)

from bai_engine.schema.events import Event, current_view
from evaluation.tools.production_external_reference_report import _root_event_id, extract_predictions
from evaluation.tools.render_pipeline_diagnostic import packet_frames
from evaluation.tools.shuttleset_reference import _SHOT_TYPES


def reviewed_contacts(reference: Path):
    raw = csvrows(reference / "deliverable/strokes.csv")
    by_shot = {(int(x["game"]), int(x["reference_rally"]), int(x["stroke_number"])): x for x in raw}
    reviews = []
    for x in csvrows(reference / "verified/rally-1-2-contacts.csv"):
        source = by_shot[(int(x["game"]), int(x["reference_rally"]), int(x["shot_number"]))]
        reviews.append(
            {
                "interval": [int(x["first_frame"]), int(x["last_frame"])],
                "shot_number": int(x["shot_number"]),
                "family": _SHOT_TYPES.get(source["shot_type_raw"]),
                "hitter": x["hitter_name"],
            }
        )
    return reviews, raw


def load_arm(run: Path, frozen: dict):
    root = run / "results/Test1IndependentComparison"
    manifest, report = load(run / "run.json"), load(root / "report.json")
    media = report["media"]
    if (
        report["status"] != "partial"
        or not report["prefix_truncated"]
        or report["cached_perception_used"]
        or report["score_or_identity_reviews_seeded"]
        or report["chosen_calibration_event_id"] is not None
        or report["frames_processed"] != report["inference_window_frames"][1]
        or report["inference_window_frames"][0] != 0
        or media["canonical"] != frozen["media"]
        or media["source_sha256"] != frozen["source_sha256"]
        or media["proxy_sha256"] != frozen["proxy_sha256"]
        or report["score_consistency"]["issues"]
    ):
        raise ValueError("requires completed fresh, uninterrupted source-bound prefix without imported labels")
    if digest(Path(media["source_path"])) != media["source_sha256"]:
        raise ValueError("source video differs")
    if digest(Path(media["proxy_path"])) != media["proxy_sha256"]:
        raise ValueError("proxy video differs")
    for name, expected in report["artifact_hashes"].items():
        if digest(root / name) != expected:
            raise ValueError(f"completed artifact changed: {name}")
    retention = report["perception_retention"]
    if digest(root / retention["manifest"]) != retention["manifest_sha256"]:
        raise ValueError("retained perception catalogue changed")
    paths = []
    for record in retention["chunks"]:
        path = root / record["path"]
        if not path.resolve().is_relative_to(root.resolve()) or digest(path) != record["sha256"]:
            raise ValueError("retained packet changed or escaped its run")
        paths.append(path)
    if set(paths) != set((root / "perception").glob("*.msgpack")):
        raise ValueError("packet population differs from retained catalogue")
    return root, manifest, report, paths


def score_arm(run: Path, frozen: dict, reference: Path, output: Path):
    root, manifest, report, paths = load_arm(run, frozen)
    n = report["frames_processed"]
    m = report["media"]["canonical"]
    rows = [Event.model_validate(x) for x in lines(root / "events.jsonl")]
    live = current_view(rows)
    if {e.event_id for e in live} != {x["event_id"] for x in lines(root / "current-events.jsonl")}:
        raise ValueError("event ledger current view differs")
    by_id = {e.event_id: e for e in rows}
    pred = extract_predictions(
        live,
        by_id,
        {
            "media_n_frames": n,
            "fps_num": m["fps_num"],
            "fps_den": m["fps_den"],
            "session_id": "Test1IndependentComparison",
            "media_sha256": frozen["source_sha256"],
            "window_s": [0, n * m["fps_den"] / m["fps_num"]],
        },
        _root_event_id,
    )["shots"]
    for x in pred:
        x.update(contact_evidence_details(by_id[x["event_id"]]))
    refs, raw = reviewed_contacts(reference)
    rally = load(reference / "verified/rally-1-2.json")
    lo, hi = rally["serve_contact_interval_frames"][0], rally["terminal_floor_contact_interval_frames"][1]
    if not hi + 30 < n:
        raise ValueError("reviewed rally needs full terminal context, not prefix-edge scoring")
    local = [p for p in pred if lo <= p["frame_idx"] <= hi]
    pairs = matching(local, refs, 3)
    external = [
        {
            "interval": [int(x["source_frame_index"])] * 2,
            "family": _SHOT_TYPES.get(x["shot_type_raw"]),
        }
        for x in raw
        if x["rally_anchor_review_status"] == "anchor_match" and int(x["source_frame_index"]) < n - 30
    ]
    external.sort(key=lambda x: x["interval"])
    scale = np.array([1920 / m["width"], 1080 / m["height"]])
    shuttle = {int(x["frame_index"]): x for x in csvrows(reference / "verified/shuttle-review.csv")}
    person = load(reference / "verified/player-pose-racket-1200.json")
    scores = {int(x["source_frame_index"]): x for x in csvrows(reference / "scoreboard/source-score-observations.csv")}
    coverage = Counter()
    observed = []
    selected = []
    person_metrics = None
    board = []
    frame_rows = []
    packet_args = (paths, n, m["width"], m["height"], Fraction(m["fps_num"], m["fps_den"]))
    for frame, _ref, ocr in packet_frames(*packet_args, expected_profile=report["profile"]):
        f = frame["f"]
        association = frame.get("sa") or {}
        raw_xy = current_xy(frame.get("s"))
        selected_xy = (
            current_xy(association.get("selected_xy"))
            if association.get("status") == "observed"
            and association.get("association_status") in ("tracked", "reacquisition")
            else None
        )
        valid_court = frame["cs"] == "VALID" and not frame["r"] and not frame["l"]
        coverage["valid_court"] += bool(valid_court)
        coverage["raw_shuttle"] += raw_xy is not None
        coverage["selected_shuttle"] += selected_xy is not None
        coverage["association_rows"] += bool(association)
        coverage["detector_frames"] += bool(frame.get("do"))
        coverage["current_pose_frames"] += any(p.get("pf") == f and p.get("k") is not None for p in frame["p"])
        coverage["current_racket_frames"] += any(p.get("rf") == f and p.get("rk") is not None for p in frame["p"])
        if association:
            coverage[f"association:{association['association_status']}"] += 1
        if f in shuttle and shuttle[f]["x_px"]:
            goal = np.array([float(shuttle[f]["x_px"]), float(shuttle[f]["y_px"])])
            observed.append(float(np.linalg.norm(raw_xy * scale - goal)) if raw_xy is not None else None)
            selected.append(float(np.linalg.norm(selected_xy * scale - goal)) if selected_xy is not None else None)
        if f == person["frame_index"]:
            person_metrics = compare_person(frame, person["players"], scale)
        for reading in ocr:
            row = scores[f]
            expected = (
                [int(row["an_score"]), int(row["intanon_score"])] if row["an_score"] and row["intanon_score"] else None
            )
            board.append({"frame": f, "predicted": decode_ocr(reading["r"]), "reference": expected})
        frame_rows.append(
            {
                "frame": f,
                "seconds": f * m["fps_den"] / m["fps_num"],
                "court_valid": valid_court,
                "raw_shuttle_xy": raw_xy.tolist() if raw_xy is not None else None,
                "selected_shuttle_xy": selected_xy.tolist() if selected_xy is not None else None,
                "association_status": association.get("association_status"),
                "association_reason": association.get("reasons"),
                "fresh_detector": bool(frame.get("do")),
                "fresh_players": sum(p.get("dm") is True for p in frame["p"]),
                "fresh_pose": sum(p.get("pf") == f and p.get("k") is not None for p in frame["p"]),
                "fresh_racket": sum(p.get("rf") == f and p.get("rk") is not None for p in frame["p"]),
            }
        )
    with (output / "frames.jsonl").open("x") as stream:
        for row in frame_rows:
            stream.write(json.dumps(row, allow_nan=False) + "\n")
    with (output / "frame-coverage.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(frame_rows[0].keys()))
        writer.writeheader()
        writer.writerows(frame_rows)

    def localization(errors):
        return {
            "visible_reference_frames": len(errors),
            "observed_frames": sum(e is not None for e in errors),
            "within_native_px": {str(t): sum(e is not None and e <= t for e in errors) for t in (5, 10, 20)},
        }

    rallies = []
    for e in live:
        if e.type != "rally_end":
            continue
        a, b = e.frame_start, e.frame_end
        intersection = max(0, min(b, hi) - max(a, lo) + 1)
        if intersection:
            rallies.append(
                {
                    "start": a,
                    "end": b,
                    "iou": intersection / (max(b, hi) - min(a, lo) + 1),
                    "winner": e.payload.get("winner"),
                }
            )
    return {
        "scope": "fresh CPU development prefix; single-review samples, no held-out claim",
        "report_sha256": digest(root / "report.json"),
        "source_commit": manifest["code"]["git_commit"],
        "source_code_tree_sha256": manifest["code"]["tree_sha256"],
        "frames": n,
        "seed_hashes": report["seed_images_sha256"],
        "profile": report["profile"],
        "model_hashes": {name: record.get("sha256") for name, record in manifest["models"]["artifacts"].items()},
        "events": dict(Counter(e.type for e in live)),
        "coverage": dict(coverage),
        "shuttle_raw": localization(observed),
        "shuttle_selected": localization(selected) if coverage["association_rows"] else None,
        "player_pose_racket_1200": person_metrics,
        "direct_review": score_events(local, refs, [0, 1, 3, 6, 10], True),
        "physical_support": score_events(
            [p for p in local if p["physical_event_status"] in ("probable", "confirmed")], refs, [3], True
        ),
        "trajectory_support": score_events(
            [
                p
                for p in local
                if ((by_id[p["event_id"]].payload.get("physical_evidence") or {}).get("trajectory") or {}).get(
                    "reliability"
                )
                in ("probable", "confirmed")
            ],
            refs,
            [3],
            True,
        ),
        "contact_false_positives": [p for i, p in enumerate(local) if i not in {pair[0] for pair in pairs}],
        "contact_false_negatives": [q for i, q in enumerate(refs) if i not in {pair[1] for pair in pairs}],
        "external_anchor_diagnostic": score_events(pred, external, [10], False),
        "reviewed_rally": rallies,
        "ocr_reads": board,
        "accepted_score_state": report["score_consistency"]["public_view_state"],
        "required_unavailable": report["required_unavailable"],
    }


def run_pair(
    incumbent: Path, candidate: Path, frozen_run: Path, reference: Path, output: Path, *, intervention="association"
):
    verify_freeze(frozen_run, reference)
    frozen = load(frozen_run / "inference.json")
    output.mkdir(parents=True, exist_ok=False)
    results = {}
    for name, directory in (("incumbent", incumbent), ("candidate", candidate)):
        arm_out = output / name
        arm_out.mkdir()
        results[name] = score_arm(directory, frozen, reference, arm_out)
    a, b = results.values()
    if a["frames"] != b["frames"] or a["seed_hashes"] != b["seed_hashes"] or a["model_hashes"] != b["model_hashes"]:
        raise ValueError("paired workload or implementation differs")
    # Only the one declared component may differ. For a code intervention,
    # compare exact per-file receipts, not just a shared Git HEAD.
    base_sources = load(incumbent / "run.json")["code"]["files"]
    candidate_sources = load(candidate / "run.json")["code"]["files"]
    changes = {
        name
        for name in base_sources.keys() | candidate_sources.keys()
        if base_sources.get(name) != candidate_sources.get(name)
    }
    if intervention == "association":
        component, implementation, params = "shuttle_association", "coobserved-static-hypotheses-v1", {}
        allowed_changes = set()
    elif intervention == "resolved-motion":
        component, implementation, params = "contact", "contact-resolved-motion-v1", {"observation_cell_px": 2.5}
        allowed_changes = {
            "sports/badminton/src/bai_badminton/events/contact.py",
            "sports/badminton/src/bai_badminton/components.py",
        }
    elif intervention == "detector-cadence":
        allowed_changes = set()
    else:
        raise ValueError("unsupported intervention")
    if changes != allowed_changes:
        raise ValueError(f"unexpected source delta: {sorted(changes)}")
    baseline_profile = json.loads(json.dumps(a["profile"]))
    challenger_profile = json.loads(json.dumps(b["profile"]))
    if intervention == "detector-cadence":
        before = baseline_profile["detector_rates"]["in_play"]
        after = challenger_profile["detector_rates"]["in_play"]
        challenger_profile["detector_rates"]["in_play"] = before
        if (before, after) != (3, 1) or baseline_profile != challenger_profile:
            raise ValueError("expected only the declared in-play detector cadence 3→1 change")
    else:
        choice = challenger_profile["components"].pop(component, None)
        if (
            baseline_profile != challenger_profile
            or choice is None
            or choice.get("implementation") != implementation
            or choice.get("params") != params
            or component in baseline_profile["components"]
        ):
            raise ValueError("expected a single declared component intervention")
    rows = (lines(output / name / "frames.jsonl") for name in ("incumbent", "candidate"))
    keys = ["court_valid", "raw_shuttle_xy", "fresh_detector", "fresh_players", "fresh_pose", "fresh_racket"]
    changed_counts = Counter({key: 0 for key in keys})
    for left, right in zip(*rows, strict=True):
        if left["frame"] != right["frame"]:
            raise ValueError("frame comparison is not source aligned")
        changed_counts.update(key for key in keys if left[key] != right[key])
    (output / "pair-receipt.json").write_text(
        json.dumps(
            {
                "intervention": intervention,
                "source_changes": sorted(changes),
                "changed_frame_counts": dict(changed_counts),
            },
            indent=2,
        )
        + "\n"
    )
    verify_freeze(frozen_run, reference)
    (output / "comparison.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
    for name, result in results.items():
        print(name, result["direct_review"]["3"]["detection"], result["shuttle_raw"], result["shuttle_selected"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("incumbent", "candidate", "frozen-run", "reference", "output"):
        parser.add_argument(f"--{arg}", type=Path, required=True)
    parser.add_argument(
        "--intervention", choices=("association", "resolved-motion", "detector-cadence"), default="association"
    )
    args = parser.parse_args()
    run_pair(
        args.incumbent, args.candidate, args.frozen_run, args.reference, args.output, intervention=args.intervention
    )
