"""Align external human stroke labels to the edited source without reusing a vision pipeline.

Only player positions (not predicted shot classes) are used for alignment. The
output is an alignment *proposal*. Human labels retain external provenance,
and contact/pixel coordinates are not automatically promoted to gold.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

DURATION_TOLERANCE = 4  # candidate offsets within this many frames are one peak
# From the source-visible court corners versus ShuttleSet's published 720p corners.
# No image-to-court projection is used to fit the rally timestamps.
SCALE = 1.5
SHOT_TRANSLATION = {
    "放小球": "net_shot",
    "擋小球": "return_net",
    "殺球": "smash",
    "點扣": "wrist_smash",
    "挑球": "lob",
    "防守回挑": "defensive_return_lob",
    "長球": "clear",
    "平球": "drive",
    "小平球": "driven_flight",
    "後場抽平球": "back_court_drive",
    "切球": "drop",
    "過渡切球": "passive_drop",
    "過度切球": "passive_drop",
    "推球": "push",
    "撲球": "rush",
    "防守回抽": "defensive_return_drive",
    "勾球": "cross_court_net_shot",
    "發短球": "short_service",
    "發長球": "long_service",
}


def read_rallies(reference):
    rallies = []
    for game in [1, 2]:
        groups = defaultdict(list)
        with (reference / f"set{game}.csv").open() as stream:
            for line, row in enumerate(csv.DictReader(stream), 2):
                row["reference_line"] = line
                groups[int(row["rally"])].append(row)
        previous_score = (0, 0)
        for number, rows in sorted(groups.items()):
            hits = [r for r in rows if r["frame_num"] and r["player"] in ("A", "B")]
            if not hits:
                continue
            start = int(float(hits[0]["frame_num"]))
            # Keep malformed source rows in a separate rejection ledger rather
            # than repairing their timestamps by inference.
            good = []
            rejected = []
            preceding = -1
            for hit in hits:
                frame = int(float(hit["frame_num"]))
                if frame <= preceding:
                    rejected.append({"reason": "duplicate_or_nonmonotone_external_timestamp", "original": hit})
                else:
                    good.append(hit)
                    preceding = frame
            hits = good
            end = int(float(hits[-1]["frame_num"]))
            rel = []
            targets = []
            for hit in hits:
                try:
                    player = [float(hit[f"player_location_{a}"]) * SCALE for a in ("x", "y")]
                    opponent = [float(hit[f"opponent_location_{a}"]) * SCALE for a in ("x", "y")]
                except ValueError:
                    continue
                points = sorted([player, opponent], key=lambda p: p[1])
                rel.append(int(float(hit["frame_num"])) - start)
                targets.append(points)
            post_score = (int(rows[0]["roundscore_A"]), int(rows[0]["roundscore_B"]))
            rallies.append(
                {
                    "pre_score": previous_score,
                    "post_score": post_score,
                    "game": game,
                    "rally": number,
                    "reference_start": start,
                    "reference_end": end,
                    "hits": hits,
                    "relative": np.array(rel, dtype=int),
                    "targets": np.array(targets, dtype=np.float32),
                    "rejected": rejected,
                }
            )
            previous_score = post_score
    return rallies


def load_candidates(paths, n):
    # Keep all plausible player components. Each external pair must be matched
    # injectively; two labels cannot both match one foreground component.
    candidates = np.full((n, 12, 2), np.nan, dtype=np.float32)
    observed = np.zeros(n, dtype=bool)
    for path in paths:
        with path.open() as f:
            for line in f:
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue  # in-flight pilot only
                idx = r["frame_index"]
                if idx >= n:
                    continue
                observed[idx] = True
                for i, p in enumerate(r["person_candidates"][:12]):
                    candidates[idx, i] = p["foot_xy"]
    return candidates, observed


def local_cost(candidates, observed, rally):
    n = len(candidates)
    duration = rally["reference_end"] - rally["reference_start"]
    count = n - duration
    if count <= 0 or len(rally["relative"]) == 0:
        return np.full(max(0, count), np.inf)
    # Euclidean distance, clipped to prevent one fragmented silhouette
    # dominating. Explicit penalties for missing evidence.
    cost = np.zeros(count, dtype=np.float32)
    support = np.zeros(count, dtype=np.int16)
    for offset, targets in zip(rally["relative"], rally["targets"], strict=False):
        pts = candidates[offset : offset + count]
        d = np.linalg.norm(pts[:, None, :, :] - targets[None, :, None, :], axis=3)
        d = np.where(np.isfinite(d), d, 250)
        idx = np.argmin(d, axis=2)
        a = d[:, 0, :].copy()
        b = d[:, 1, :].copy()
        a1 = a.min(axis=1)
        b1 = b.min(axis=1)
        same = idx[:, 0] == idx[:, 1]
        a[np.arange(count), idx[:, 0]] = 250
        b[np.arange(count), idx[:, 1]] = 250
        pair = np.where(same, np.minimum(a.min(axis=1) + b1, a1 + b.min(axis=1)), a1 + b1) / 2
        pair = np.minimum(pair, 180)
        available = observed[offset : offset + count]
        support += available
        cost += np.where(available, pair, 180)
    cost /= len(rally["relative"])
    cost[support != len(rally["relative"])] = np.inf
    return cost


def choose_sequence(costs, rallies, n, skip_penalty=115):
    """Shortest path over chronological, nonoverlapping intervals.
    Each reference rally can remain unmapped, with a documented fixed cost.
    No source frame may be used by two rallies. There is no forced bijection.
    """
    # dp[j] = best score after consuming j reference rallies, indexed by first
    # unused source frame. Initialize at any source start for free.
    prev = np.zeros(n + 1, dtype=np.float64)
    back = []
    for c, rally in zip(costs, rallies, strict=False):
        duration = rally["reference_end"] - rally["reference_start"] + 1
        # Free edited footage between rally intervals; prefix minima with
        # provenance of the actual predecessor index.
        prefix = np.minimum.accumulate(prev)
        # latest prefix minimizer for stable deterministic tie handling
        idx = np.maximum.accumulate(np.where(prev == prefix, np.arange(n + 1), 0))
        curr = prev + skip_penalty
        parent = np.arange(n + 1, dtype=np.int32)
        use = np.zeros(n + 1, dtype=bool)
        if len(c):
            ends = np.arange(duration, duration + len(c))
            candidate = prefix[: len(c)] + c
            better = candidate < curr[ends]
            curr[ends[better]] = candidate[better]
            parent[ends[better]] = idx[: len(c)][better]
            use[ends[better]] = True
        back.append((parent, use, duration))
        prev = curr
    end = int(np.argmin(prev))
    selected = []
    for parent, use, duration in reversed(back):
        selected.append(end - duration if use[end] else None)
        end = int(parent[end])
    return selected[::-1]


def score_constraint(cost, rally, scores):
    # The human external dataset has post-rally score. The displayed score
    # during active play should normally match the preceding score. Do not
    # use an invisible scoreboard as a negative; do reject a contrary
    # visible stable score or a wrong game. End-of-rally overlays may lag.
    n = len(cost)
    expected = np.array([rally["game"], *rally["pre_score"]])
    after = np.array([rally["game"], *rally["post_score"]])
    known = np.zeros(n, int)
    compatible = np.zeros(n, int)
    pre = np.zeros(n, int)
    for rel in rally["relative"]:
        r = scores[rel : rel + n]
        k = r[:, 0] >= 1
        same = np.all(r == expected, axis=1)
        post = np.all(r == after, axis=1)
        known += k
        compatible += same | post
        pre += same
    # Reject known inconsistent context; permit when board is absent.
    result = cost.copy()
    result[(known - compatible) > max(0, int(len(rally["relative"]) * 0.15))] = np.inf
    # A pre-score match is stronger than a post-score-only match.
    result += np.where(known > 0, np.where(pre > 0, 0, 35), 18)
    return result, pre, known


def run(dataset, reference, output, partial=False, score_path=None):
    manifest_path = dataset / "manifest.json"
    if not partial and not manifest_path.exists():
        raise ValueError("Require a completed extraction")
    n = json.loads(manifest_path.read_text())["decoded_frame_count"] if manifest_path.exists() else 17268
    proposals = dataset / "proposals.jsonl"
    paths = [proposals] if proposals.exists() else sorted((dataset / "chunks").glob("*/proposals.jsonl"))
    candidates, observed = load_candidates(paths, n)
    rallies = read_rallies(reference)
    costs = [local_cost(candidates, observed, r) for r in rallies]
    score_info = None
    if score_path:
        scores = np.full((n, 3), -1, dtype=int)
        with score_path.open() as f:
            for row in csv.DictReader(f):
                if row["game"]:
                    scores[int(row["source_frame_index"])] = [
                        int(row[k]) for k in ("game", "an_score", "intanon_score")
                    ]
        score_info = [score_constraint(c, r, scores) for c, r in zip(costs, rallies, strict=False)]
        selected = choose_sequence([a[0] for a in score_info], rallies, n, skip_penalty=92)
    else:
        selected = choose_sequence(costs, rallies, n)
    output.mkdir(parents=True, exist_ok=False)
    result = []
    (output / "external-rejections.json").write_text(
        json.dumps(
            [{"game": r["game"], "rally": r["rally"], **x} for r in rallies for x in r["rejected"]],
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    with (output / "strokes-external-alignment-proposals.jsonl").open("w") as shots:
        for i, (r, s, c) in enumerate(zip(rallies, selected, costs, strict=False)):
            duration = r["reference_end"] - r["reference_start"]
            entry = {
                "game": r["game"],
                "reference_rally": r["rally"],
                "reference_start": r["reference_start"],
                "reference_end": r["reference_end"],
                "external_strokes": len(r["hits"]),
                "source_first_hit_frame": s,
                "source_last_hit_frame": None if s is None else s + duration,
                "verification_status": "alignment_proposal" if s is not None else "unmapped",
                "mean_clipped_foot_error_px": None if s is None else float(c[s]),
                "supported_external_strokes": len(r["relative"]),
                "source_order_constraint": "non_overlapping_monotonic",
                "external_pre_score": r["pre_score"],
                "external_post_score": r["post_score"],
            }
            if s is not None:
                ranked = score_info[i][0] if score_info else c
                if score_info:
                    entry["score_pre_matching_hit_frames"] = int(score_info[i][1][s])
                    entry["score_visible_hit_frames"] = int(score_info[i][2][s])
                    entry["score_constrained_cost"] = float(ranked[s])
                matches = np.argsort(ranked)
                alt = next(
                    (int(k) for k in matches if abs(int(k) - s) > DURATION_TOLERANCE and np.isfinite(ranked[k])), None
                )
                entry["alternative_start_frame"] = alt
                entry["alternative_cost_px"] = None if alt is None else float(c[alt])
                entry["alternative_minus_selected_px"] = None if alt is None else float(ranked[alt] - ranked[s])
                for hit in r["hits"]:
                    frame = s + int(float(hit["frame_num"])) - r["reference_start"]
                    shot = {
                        "source_frame_index": frame,
                        "source_seconds": frame / 30,
                        "game": r["game"],
                        "reference_rally": r["rally"],
                        "stroke_number": int(float(hit["ball_round"])),
                        "hitter_external_id": hit["player"],
                        "hitter_external_name": {"A": "An Se Young", "B": "Ratchanok Intanon"}[hit["player"]],
                        "shot_type": SHOT_TRANSLATION.get(hit["type"]),
                        "shot_type_raw": hit["type"],
                        "status": "external_human_label_aligned_proposal",
                        "external_source_table": f"set{r['game']}.csv",
                        "reference_line": hit["reference_line"],
                        "external_original_frame": int(float(hit["frame_num"])),
                        "alignment_mean_error_px": float(c[s]),
                        "external_fields": hit,
                        "contact_visibility": "not_reviewed",
                        "contact_exact_frame_verified": False,
                    }
                    shots.write(json.dumps(shot, ensure_ascii=False) + "\n")
            result.append(entry)
    (output / "rally-alignment.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        f"{observed.sum()}/{n} visual frames; {sum(x is not None for x in selected)}/{len(rallies)} aligned proposals"
    )
    for r in result:
        print(
            r["game"],
            r["reference_rally"],
            r["source_first_hit_frame"],
            r["source_last_hit_frame"],
            r["mean_clipped_foot_error_px"],
            r.get("alternative_minus_selected_px"),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("reference", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--partial", action="store_true")
    p.add_argument("--score-observations", type=Path)
    a = p.parse_args()
    run(a.dataset, a.reference, a.output, a.partial, a.score_observations)
