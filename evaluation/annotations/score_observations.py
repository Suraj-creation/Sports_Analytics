"""Apply reviewed score readings to appearance matches without inventing values."""

import argparse
import csv
import json
from pathlib import Path


def run(scoreboard, readings, output):
    clusters = {int(x["cluster_id"]): x for x in json.loads((scoreboard / "clusters.json").read_text())}
    with readings.open() as f:
        labels = {}
        for x in csv.DictReader(f):
            key = int(x["cluster_id"])
            assert key in clusters and key not in labels
            assert int(x["source_frame_index"]) == clusters[key]["representative_frame"]
            assert x["status"] == "single_visual_review"
            labels[key] = x
    with (scoreboard / "assignments.csv").open() as f, output.open("x", newline="") as g:
        w = csv.writer(g)
        w.writerow(
            [
                "source_frame_index",
                "game",
                "an_score",
                "intanon_score",
                "prior_game_an",
                "prior_game_intanon",
                "status",
                "cluster_id",
                "max_cell_mae",
            ]
        )
        for row in csv.DictReader(f):
            k = int(row["cluster_id"])
            x = labels.get(k)
            if not x:
                status = "unreviewed_score_cluster" if k >= 0 else row["status"]
                w.writerow([row["source_frame_index"], "", "", "", "", "", status, k, ""])
                continue
            status = (
                "single_visual_review"
                if row["source_frame_index"] == x["source_frame_index"]
                else "appearance_propagated_reviewed_rep"
            )
            w.writerow(
                [
                    row["source_frame_index"],
                    x["game"],
                    x["an_score"],
                    x["intanon_score"],
                    x["prior_game_an"],
                    x["prior_game_intanon"],
                    status,
                    k,
                    row["max_cell_mae"],
                ]
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scoreboard", type=Path)
    p.add_argument("readings", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    run(a.scoreboard, a.readings, a.output)
