"""Create source-bound rally review contact sheets and per-hit context crops."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np


def run(dataset, alignment, out):
    out.mkdir(parents=True, exist_ok=False)
    rows = defaultdict(list)
    with (alignment / "strokes-external-alignment-proposals.jsonl").open() as f:
        for line in f:
            s = json.loads(line)
            rows[(s["game"], s["reference_rally"])].append(s)
    groups = list(rows.items())
    for page in range(0, len(groups), 6):
        sheet = np.full((6 * 255, 3 * 420, 3), 245, np.uint8)
        for j, ((game, rally), strokes) in enumerate(groups[page : page + 6]):
            for i, s in enumerate([strokes[0], strokes[len(strokes) // 2], strokes[-1]]):
                idx = s["source_frame_index"]
                f = s["external_fields"]
                img = cv2.imread(str(dataset / "frames" / f"{idx // 1000:03d}" / f"frame-{idx:06d}.jpg"))
                for k, color in [("player", (255, 0, 255)), ("opponent", (0, 255, 255))]:
                    try:
                        xy = tuple(int(float(f[f"{k}_location_{a}"]) * 1.5) for a in ("x", "y"))
                    except ValueError:
                        continue
                    cv2.circle(img, xy, 16, color, 4)
                    cv2.drawMarker(img, xy, color, cv2.MARKER_CROSS, 20, 3)
                tile = cv2.resize(img[270:1020, 310:1600], (420, 235), interpolation=cv2.INTER_AREA)
                x = i * 420
                y = j * 255
                sheet[y : y + 235, x : x + 420] = tile
                cv2.putText(
                    sheet,
                    f"G{game} R{rally} shot{s['stroke_number']} frame{idx}",
                    (x + 2, y + 250),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.50,
                    (0, 0, 0),
                    1,
                    cv2.LINE_AA,
                )
        cv2.imwrite(str(out / f"rally-review-{page // 6:02d}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 95])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("alignment", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.dataset, a.alignment, a.out)
