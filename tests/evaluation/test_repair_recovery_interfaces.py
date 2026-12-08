import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from evaluation.tools import pipeline_repair_evaluation as evaluation
from evaluation.tools import production_external_semantic_replay as replay


def test_no_reference_access_when_completion_proof_fails(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise ValueError("incomplete producer")

    monkeypatch.setattr(evaluation, "load_finished_input", fail)
    monkeypatch.setattr(evaluation, "read_csv", lambda *a: pytest.fail("reference read before verification"))
    with pytest.raises(ValueError, match="incomplete producer"):
        evaluation.evaluate(
            tmp_path / "run",
            "SESSION",
            tmp_path / "labels.csv",
            tmp_path / "out",
            completion_recovery=tmp_path / "recovery",
        )


def test_default_loader_does_not_infer_recovery_for_failed_worker(tmp_path):
    (tmp_path / "inference.json").write_text('{"status":"partial_or_failed"}')
    tmp_path.with_suffix(".executor.json").write_text("{}")
    with pytest.raises(ValueError, match="finished source-guarded"):
        replay.load_finished_input(tmp_path, "SESSION")


def test_explicit_recovery_cannot_be_used_for_other_session(tmp_path, monkeypatch):
    session = tmp_path / "session.json"
    session.write_text('{"session_id":"ACTUAL"}')
    module = SimpleNamespace(verify_completion_receipt=lambda *a: {"session_path": session})
    monkeypatch.setitem(sys.modules, "evaluation.tools.pipeline_repair_completion", module)
    with pytest.raises(ValueError, match="different session"):
        replay.load_finished_input(tmp_path, "OTHER", completion_recovery=Path("explicit"))
