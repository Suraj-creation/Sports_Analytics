"""Evaluate one completed two-video run against an immutable reference freeze.

The benchmark role requires an explicit, source/profile-bound candidate freeze
before references are opened. Results remain published-reference agreement, not
physical accuracy, and a historically exposed match is not a never-seen holdout.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from evaluation.tools.production_external_reference_report import digest, read, require, write_new
from evaluation.tools.published_clip_benchmark import evaluate_snapshot


def verify_candidate(worker: dict, candidate: dict | None, arm: str = "final") -> None:
    require(arm in {"baseline", "final"}, "benchmark B requires explicit baseline/final arm")
    require(candidate is not None, "benchmark B requires a pre-run candidate freeze receipt")
    assert candidate is not None  # type narrowing after require
    require(
        candidate.get("frozen_before_B") is True and candidate.get("selection_basis") == "Video A only",
        "benchmark candidate must be frozen using Video A only",
    )
    prefix = "baseline_" if arm == "baseline" else ""
    source = candidate.get(prefix + "source_manifest_sha256")
    profile = candidate.get(prefix + "profile_sha256")
    require(
        worker.get("source_manifest_sha256") == source
        and isinstance(source, str)
        and len(source) == 64
        and worker.get("variant_profile_sha256") == profile
        and isinstance(profile, str)
        and len(profile) == 64,
        "worker source/profile differs from frozen benchmark candidate",
    )


def verify_worker_freeze(worker: dict, candidate_sha256: str, arm: str) -> None:
    """Verify the worker actually read the candidate bytes before starting B."""
    stamp = worker.get("candidate_freeze_verified_at_utc")
    require(
        worker.get("benchmark_arm") == arm
        and worker.get("candidate_receipt_sha256") == candidate_sha256
        and worker.get("candidate_receipt_unchanged") is True
        and isinstance(stamp, str),
        "worker lacks immutable pre-inference B candidate receipt binding",
    )
    try:
        guard_time = datetime.fromisoformat(stamp)
    except ValueError as exc:
        raise ValueError("invalid B freeze verification time") from exc
    require(guard_time.utcoffset() is not None, "B freeze verification time must be timezone-aware")


def evaluate_frozen(
    run: Path,
    freeze_path: Path,
    expected_freeze_sha256: str,
    output: Path,
    *,
    candidate_path: Path | None = None,
    arm: str | None = None,
) -> dict:
    run = run.resolve(strict=True)
    freeze_path = freeze_path.resolve(strict=True)
    output = output.resolve()
    require(not output.exists(), "evaluation output already exists")
    require(run not in output.parents, "evaluation output must be outside worker data")
    require(digest(freeze_path) == expected_freeze_sha256, "evaluation freeze hash mismatch")
    freeze = read(freeze_path)
    require(freeze.get("schema") == "two-video-evaluation-freeze-v1", "unsupported evaluation freeze")
    role = freeze.get("role")
    require(role in {"A", "B"}, "invalid video role")
    worker_path = run / "manifest.json"
    worker_hash = digest(worker_path)
    worker = read(worker_path)
    require(
        worker.get("status") == "complete"
        and worker.get("input_and_models_unchanged") is True
        and worker.get("source_files_unchanged") is True
        and worker.get("execution") in {"gpu_fresh_inference", "cpu_fresh_inference"}
        and worker.get("role") == role
        and worker.get("video_manifest_sha256") == freeze.get("video_manifest_sha256")
        and worker.get("input_sha256") == freeze.get("source_sha256"),
        "worker is not a matching completed fresh inference receipt",
    )
    require(freeze.get("inference_uses_reference_labels") is False, "invalid reference use")
    candidate_hash = None
    if role == "B":
        candidate_path = candidate_path.resolve(strict=True) if candidate_path is not None else None
        candidate = read(candidate_path) if candidate_path is not None else None
        require(arm is not None, "explicit benchmark arm required")
        verify_candidate(worker, candidate, arm)
        assert candidate_path is not None
        candidate_hash = digest(candidate_path)
        verify_worker_freeze(worker, candidate_hash, arm)
    root = Path(__file__).resolve().parents[2]
    for path, expected in freeze["evaluator_sha256"].items():
        require(digest(root / path) == expected, f"frozen evaluator changed: {path}")
    require(freeze.get("tolerances_frames") == [1, 3, 6], "unknown matching protocol")
    directory = freeze_path.parent
    for name, expected in freeze["frozen_files"].items():
        require(Path(name).name == name, "invalid frozen reference path")
        require(digest(directory / name) == expected, "frozen reference bytes changed")
    partitions = freeze["partition_names"]
    require(
        isinstance(partitions, list) and set(partitions).issubset(freeze["frozen_files"]),
        "unbound reference partitions",
    )
    include_rally = freeze.get("rally_iou_threshold") == 0.5
    require(
        include_rally or freeze.get("rally_iou_threshold") is None,
        "unknown rally matching protocol",
    )
    report = evaluate_snapshot(
        run / "data",
        worker["session_id"],
        directory / "full_clip_reference.json",
        freeze["frozen_files"]["full_clip_reference.json"],
        output,
        partition_paths=tuple(directory / name for name in partitions) if include_rally else (),
        partition_binding=directory / "binding.json" if include_rally else None,
        expected_partition_binding_sha256=freeze["frozen_files"]["binding.json"] if include_rally else None,
    )
    require(
        digest(worker_path) == worker_hash and digest(freeze_path) == expected_freeze_sha256,
        "worker or evaluation freeze changed during evaluation",
    )
    if role == "B":
        assert candidate_path is not None
        require(digest(candidate_path) == candidate_hash, "candidate receipt changed during evaluation")
    write_new(
        output / "freeze_receipt.json",
        {
            "schema": "two-video-evaluation-receipt-v1",
            "evaluation_freeze_sha256": expected_freeze_sha256,
            "worker_manifest_sha256": worker_hash,
            "candidate_receipt_sha256": candidate_hash,
            "role": role,
            "arm": arm,
            "scope": freeze["scope"],
            "accuracy_claim_eligible": False,
            "rally_interval_status": (
                "published interval diagnostic"
                if include_rally
                else "NR: reference is shot-anchor/outcome only; partition bounds are not rally intervals"
            ),
            "report_sha256": digest(output / "report.json"),
        },
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--evaluation-freeze", type=Path, required=True)
    parser.add_argument("--evaluation-freeze-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--candidate-receipt", type=Path)
    parser.add_argument("--arm", choices=("baseline", "final"))
    args = parser.parse_args()
    evaluate_frozen(
        args.run,
        args.evaluation_freeze,
        args.evaluation_freeze_sha256,
        args.output,
        candidate_path=args.candidate_receipt,
        arm=args.arm,
    )


if __name__ == "__main__":
    main()
