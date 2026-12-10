"""Independent source-frame materialization and conservative visual proposals.

No production pipeline imports, inference caches, or application sessions.
The proposals are not gold labels. Full-resolution JPEGs are review copies;
decoded BGR digests bind each observation to the original video.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import time
from fractions import Fraction
from pathlib import Path

import av
import cv2
import numpy as np

VERSION = "independent-static-camera-proposals-v1"


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def background(path: Path, count: int = 96) -> np.ndarray:
    cap = cv2.VideoCapture(str(path))
    try:
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        images = []
        for i in np.linspace(0, n - 1, count, dtype=int):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
            ok, img = cap.read()
            if ok:
                images.append(cv2.resize(img, (960, 540), interpolation=cv2.INTER_AREA))
        if len(images) < count // 2:
            raise RuntimeError("Insufficient background samples")
        return np.median(np.stack(images), axis=0).astype(np.uint8)
    finally:
        cap.release()


def components(mask: np.ndarray):
    n, _labels, stats, centroids = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    return [(tuple(map(int, stats[i])), tuple(map(float, centroids[i]))) for i in range(1, n)]


def visual_proposals(img: np.ndarray, bg: np.ndarray, prior: np.ndarray | None):
    # Test-1-specific broad search ROI, not trusted court-plane geometry.
    diff = cv2.absdiff(img, bg).max(axis=2)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    motion = cv2.absdiff(img, prior).max(axis=2) if prior is not None else np.zeros_like(diff)
    region = np.zeros_like(diff)
    cv2.fillConvexPoly(region, np.array([(260, 174), (701, 174), (825, 522), (136, 522)], np.int32), 1)
    fg = ((diff >= 35) & (region > 0)).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((7, 5), np.uint8))
    people = []
    for (x, y, w, h, area), (_cx, _cy) in components(fg):
        if h < 20 or w < 6 or area < 100 or h > 180 or w > 170:
            continue
        foot = (float(x + w / 2), float(y + h - 1))
        people.append(
            {
                "bbox_xyxy": [2 * x, 2 * y, 2 * (x + w), 2 * (y + h)],
                "foot_xy": [round(2 * foot[0], 2), round(2 * foot[1], 2)],
                "foreground_area_halfres": area,
                "region_hint": "far" if foot[1] < 333 else "near",
                "evidence_status": "machine_proposal",
            }
        )
    people.sort(key=lambda p: -p["foreground_area_halfres"])
    # Retain plausible bright moving spots without claiming they are shuttle
    # observations. A separate full-res crop/human adjudication is required.
    chroma = img.max(axis=2).astype(np.int16) - img.min(axis=2).astype(np.int16)
    flight_region = np.zeros_like(diff)
    cv2.fillConvexPoly(flight_region, np.array([(277, 90), (680, 90), (820, 520), (140, 520)], np.int32), 1)
    tiny = ((diff >= 24) & (motion >= 14) & (gray >= 95) & (chroma < 100) & (flight_region > 0)).astype(np.uint8)
    shuttles = []
    for (x, y, w, h, area), (cx, cy) in components(tiny):
        if not (1 <= area <= 45 and w <= 14 and h <= 16):
            continue
        xx, yy = int(round(cx)), int(round(cy))
        support = float(diff[yy, xx]) + float(motion[yy, xx]) + 0.35 * float(gray[yy, xx])
        shuttles.append(
            {
                "center_xy": [round(2 * cx, 2), round(2 * cy, 2)],
                "bbox_xyxy": [2 * x, 2 * y, 2 * (x + w), 2 * (y + h)],
                "area_halfres": area,
                "heuristic_rank_score": round(support, 2),
                "evidence_status": "machine_proposal",
            }
        )
    shuttles.sort(key=lambda p: -p["heuristic_rank_score"])
    # Scoreboard ROI at native coordinates x=285..755, y=55..165, resampled
    # only for appearance clustering; actual crops retained separately.
    crop = img[27:85, 142:378]
    score_feature = cv2.resize(crop, (118, 29), interpolation=cv2.INTER_AREA)
    return people[:12], shuttles[:24], score_feature, float(motion.mean()), float((motion > 24).mean())


def run(source: Path, output: Path):
    cv2.setNumThreads(1)
    source = source.resolve(strict=True)
    assert not output.exists()
    output.mkdir(parents=True)
    (output / "frames").mkdir()
    source_sha = sha(source)
    started = time.perf_counter()
    bg = background(source)
    cv2.imwrite(str(output / "background-review.png"), bg)
    old = None
    features = []
    rows = []
    with (
        (output / "frames.jsonl").open("w") as frame_log,
        (output / "proposals.jsonl").open("w") as proposal_log,
        av.open(str(source)) as container,
    ):
        stream = container.streams.video[0]
        stream.thread_type = "AUTO"
        stream.codec_context.thread_count = 4
        clock = Fraction(stream.time_base.numerator, stream.time_base.denominator)
        expected = int(stream.frames or 0)
        fps = Fraction(stream.average_rate.numerator, stream.average_rate.denominator)
        for idx, frame in enumerate(container.decode(stream)):
            image = frame.to_ndarray(format="bgr24")
            h, w = image.shape[:2]
            if (w, h) != (1920, 1080):
                raise ValueError(f"Test1 native geometry changed at {idx}: {w}x{h}")
            time_base = Fraction(frame.time_base.numerator, frame.time_base.denominator)
            pts = frame.pts
            if pts is None:
                raise ValueError(f"Missing source PTS at {idx}")
            time_s = pts * time_base
            rel = f"frames/{idx // 1000:03d}/frame-{idx:06d}.jpg"
            dest = output / rel
            dest.parent.mkdir(exist_ok=True)
            ok, jpg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 95])
            if not ok:
                raise RuntimeError(f"Could not encode frame {idx}")
            data = jpg.tobytes()
            dest.write_bytes(data)
            row = {
                "frame_index": idx,
                "source_stream_index": stream.index,
                "source_pts": pts,
                "source_time_base": [time_base.numerator, time_base.denominator],
                "source_seconds": float(time_s),
                "width": w,
                "height": h,
                "frame_path": rel,
                "decoded_bgr_sha256": hashlib.sha256(image.tobytes()).hexdigest(),
                "review_jpeg_sha256": hashlib.sha256(data).hexdigest(),
            }
            frame_log.write(json.dumps(row) + "\n")
            small = cv2.resize(image, (960, 540), interpolation=cv2.INTER_AREA)
            people, shuttle, feature, motion_mean, motion_frac = visual_proposals(small, bg, old)
            old = small
            features.append(feature)
            proposal_log.write(
                json.dumps(
                    {
                        "frame_index": idx,
                        "source_pts": pts,
                        "person_candidates": people,
                        "shuttle_candidates": shuttle,
                        "mean_abs_interframe_difference": motion_mean,
                        "changed_fraction": motion_frac,
                        "status": "machine_proposal",
                        "method": VERSION,
                    }
                )
                + "\n"
            )
            rows.append((idx, pts, float(time_s), len(people), len(shuttle), motion_mean, motion_frac))
            if idx % 500 == 0:
                print(idx, "/", expected, "elapsed", round(time.perf_counter() - started, 1), flush=True)
    if expected and len(rows) != expected:
        raise ValueError(f"Expected {expected}, decoded {len(rows)}")
    if len(rows) < 2 or not all(b[1] > a[1] for a, b in itertools.pairwise(rows)):
        raise ValueError("PTS are not strictly increasing")
    # Do not conflate source and canonical indexes: record actual source clock
    # and independently prove CFR for this specific recording.
    cfr = all(Fraction(r[1] - rows[0][1]) * clock == Fraction(r[0], 1) / fps for r in rows)
    np.save(output / "scoreboard-features.npy", np.stack(features))
    with (output / "frame-summary.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "frame_index",
                "pts",
                "seconds",
                "person_candidates",
                "shuttle_candidates",
                "motion_mean",
                "motion_fraction",
            ]
        )
        writer.writerows(rows)
    assert sha(source) == source_sha, "Source changed during extraction"
    manifest = {
        "schema_version": 1,
        "source_path": str(source),
        "source_sha256": source_sha,
        "source_bytes": source.stat().st_size,
        "stream_index": 0,
        "decoded_frame_count": len(rows),
        "declared_frames": expected,
        "fps": [fps.numerator, fps.denominator],
        "source_time_base": [clock.numerator, clock.denominator],
        "first_pts": rows[0][1],
        "last_pts": rows[-1][1],
        "cfr_verified": cfr,
        "width": 1920,
        "height": 1080,
        "review_encoding": "JPEG quality 95; lossy review images; source BGR hash authoritative",
        "proposal_method": VERSION,
        "software": {
            "python": __import__("sys").version,
            "av": av.__version__,
            "opencv": cv2.__version__,
            "numpy": np.__version__,
        },
        "elapsed_seconds": time.perf_counter() - started,
        "semantic_ground_truth_status": "unverified; independent review/adjudication required",
    }
    write_json(output / "manifest.json", manifest)
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.source, args.output)
