"""Human-picked Test1 court anchor and guarded propagation on actual pixels."""

import argparse
import concurrent.futures
import json
from pathlib import Path

import cv2
import numpy as np

# Line center intersections read on source frame 1200, native 1920x1080.
# Court measurement is approximate to ~3 px, not subpixel truth.
CORNERS = np.float32([[620, 455], [1291, 453], [1476, 983], [438, 986]])
# Doubles court dimensions; singles sidelines 0.46m inward.
METRES = np.float32([[0, 0], [6.1, 0], [6.1, 13.4], [0, 13.4]])
# Independent line intersection checks across the whole visible court.
ANCHORS = np.float32(
    [
        [620, 455],
        [1291, 453],
        [1476, 983],
        [438, 986],
        [574, 592],
        [1339, 591],
        [523, 744],
        [1398, 742],
        [956, 455],
        [957, 984],
    ]
)


def inspect(dataset, indices):
    cv2.setNumThreads(1)
    ref = cv2.imread(str(dataset / "background-review.png"), cv2.IMREAD_GRAYSCALE)
    checks = []
    for x, y in ANCHORS / 2:
        x = int(round(x))
        y = int(round(y))
        checks.append((x, y, ref[y - 9 : y + 10, x - 9 : x + 10]))
    out = []
    for i in indices:
        path = dataset / "frames" / f"{i // 1000:03d}" / f"frame-{i:06d}.jpg"
        img = cv2.imread(str(path), cv2.IMREAD_REDUCED_GRAYSCALE_2)
        if img is None:
            raise ValueError(f"Missing frame {i}")
        matches = []
        for x, y, patch in checks:
            space = img[y - 15 : y + 16, x - 15 : x + 16]
            correlation = cv2.matchTemplate(space, patch, cv2.TM_CCOEFF_NORMED)
            _, peak, _, location = cv2.minMaxLoc(correlation)
            dx, dy = 2 * (location[0] - 6), 2 * (location[1] - 6)
            matches.append(
                {
                    "correlation": round(float(peak), 4),
                    "delta_xy_px": [dx, dy],
                    "passes": bool(peak >= 0.78 and abs(dx) <= 4 and abs(dy) <= 4),
                }
            )
        n = sum(m["passes"] for m in matches)
        # At least three of four corners plus three interior anchors. An
        # occluded corner must not cause us to invent another court fit.
        valid = sum(m["passes"] for m in matches[:4]) >= 3 and n >= 7
        out.append(
            {
                "frame_index": i,
                "status": "anchor_pixel_match_proposal" if valid else "withheld",
                "court_id": "test1-static-court" if valid else None,
                "anchor_checks": matches,
                "passed_anchors": n,
            }
        )
    return out


def run(dataset, out, workers):
    out.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((dataset / "manifest.json").read_text())
    H = cv2.getPerspectiveTransform(CORNERS, METRES)
    H_inv = np.linalg.inv(H)
    ref = {
        "source_sha256": manifest["source_sha256"],
        "source_frame_index": 1200,
        "source_pts": 1200 * 512,
        "coordinate_frame": "native_pixels",
        "physical_units": "metres",
        "corners_xy": CORNERS.tolist(),
        "corner_order": ["far_left", "far_right", "near_right", "near_left"],
        "manual_corner_estimated_error_px": 4,
        "court_dimensions_metres": [6.1, 13.4],
        "pixels_to_ground_m": H.tolist(),
        "ground_m_to_pixels": H_inv.tolist(),
        "status": "single_visual_review_anchor",
        "physical_basis": "flat regulation doubles court; only ground-plane positions",
        "anchor_points_xy": ANCHORS.tolist(),
        "eligibility": "proposals on unreviewed frames need pixel check; no 3D shuttle measurement",
    }
    (out / "court-anchor.json").write_text(json.dumps(ref, indent=2) + "\n")
    img = cv2.imread(str(dataset / "frames/001/frame-001200.jpg"))
    for x1, y1, x2, y2 in [
        (0, 0, 6.1, 0),
        (0, 13.4, 6.1, 13.4),
        (0, 0, 0, 13.4),
        (6.1, 0, 6.1, 13.4),
        (0.46, 0, 0.46, 13.4),
        (5.64, 0, 5.64, 13.4),
        (0, 6.7, 6.1, 6.7),
        (0, 4.72, 6.1, 4.72),
        (0, 8.68, 6.1, 8.68),
        (0, 0.76, 6.1, 0.76),
        (0, 12.64, 6.1, 12.64),
        (3.05, 0, 3.05, 4.72),
        (3.05, 8.68, 3.05, 13.4),
    ]:
        p = cv2.perspectiveTransform(np.float32([[[x1, y1], [x2, y2]]]), H_inv)[0]
        cv2.line(
            img, tuple(np.round(p[0]).astype(int)), tuple(np.round(p[1]).astype(int)), (0, 180, 255), 2, cv2.LINE_AA
        )
    cv2.imwrite(str(out / "court-anchor-overlay.jpg"), img)
    n = manifest["decoded_frame_count"]
    count = 0
    with (
        concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool,
        (out / "court-frames.jsonl").open("w") as target,
    ):
        for rows in pool.map(
            inspect, [dataset] * ((n + 499) // 500), [range(i, min(i + 500, n)) for i in range(0, n, 500)]
        ):
            for row in rows:
                count += row["court_id"] is not None
                target.write(json.dumps(row) + "\n")
    (out / "coverage.json").write_text(
        json.dumps(
            {
                "frames": n,
                "pixel_matched_proposals": count,
                "withheld": n - count,
                "manual_source_anchor_count": 1,
                "status": "propagated_proposals_not_gold",
            },
            indent=2,
        )
        + "\n"
    )
    print(f"{count}/{n} template matched; {n - count} withheld", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=6)
    a = p.parse_args()
    run(a.dataset, a.out, a.workers)
