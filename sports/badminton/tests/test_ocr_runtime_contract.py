"""Configured OCR providers and actual artifact provenance must agree."""

import hashlib
import sys
from types import ModuleType, SimpleNamespace

import pytest

from bai_badminton.perception.pipeline import BadmintonPerception
from bai_badminton.perception.scoreboard import PARSER_POLICY, ScoreboardReader
from bai_engine.config import ModelChoice


def fake_rapidocr(monkeypatch, tmp_path, providers):
    rapidocr = ModuleType("rapidocr")
    monkeypatch.setitem(sys.modules, "rapidocr", rapidocr)

    calls = []
    files = {
        "det": "PP-OCRv6_det_small.onnx",
        "cls": "ch_ppocr_mobile_v2.0_cls_mobile.onnx",
        "rec": "PP-OCRv6_rec_small.onnx",
    }
    cfg, components = {}, {}
    for stage, filename in files.items():
        path = tmp_path / filename
        path.write_bytes(stage.encode())
        session = SimpleNamespace(
            _model_path=str(path),
            get_providers=lambda: list(providers),
            get_provider_options=lambda: {provider: {} for provider in providers},
        )
        cfg[stage.title()] = SimpleNamespace(ocr_version=SimpleNamespace(value="PP-OCRv6"))
        components[f"text_{stage}"] = SimpleNamespace(session=SimpleNamespace(session=session))
        components[f"_load_{stage}_model"] = lambda: None

    def create(*, params):
        calls.append(params)
        for stage in ("det", "cls", "rec"):
            components[f"text_{stage}"].session.session.get_session_options = lambda: SimpleNamespace(
                intra_op_num_threads=params.get("EngineConfig.onnxruntime.intra_op_num_threads", 0),
                inter_op_num_threads=params.get("EngineConfig.onnxruntime.inter_op_num_threads", 0),
            )
        components["text_rec"].rec_batch_num = params.get("Rec.rec_batch_num", 6)
        return SimpleNamespace(cfg=SimpleNamespace(**cfg), **components)

    monkeypatch.setattr(rapidocr, "RapidOCR", create, raising=False)
    monkeypatch.setattr("bai_badminton.perception.scoreboard.version", lambda package: "3.10.0", raising=False)
    return calls


@pytest.mark.parametrize(
    "backend,providers",
    [
        ("onnx-cpu", ["CPUExecutionProvider"]),
        ("onnx-cuda", ["CUDAExecutionProvider", "CPUExecutionProvider"]),
    ],
)
def test_loader_honors_backend_without_changing_weights_or_preprocessing(monkeypatch, tmp_path, backend, providers):
    calls = fake_rapidocr(monkeypatch, tmp_path, providers)
    reader = ScoreboardReader.load(25, backend=backend)
    assert calls == [{"EngineConfig.onnxruntime.use_cuda": backend == "onnx-cuda"}]
    assert reader.every == 25
    assert reader.runtime["package_version"] == "3.10.0"
    assert reader.runtime["requested_backend"] == backend
    assert reader.runtime["backend_fallback"] is False
    for stage, metadata in reader.runtime["stages"].items():
        assert metadata["sha256"] == hashlib.sha256(stage.encode()).hexdigest()
        assert metadata["providers"] == providers
    assert reader.runtime["stages"]["det"]["model_file"] == "PP-OCRv6_det_small.onnx"
    assert reader.runtime["stages"]["cls"]["model_file"] == "ch_ppocr_mobile_v2.0_cls_mobile.onnx"
    assert reader.model_ref.startswith("rapidocr@3.10.0+")
    assert reader.model_ref.endswith(f"+{PARSER_POLICY}")
    assert reader.runtime["parser_policy"] == PARSER_POLICY
    assert "rapidocr_v4@4" not in reader.model_ref


