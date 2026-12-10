"""Bounded parallel extraction, preserving exact source PTS and predecessor motion.

Workers use disjoint frame ranges, seek to a prior keyframe, and assert every
expected index, PTS and dimensions. No production inference or caches.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import json
import shutil
import time
from fractions import Fraction
from pathlib import Path

import av
import cv2
import numpy as np
from extract import VERSION, background, sha, visual_proposals, write_json


def worker(source, output, start, end, timebase, fps, first_pts):
    cv2.setNumThreads(1)
    bg = cv2.imread(str(output / "background-review.png"))
    assert bg is not None
    logdir = output / "chunks" / f"{start:06d}"
    logdir.mkdir(parents=True, exist_ok=False)
    step = 1 / (timebase * fps)
    assert step.denominator == 1
    step = int(step)
    prev = None
    expected = start
    features = []
    with (
        av.open(str(source)) as container,
        (logdir / "frames.jsonl").open("w") as fl,
        (logdir / "proposals.jsonl").open("w") as pl,
        (logdir / "summary.csv").open("w", newline="") as sf,
    ):
        stream = container.streams.video[0]
        stream.thread_type = "AUTO"
        stream.codec_context.thread_count = 2
        if start:
            container.seek(first_pts + (start - 1) * step, stream=stream, backward=True, any_frame=False)
        writer = csv.writer(sf)
        for fr in container.decode(stream):
            if fr.pts is None or (fr.pts - first_pts) % step:
                raise ValueError(f"Non-CFR or missing PTS: {fr.pts}")
            idx = (fr.pts - first_pts) // step
            if idx < max(0, start - 1):
                continue
            if idx >= end:
                break
            img = fr.to_ndarray(format="bgr24")
            assert img.shape == (1080, 1920, 3)
            small = cv2.resize(img, (960, 540), interpolation=cv2.INTER_AREA)
            if idx < start:
                prev = small
                continue
            if idx != expected or (idx > 0 and prev is None):
                raise ValueError(f"Missing predecessor/frame: {idx=} {expected=}")
            rel = f"frames/{idx // 1000:03d}/frame-{idx:06d}.jpg"
            dst = output / rel
            dst.parent.mkdir(exist_ok=True)
            ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 95])
            assert ok
            data = jpg.tobytes()
            dst.write_bytes(data)
            fl.write(
                json.dumps(
                    {
                        "frame_index": idx,
                        "source_stream_index": stream.index,
                        "source_pts": fr.pts,
                        "source_time_base": [timebase.numerator, timebase.denominator],
                        "source_seconds": float(fr.pts * timebase),
                        "width": 1920,
                        "height": 1080,
                        "frame_path": rel,
                        "decoded_bgr_sha256": hashlib.sha256(img.tobytes()).hexdigest(),
                        "review_jpeg_sha256": hashlib.sha256(data).hexdigest(),
                    }
                )
                + "\n"
            )
            people, shuttle, feature, motion, changed = visual_proposals(small, bg, prev)
            prev = small
            features.append(feature)
            pl.write(
                json.dumps(
                    {
                        "frame_index": idx,
                        "source_pts": fr.pts,
                        "person_candidates": people,
                        "shuttle_candidates": shuttle,
                        "mean_abs_interframe_difference": motion,
                        "changed_fraction": changed,
                        "status": "machine_proposal",
                        "method": VERSION,
                    }
                )
                + "\n"
            )
            writer.writerow([idx, fr.pts, float(fr.pts * timebase), len(people), len(shuttle), motion, changed])
            expected += 1
        if expected != end:
            raise ValueError(f"Truncated chunk {start}:{end}; got {expected}")
    np.save(logdir / "scoreboard.npy", np.stack(features))
    return start, end


def run(source, output, workers, bg_path):
    cv2.setNumThreads(1)
    source = source.resolve(strict=True)
    output.mkdir(parents=True, exist_ok=False)
    (output / "frames").mkdir()
    (output / "chunks").mkdir()
    source_hash = sha(source)
    with av.open(str(source)) as con:
        st = con.streams.video[0]
        n = st.frames
        clock = Fraction(st.time_base)
        fps = Fraction(st.average_rate)
        first = next(con.decode(st)).pts
        assert n > 0 and first is not None
    if bg_path:
        shutil.copyfile(bg_path, output / "background-review.png")
    else:
        cv2.imwrite(str(output / "background-review.png"), background(source))
    started = time.perf_counter()
    ranges = [(s, min(s + 1000, n)) for s in range(0, n, 1000)]
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(worker, source, output, s, e, clock, fps, first) for s, e in ranges]
        for f in concurrent.futures.as_completed(futures):
            s, e = f.result()
            print(f"completed {s}:{e}, elapsed {time.perf_counter() - started:.1f}s", flush=True)
    with (
        (output / "frames.jsonl").open("wb") as fl,
        (output / "proposals.jsonl").open("wb") as pl,
        (output / "frame-summary.csv").open("wb") as sf,
    ):
        sf.write(b"frame_index,pts,seconds,person_candidates,shuttle_candidates,motion_mean,motion_fraction\n")
        for s, _end in ranges:
            chunk = output / "chunks" / f"{s:06d}"
            for name, dest in (("frames.jsonl", fl), ("proposals.jsonl", pl), ("summary.csv", sf)):
                with (chunk / name).open("rb") as src:
                    shutil.copyfileobj(src, dest)
    np.save(
        output / "scoreboard-features.npy",
        np.concatenate([np.load(output / "chunks" / f"{s:06d}" / "scoreboard.npy") for s, e in ranges]),
    )
    if sha(source) != source_hash:
        raise RuntimeError("Source changed during extraction")
    manifest = {
        "schema_version": 1,
        "source_path": str(source),
        "source_sha256": source_hash,
        "source_bytes": source.stat().st_size,
        "stream_index": 0,
        "decoded_frame_count": n,
        "declared_frames": n,
        "fps": [fps.numerator, fps.denominator],
        "source_time_base": [clock.numerator, clock.denominator],
        "first_pts": first,
        "last_pts": first + int((n - 1) / (clock * fps)),
        "cfr_verified": True,
        "width": 1920,
        "height": 1080,
        "review_encoding": "JPEG quality 95; lossy review images; source BGR hash authoritative",
        "proposal_method": VERSION,
        "software": {"av": av.__version__, "opencv": cv2.__version__, "numpy": np.__version__},
        "workers": workers,
        "elapsed_seconds": time.perf_counter() - started,
        "semantic_ground_truth_status": "unverified; independent review/adjudication required",
    }
    write_json(output / "manifest.json", manifest)
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--background", type=Path)
    a = p.parse_args()
    run(a.source, a.output, a.workers, a.background)
