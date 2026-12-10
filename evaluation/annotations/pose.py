"""Independent MediaPipe BlazePose Lite proposals from source review frames.

Per-frame, per-candidate crop IMAGE mode; no temporal tracking state and no
production dependencies. The body segmentation and normalized joint outputs
are predictions, not measured physical coordinates or gold.
"""

import argparse
import concurrent.futures
import hashlib
import json
import os
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import cv2
import mediapipe as mp
import numpy as np


def mask_runs(mask):
    flat = np.asarray(mask, dtype=np.uint8).ravel()
    changes = np.flatnonzero(np.diff(np.r_[0, flat, 0]))
    return [[int(a), int(b - a)] for a, b in zip(changes[::2], changes[1::2], strict=False)]


def square_crop(box):
    left, t, r, b = box
    size = max(96, int(max(r - left, b - t) * 1.55))
    cx = (left + r) // 2
    cy = (t + b) // 2
    return [max(0, cx - size // 2), max(0, cy - size // 2), min(1920, cx + size // 2), min(1080, cy + size // 2)]


def choose_candidates(row):
    selected = []
    for region in ("far", "near"):
        possible = [p for p in row["person_candidates"] if p["region_hint"] == region]
        if possible:
            selected.append(max(possible, key=lambda p: p["foreground_area_halfres"]))
    return selected


def worker(dataset, source_rows, output, model):
    cv2.setNumThreads(1)
    opts = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model), delegate=mp.tasks.BaseOptions.Delegate.CPU),
        running_mode=mp.tasks.vision.RunningMode.IMAGE,
        num_poses=1,
        min_pose_detection_confidence=0.4,
        min_pose_presence_confidence=0.4,
        output_segmentation_masks=True,
    )
    count = 0
    detections = 0
    with mp.tasks.vision.PoseLandmarker.create_from_options(opts) as detector, output.open("w") as out:
        for row in source_rows:
            idx = row["frame_index"]
            path = dataset / "frames" / f"{idx // 1000:03d}" / f"frame-{idx:06d}.jpg"
            img = cv2.imread(str(path))
            if img is None:
                raise ValueError(f"Missing source frame {idx}")
            results = []
            for candidate in choose_candidates(row):
                left, t, r, b = square_crop(candidate["bbox_xyxy"])
                crop = cv2.cvtColor(
                    cv2.resize(img[t:b, left:r], (256, 256), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB
                )
                res = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=crop))
                result = {
                    "region_hint": candidate["region_hint"],
                    "crop_xyxy": [left, t, r, b],
                    "input_candidate_bbox_xyxy": candidate["bbox_xyxy"],
                    "status": "machine_proposal" if res.pose_landmarks else "no_model_detection",
                    "landmarks": None,
                    "segmentation": None,
                }
                if res.pose_landmarks:
                    detections += 1
                    result["landmarks"] = [
                        {
                            "index": i,
                            "x_px": round(left + j.x * (r - left), 3),
                            "y_px": round(t + j.y * (b - t), 3),
                            "relative_z": round(j.z, 5),
                            "visibility": round(j.visibility, 5),
                            "presence": round(j.presence, 5),
                        }
                        for i, j in enumerate(res.pose_landmarks[0])
                    ]
                    if res.segmentation_masks:
                        arr = res.segmentation_masks[0].numpy_view()
                        result["segmentation"] = {
                            "raster_shape": list(arr.shape),
                            "binary_threshold": 0.5,
                            "rle_format": "row_major_foreground_start_length",
                            "rle": mask_runs(arr >= 0.5),
                        }
                results.append(result)
            out.write(
                json.dumps(
                    {
                        "frame_index": idx,
                        "source_pts": row["source_pts"],
                        "candidates": results,
                        "status": "machine_proposal",
                        "model": "BlazePose GHUM Lite task fp16/1",
                    }
                )
                + "\n"
            )
            count += 1
    return count, detections


