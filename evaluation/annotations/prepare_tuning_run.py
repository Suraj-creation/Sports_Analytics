"""Prepare a new full Test 1 trial without providing labels to the runner.

Reuse the frozen reference policy, never its original predictions. The
separate run_production entry point verifies the request's execution pins.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from compare_production import digest, load, verify_freeze
from run_production import execution_pins


def prepare(frozen_run: Path, reference: Path, output: Path, profile: str):
    frozen_run, reference, output = (p.resolve() for p in (frozen_run, reference, output))
    if output.is_relative_to(frozen_run) or output.is_relative_to(reference):
        raise ValueError("new trial must be outside frozen runs")
    verify_freeze(frozen_run, reference)
    original = load(frozen_run / "inference.json")
    video = Path(original["source"]).resolve(strict=True)
    pins = execution_pins(video, profile)
    if original["status"] != "analysed" or pins["source_sha256"] != original["source_sha256"]:
        raise ValueError("trial must reference the same complete original source")
    policy = load(frozen_run / "metric-protocol.json")
    if policy["source_sha256"] != original["source_sha256"]:
        raise ValueError("frozen metric policy differs from the original source")
    # Only the tested implementation pin changes; matching, tolerances,
    # populations, taxonomy, evidence and uncertainty rules remain identical.
    policy["prediction_pin"] = f"prepared trial: {pins['sha']}, {profile}, exact worktree hashes in tuning-request.json"
    policy["previous_metric_protocol_sha256"] = digest(frozen_run / "metric-protocol.json")
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(frozen_run / "annotation-freeze.sha256", output / "annotation-freeze.sha256")
    (output / "metric-protocol.json").write_text(json.dumps(policy, indent=2, allow_nan=False) + "\n")
    (output / "metric-protocol.sha256").write_text(
        f"{digest(output / 'metric-protocol.json')}  {output / 'metric-protocol.json'}\n"
    )
    (output / "tuning-request.json").write_text(
        json.dumps(
            {
                **pins,
                "source": str(video),
                "baseline_report_sha256": digest(frozen_run / "inference.json"),
                "annotation_freeze_sha256": digest(output / "annotation-freeze.sha256"),
                "metric_protocol_sha256": digest(output / "metric-protocol.json"),
                "scope": "same-source development; no independent held-out claim",
            },
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )
    verify_freeze(output, reference)
    print(f"Prepared {output} for {profile}; inference not started.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-run", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", required=True)
    args = parser.parse_args()
    prepare(args.frozen_run, args.reference, args.output, args.profile)
