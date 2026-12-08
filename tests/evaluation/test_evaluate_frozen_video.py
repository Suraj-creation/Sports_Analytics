from __future__ import annotations

import pytest

from evaluation.tools.evaluate_frozen_video import verify_candidate


def test_b_candidate_bound_to_source_and_profile():
    source, profile = "a" * 64, "b" * 64
    worker = {"source_manifest_sha256": source, "variant_profile_sha256": profile}
    candidate = {
        "source_manifest_sha256": source,
        "profile_sha256": profile,
        "frozen_before_B": True,
        "selection_basis": "Video A only",
    }
    verify_candidate(worker, candidate)
    for wrong in [
        None,
        {**candidate, "profile_sha256": "c" * 64},
        {**candidate, "frozen_before_B": False},
        {**candidate, "selection_basis": "Video B metrics"},
        {**candidate, "source_manifest_sha256": None},
    ]:
        with pytest.raises(ValueError):
            verify_candidate(worker, wrong)
    with pytest.raises(ValueError):
        verify_candidate({}, candidate)


def test_b_baseline_arm_bound_separately():
    worker = {"source_manifest_sha256": "c" * 64, "variant_profile_sha256": "d" * 64}
    candidate = {
        "source_manifest_sha256": "a" * 64,
        "profile_sha256": "b" * 64,
        "baseline_source_manifest_sha256": "c" * 64,
        "baseline_profile_sha256": "d" * 64,
        "frozen_before_B": True,
        "selection_basis": "Video A only",
    }
    verify_candidate(worker, candidate, "baseline")
    with pytest.raises(ValueError):
        verify_candidate(worker, candidate, "final")
    with pytest.raises(ValueError):
        verify_candidate(worker, candidate, "undeclared")


def test_b_worker_must_bind_exact_receipt_at_launch():
    from evaluation.tools.evaluate_frozen_video import verify_worker_freeze

    receipt_hash = "c" * 64
    worker = {
        "benchmark_arm": "baseline",
        "candidate_receipt_sha256": receipt_hash,
        "candidate_receipt_unchanged": True,
        "candidate_freeze_verified_at_utc": "2026-12-04T05:00:00+00:00",
    }
    verify_worker_freeze(worker, receipt_hash, "baseline")
    for invalid in (
        {},
        {**worker, "benchmark_arm": "final"},
        {**worker, "candidate_receipt_sha256": "a" * 64},
        {**worker, "candidate_receipt_unchanged": False},
        {**worker, "candidate_freeze_verified_at_utc": "2026-12-04T05:00:00"},
        {**worker, "candidate_freeze_verified_at_utc": "invalid"},
    ):
        with pytest.raises(ValueError):
            verify_worker_freeze(invalid, receipt_hash, "baseline")
