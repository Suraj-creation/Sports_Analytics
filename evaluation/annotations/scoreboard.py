"""Cluster source scoreboard pixels and export representative frames for reading.

No score prediction from rally labels. Cluster IDs are not numeric scores; only
a separately recorded image reading can attach displayed values.
"""

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np


def frame_path(dataset, index):
    return dataset / "frames" / f"{index // 1000:03d}" / f"frame-{index:06d}.jpg"


def run(dataset, out):
    out.mkdir(parents=True, exist_ok=False)
    features = np.load(dataset / "scoreboard-features.npy")
    # Board identity independently visible in frame 1000. Name/flag region
    # remains fixed in both games. Exclude numeric scores from this check.
    name = features[1000, 3:18, 20:80].astype(np.int16)
    board_delta = np.abs(features[:, 3:18, 20:80].astype(np.int16) - name).mean(axis=(1, 2, 3))
    score = features[:, 3:18, 82:104].astype(np.int16)
    assignment = np.full(len(features), -1)
    distance = np.full(len(features), np.nan)
    # Anchor only a sustained appearance (five frames). We deliberately
    # leave animated or transient scoreboard transitions unclassified.
    stable = np.full(len(features), False)
    for i in range(2, len(score) - 2):
        if (
            board_delta[i - 2 : i + 3].max() < 5
            and np.abs(score[i - 2 : i + 3] - score[i]).mean(axis=(1, 2, 3)).max() < 2.5
        ):
            stable[i] = True
    prototypes = []
    frames = []
    for i in np.flatnonzero(stable):
        roi = score[i]
        if prototypes:
            diff = np.abs(np.asarray(prototypes) - roi)
            # Maximum MAE across separate numeric cells prevents a score
            # change in one row from being diluted by unchanged pixels.
            d = np.max(
                np.stack(
                    [
                        diff[:, :7, :11].mean(axis=(1, 2, 3)),
                        diff[:, 7:, :11].mean(axis=(1, 2, 3)),
                        diff[:, :7, 11:].mean(axis=(1, 2, 3)),
                        diff[:, 7:, 11:].mean(axis=(1, 2, 3)),
                    ]
                ),
                axis=0,
            )
            k = int(d.argmin())
            if d[k] < 4.5:
                assignment[i] = k
                distance[i] = d[k]
                continue
        assignment[i] = len(prototypes)
        distance[i] = 0
        prototypes.append(roi.copy())
        frames.append(int(i))
    clusters = []
    for k, index in enumerate(frames):
        hits = np.flatnonzero(assignment == k)
        clusters.append(
            {
                "cluster_id": k,
                "representative_frame": index,
                "first_frame": int(hits[0]),
                "last_frame": int(hits[-1]),
                "assigned_frames": len(hits),
                "max_cell_mae": float(np.nanmax(distance[hits])),
            }
        )
    (out / "clusters.json").write_text(json.dumps(clusters, indent=2) + "\n")
    with (out / "assignments.csv").open("w", newline="") as data:
        writer = csv.writer(data)
        writer.writerow(["source_frame_index", "cluster_id", "max_cell_mae", "name_mae", "status"])
        for i, k in enumerate(assignment):
            writer.writerow(
                [
                    i,
                    k,
                    "" if k < 0 else round(distance[i], 4),
                    round(board_delta[i], 4),
                    "stable_appearance"
                    if k >= 0
                    else ("board_not_verified_visible" if board_delta[i] >= 5 else "transitional_or_unstable"),
                ]
            )
    # Export source-bound review images, 60 per page / 3 columns.
    for page in range(0, len(clusters), 60):
        curr = clusters[page : page + 60]
        sheet = np.full((95 * ((len(curr) + 2) // 3), 420 * 3, 3), 245, dtype=np.uint8)
        for j, cluster in enumerate(curr):
            img = cv2.imread(str(frame_path(dataset, cluster["representative_frame"])))
            crop = img[56:132, 296:710]
            x = j % 3 * 420
            y = j // 3 * 95
            sheet[y : y + crop.shape[0], x : x + crop.shape[1]] = crop
            cv2.putText(
                sheet,
                f"ID {cluster['cluster_id']} frame {cluster['representative_frame']} n={cluster['assigned_frames']}",
                (x + 2, y + 90),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.47,
                (0, 0, 0),
                1,
                cv2.LINE_AA,
            )
        cv2.imwrite(str(out / f"clusters-{page // 60:02d}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 96])
    print(f"{len(clusters)} clusters; {sum(assignment >= 0)}/{len(features)} stable source frames", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.dataset, a.out)