def test_cuda_provider_fallback_is_observed_not_assumed(monkeypatch, tmp_path):
    fake_rapidocr(monkeypatch, tmp_path, ["CPUExecutionProvider"])
    reader = ScoreboardReader.load(25, backend="onnx-cuda")
    assert reader.runtime["backend_fallback"] is True
    assert all(stage["providers"] == ["CPUExecutionProvider"] for stage in reader.runtime["stages"].values())


def test_wrong_engine_is_rejected_instead_of_silently_running_cpu():
    with pytest.raises(ValueError, match="unsupported RapidOCR backend"):
        ScoreboardReader.load(25, backend="torch-cuda")


@pytest.mark.parametrize("num_threads", [0, -1, True, 1.5, "4"])
def test_invalid_explicit_thread_count_is_rejected(num_threads):
    with pytest.raises(ValueError, match="positive integer"):
        ScoreboardReader.load(25, num_threads=num_threads)


def test_explicit_threads_are_forwarded_without_changing_default_runtime(monkeypatch, tmp_path):
    calls = fake_rapidocr(monkeypatch, tmp_path, ["CPUExecutionProvider"])
    reader = ScoreboardReader.load(25, num_threads=4)
    assert calls == [
        {
            "EngineConfig.onnxruntime.use_cuda": False,
            "EngineConfig.onnxruntime.intra_op_num_threads": 4,
            "EngineConfig.onnxruntime.inter_op_num_threads": 4,
        }
    ]
    assert reader.runtime["requested_num_threads"] == 4
    assert all(
        stage["session_options"] == {"intra_op_num_threads": 4, "inter_op_num_threads": 4}
        for stage in reader.runtime["stages"].values()
    )


def test_ignored_explicit_thread_count_is_rejected(monkeypatch, tmp_path):
    fake_rapidocr(monkeypatch, tmp_path, ["CPUExecutionProvider"])
    original = sys.modules["rapidocr"].RapidOCR

    def ignored_threads(*, params):
        result = original(params=params)
        result.text_det.session.session.get_session_options = lambda: SimpleNamespace(
            intra_op_num_threads=0, inter_op_num_threads=0
        )
        return result

    monkeypatch.setattr(sys.modules["rapidocr"], "RapidOCR", ignored_threads)
    with pytest.raises(RuntimeError, match="did not honor explicit"):
        ScoreboardReader.load(25, num_threads=4)


@pytest.mark.parametrize("params", [{}, {"num_threads": 4}, {"rec_batch_num": 1},
                                    {"num_threads": 4, "rec_batch_num": 1}])
def test_pipeline_passes_backend_records_actual_ref_and_exposes_fallback(monkeypatch, params):
    perception = BadmintonPerception.__new__(BadmintonPerception)
    perception.models, perception.degraded = {}, []
    perception.profile = SimpleNamespace(ocr_every_s=1.2)
    calls = []
    reader = SimpleNamespace(
        model_ref="rapidocr@3.10.0+actualweights",
        runtime={
            "backend_fallback": True,
            "stages": {"det": {"providers": ["CPUExecutionProvider"]}},
        },
    )

    def load(*, every, backend, **kwargs):
        calls.append({"every": every, "backend": backend, **kwargs})
        return reader

    monkeypatch.setattr(ScoreboardReader, "load", load)
    choice = ModelChoice(model="rapidocr_v4", backend="onnx-cuda", params=params)
    registry = SimpleNamespace(get=lambda _: SimpleNamespace(format="package", source={"package": "rapidocr"}))
    assert perception._load_ocr(choice, registry, 25) is reader
    assert calls == [{"every": 30, "backend": "onnx-cuda", **params}]
    assert perception.models["ocr"] == reader.model_ref
    assert perception.degraded[0].stage == "ocr_backend"
    assert "CPUExecutionProvider" in perception.degraded[0].reason


