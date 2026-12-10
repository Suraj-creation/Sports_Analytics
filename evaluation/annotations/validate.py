"""Validate a completed dataset's frame identity, provenance, and label gates."""

import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path

import av


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(root, full_jpeg_hashes=False):
    dataset = root / "dataset"
    m = json.loads((dataset / "manifest.json").read_text())
    n = m["decoded_frame_count"]
    assert digest(Path(m["source_path"])) == m["source_sha256"]
    files = sorted((dataset / "frames").glob("*/*.jpg"))
    assert len(files) == n
    rows = []
    with (dataset / "frames.jsonl").open() as f:
        for i, line in enumerate(f):
            r = json.loads(line)
            assert r["frame_index"] == i
            assert r["source_pts"] == m["first_pts"] + i * 512
            assert Fraction(*r["source_time_base"]) == Fraction(*m["source_time_base"])
            assert Fraction(r["source_pts"], 15360) == Fraction(i, 30)
            assert (dataset / r["frame_path"]).is_file()
            if full_jpeg_hashes:
                assert digest(dataset / r["frame_path"]) == r["review_jpeg_sha256"]
            rows.append(r)
    assert len(rows) == n
    # Independent original-video decode at chunk boundaries, verifying
    # that seek-based extraction has not slipped by a frame or changed BGR.
    samples = sorted(set([0, 1, 831, 1200, n - 1, *range(999, n, 1000), *range(1000, n, 1000)]))
    with av.open(m["source_path"]) as c:
        stream = c.streams.video[0]
        stream.thread_type = "AUTO"
        stream.codec_context.thread_count = 3
        for i in samples:
            target = rows[i]["source_pts"]
            c.seek(target, stream=stream, backward=True, any_frame=False)
            frame = next(fr for fr in c.decode(stream) if fr.pts >= target)
            assert frame.pts == target
            assert (
                hashlib.sha256(frame.to_ndarray(format="bgr24").tobytes()).hexdigest() == rows[i]["decoded_bgr_sha256"]
            )
    # Ensure no manual known-negative got invented outside reviewed intervals.
    with (root / "deliverable/frame-evidence.jsonl").open() as f:
        count = 0
        for i, line in enumerate(f):
            row = json.loads(line)
            assert row["frame_index"] == i
            count += 1
            assert (row["shuttle_direct_review"] is None) == (not 1194 <= i <= 1240)
            if not row["contact_interval_membership"]:
                assert row["contact_status"] == "unreviewed_no_negative_assertion"
            if row["score"] is None:
                assert row["score_status"] != "single_visual_review"
        assert count == n
    with (root / "deliverable/strokes.jsonl").open() as f:
        previous = {}
        for line in f:
            r = json.loads(line)
            k = (r["game"], r["reference_rally"])
            assert 0 <= r["source_frame_index"] < n
            assert r["source_frame_index"] > previous.get(k, -1)
            previous[k] = r["source_frame_index"]
            if r["direct_review_contact_interval_frames"]:
                assert k == (1, 2)
                lo, hi = r["direct_review_contact_interval_frames"]
                assert 0 <= lo <= hi < n
            else:
                assert r["contact_exact_frame_verified"] is False
    info = {
        "source_sha256_verified": True,
        "indexed_frames": n,
        "jpeg_hashes_verified": n if full_jpeg_hashes else 0,
        "original_decoded_bgr_hash_samples_verified": len(samples),
        "sample_indexes": samples,
        "source_pts_verified": n,
        "semantic_status_gates_verified": True,
        "status": "PASS",
        "scope": "structural/source-binding validation only; not semantic accuracy proof",
    }
    (root / "deliverable/validation.json").write_text(json.dumps(info, indent=2) + "\n")
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--full-jpeg-hashes", action="store_true")
    a = p.parse_args()
    run(a.root, a.full_jpeg_hashes)