def run(dataset, output, model, workers, limit, resume=False):
    # Resuming a semantic artifact must never silently reuse another source,
    # model or configuration. Partial pilots deliberately cannot resume.
    manifest_path = dataset / "manifest.json"
    if resume and (limit or not manifest_path.exists()):
        raise ValueError("Resume requires a complete source and no pilot limit")
    output.mkdir(parents=True, exist_ok=resume)
    if manifest_path.exists():

        def digest(path):
            with path.open("rb") as f:
                return hashlib.file_digest(f, "sha256").hexdigest()

        identity = {
            "source_manifest_sha256": digest(manifest_path),
            "source_proposal_sha256": digest(dataset / "proposals.jsonl"),
            "model_sha256": digest(model),
            "version": "blazepose-image-crop-v1",
            "software": {"mediapipe": mp.__version__, "opencv": cv2.__version__, "numpy": np.__version__},
            "crop_size": 256,
            "crop_scale": 1.55,
            "detector": 0.4,
            "presence": 0.4,
            "mask": 0.5,
            "limit": limit,
        }
        receipt = output / "run-identity.json"
        if resume:
            if not receipt.exists() or json.loads(receipt.read_text()) != identity:
                raise ValueError("Interrupted run lacks matching source/model/config identity; start a new output")
        else:
            receipt.write_text(json.dumps(identity, indent=2) + "\n")
    # Pilot supports chunk files while extraction is running; completed source
    # uses the exact same frame-bound proposal rows.
    merged = dataset / "proposals.jsonl"
    paths = [merged] if merged.exists() else sorted((dataset / "chunks").glob("*/proposals.jsonl"))
    rows = []
    for path in paths:
        for line in path.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            rows.append(r)
    rows = sorted(rows, key=lambda r: r["frame_index"])
    if limit:
        rows = rows[:limit]
    else:
        manifest = json.loads((dataset / "manifest.json").read_text())
        assert [x["frame_index"] for x in rows] == list(range(manifest["decoded_frame_count"]))
    start = time.perf_counter()
    shards = (
        [rows[i : i + 500] for i in range(0, len(rows), 500)]
        if not limit
        else [rows[i : i + max(1, limit // workers)] for i in range(0, len(rows), max(1, limit // workers))]
    )
    paths = [output / f"pose-{i:04d}.jsonl" for i in range(len(shards))]
    count = detect = 0
    pending = []
    for s, p in zip(shards, paths, strict=False):
        if resume and p.exists():
            try:
                actual = [json.loads(line) for line in p.read_text().splitlines()]
                complete = [x["frame_index"] for x in actual] == [x["frame_index"] for x in s]
            except (json.JSONDecodeError, KeyError):
                complete = False
            if complete:
                count += len(actual)
                detect += sum(c["landmarks"] is not None for x in actual for c in x["candidates"])
                continue
            interrupted = output / "interrupted"
            interrupted.mkdir(exist_ok=True)
            p.rename(interrupted / (p.stem + f"-{time.time_ns()}.jsonl"))
        pending.append((s, p))
    print(f"resuming with {count} verified shard rows, {len(pending)} pending shards", flush=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
        for f in concurrent.futures.as_completed([pool.submit(worker, dataset, s, p, model) for s, p in pending]):
            c, d = f.result()
            count += c
            detect += d
            print(
                f"{count}/{len(rows)} frames, {detect} pose detections, {time.perf_counter() - start:.1f}s", flush=True
            )
    with (output / "pose-proposals.jsonl").open("wb") as dest:
        for path in paths:
            with path.open("rb") as src:
                import shutil

                shutil.copyfileobj(src, dest)
    manifest = {
        "frame_count": count,
        "detections": detect,
        "elapsed_seconds": time.perf_counter() - start,
        "model_sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
        "software": {"mediapipe": mp.__version__, "opencv": cv2.__version__, "numpy": np.__version__},
        "model_url": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task",
        "inference_mode": "IMAGE, CPU, one pose per proposed crop, no temporal state",
        "detection_confidence": 0.4,
        "presence_confidence": 0.4,
        "mask_threshold": 0.5,
        "crop_input": [256, 256],
        "source_input": "extracted native-resolution JPEG review copy",
        "status": "machine_proposals_only",
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("model", type=Path)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--resume", action="store_true")
    a = p.parse_args()
    run(a.dataset, a.output, a.model, a.workers, a.limit, a.resume)