def test_non_ocr_artifact_cannot_be_reported_as_the_loaded_scoreboard_model():
    perception = BadmintonPerception.__new__(BadmintonPerception)
    perception.models, perception.degraded = {}, []
    registry = SimpleNamespace(get=lambda _: SimpleNamespace(format="onnx", source={"file": "person.onnx"}))
    assert perception._load_ocr(ModelChoice(model="person", backend="onnx-cuda"), registry, 25) is None
    assert perception.models == {}
    assert "not a RapidOCR package alias" in perception.degraded[0].reason


def test_disabled_ocr_backend_does_not_initialize_models(monkeypatch):
    perception = BadmintonPerception.__new__(BadmintonPerception)

    def forbidden(**kwargs):
        raise AssertionError("disabled backend initialized OCR")

    monkeypatch.setattr(ScoreboardReader, "load", forbidden)
    assert perception._load_ocr(ModelChoice(model="rapidocr_v4", backend="none"), None, 25) is None


def test_capability_reports_actual_ocr_versions_weights_and_fallback(tmp_path):
    from test_plugin_discipline import make_session

    session = make_session(tmp_path, "singles")
    session.perception.models["ocr"] = "rapidocr@3.10.0+actualweights"
    session.perception.scoreboard = SimpleNamespace(
        runtime={
            "package_version": "3.10.0",
            "requested_backend": "onnx-cuda",
            "backend_fallback": True,
            "stages": {
                "det": {
                    "model_file": "PP-OCRv6_det_small.onnx",
                    "providers": ["CPUExecutionProvider"],
                    "sha256": "a" * 64,
                }
            },
        }
    )
    capability = session.capabilities()["ocr"]
    assert capability["status"] == "fallback"
    assert capability["active_model"] == "rapidocr@3.10.0+actualweights"
    assert capability["runtime"] == session.perception.scoreboard.runtime
    assert "PP-OCRv6_det_small.onnx via CPUExecutionProvider" in capability["reason"]
    assert "onnx-cuda" in capability["reason"]


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "1"])
def test_invalid_recognition_batch_rejected(value):
    with pytest.raises(ValueError, match="positive integer"):
        ScoreboardReader.load(30, rec_batch_num=value)


def test_explicit_recognition_batch_retains_weights_and_verifies_actual_runtime(monkeypatch, tmp_path):
    calls = fake_rapidocr(monkeypatch, tmp_path, ["CUDAExecutionProvider", "CPUExecutionProvider"])
    reader = ScoreboardReader.load(30, backend="onnx-cuda", rec_batch_num=1)
    assert calls == [{"EngineConfig.onnxruntime.use_cuda": True, "Rec.rec_batch_num": 1}]
    assert reader.runtime["requested_rec_batch_num"] == 1
    assert reader.runtime["actual_rec_batch_num"] == 1
    assert reader.ocr.text_rec.rec_batch_num == 1


def test_recognition_batch_not_honored_is_not_silently_accepted(monkeypatch, tmp_path):
    fake_rapidocr(monkeypatch, tmp_path, ["CUDAExecutionProvider"])
    original = sys.modules["rapidocr"].RapidOCR

    def ignored(*, params):
        result = original(params=params)
        result.text_rec.rec_batch_num = 6
        return result

    monkeypatch.setattr(sys.modules["rapidocr"], "RapidOCR", ignored)
    with pytest.raises(RuntimeError, match="did not honor explicit rec_batch_num"):
        ScoreboardReader.load(30, backend="onnx-cuda", rec_batch_num=1)


def test_pascal_vod_profile_changes_only_recognition_batch():
    from bai_engine.config import REPO_ROOT, load_profile

    directory = REPO_ROOT / "config" / "profiles"
    baseline = load_profile("gpu-rtx4000", directory).model_dump(mode="json", exclude={"name", "description"})
    candidate = load_profile("gpu-pascal-vod", directory).model_dump(mode="json", exclude={"name", "description"})
    assert "rec_batch_num" not in baseline["ocr"]["params"]
    baseline["ocr"]["params"]["rec_batch_num"] = 1
    assert candidate == baseline
