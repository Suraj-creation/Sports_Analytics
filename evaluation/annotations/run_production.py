"""Run the existing application VOD runner in an isolated fresh store.

No annotation or reference paths are accepted. CPU-dev is an existing
application profile, not a numerical substitute for the CUDA profile.
"""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def digest(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(p, data):
    p.write_text(json.dumps(data, indent=2, default=str, allow_nan=False) + "\n")


def core_source_hashes():
    """Pin actual worktree bytes, including an uncommitted tuning candidate."""
    paths = [ROOT / "models/manifest.yaml"]
    for root in (ROOT / "engine/src", ROOT / "sports/badminton/src"):
        paths.extend(root.rglob("*.py"))
    return {path.relative_to(ROOT).as_posix(): digest(path) for path in sorted(paths)}


def execution_pins(video, profile_name):
    if Path(profile_name).name != profile_name:
        raise ValueError("profile must be a configured profile name")
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("Git is required to record the tested revision")
    return {
        "sha": subprocess.check_output([git, "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),  # noqa: S603
        "branch": subprocess.check_output([git, "branch", "--show-current"], cwd=ROOT, text=True).strip(),  # noqa: S603
        "source_sha256": digest(video),
        "profile_name": profile_name,
        "profile_sha256": digest(ROOT / "config/profiles" / f"{profile_name}.yaml"),
        "core_source_sha256": core_source_hashes(),
        "runner_sha256": digest(Path(__file__)),
    }


def run(video, output, model_source, profile_name):
    import cv2
    import onnxruntime
    import torch

    from bai_badminton import plugin as badminton_module
    from bai_engine.bus import LocalBus
    from bai_engine.config import Settings, load_profile
    from bai_engine.runtime import runner as runner_module
    from bai_engine.runtime.registry import ModelRegistry
    from bai_engine.runtime.runner import SessionRunner
    from bai_engine.schema import Session, SessionStatus, Source, SourceKind
    from bai_engine.store import SessionRepository
    from bai_engine.trace import trace_session, trace_span

    video = video.resolve(strict=True)
    output = output.resolve(strict=True)
    pins = execution_pins(video, profile_name)
    request = output / "tuning-request.json"
    if request.is_file():
        prepared = json.loads(request.read_text())
        for key, expected in pins.items():
            if prepared.get(key) != expected:
                raise ValueError(f"prepared tuning run no longer matches actual {key}")
    models = output / "models"
    models.mkdir(exist_ok=False)
    shutil.copyfile(ROOT / "models/manifest.yaml", models / "manifest.yaml")
    profile_path = ROOT / "config/profiles" / (profile_name + ".yaml")
    profiles = output / "profiles"
    profiles.mkdir()
    shutil.copyfile(profile_path, profiles / profile_path.name)
    profile = load_profile(profile_name, profiles)
    choices = [
        getattr(profile, k, None)
        for k in (
            "shuttle",
            "shuttle_live",
            "shuttle_second_opinion",
            "player_detector",
            "player_reid",
            "pose",
            "racket",
            "stroke",
            "contact",
            "ocr",
        )
    ]
    choices.extend(profile.components.values())
    cache = models / "cache"
    cache.mkdir()
    shutil.copyfile(model_source / "cache/lock.json", cache / "lock.json")
    registry = ModelRegistry(models)
    model_receipts = {}
    for choice in choices:
        if choice is None or choice.model in ("none",) or choice.model not in registry.specs:
            continue
        spec = registry.get(choice.model)
        if spec.format in ("builtin", "package"):
            continue
        dest = registry._artifact_path(spec)
        orig = model_source / "cache" / dest.relative_to(cache)
        if not orig.is_file():
            raise RuntimeError(f"Cannot run requested profile: cached artifact missing {orig}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(orig, dest)
        model_receipts[choice.model] = {"sha256": digest(dest), "bytes": dest.stat().st_size}
    sha = pins["source_sha256"]
    torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", "8")))
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    repo = SessionRepository(output / "runtime")
    sid = "Test1IndependentComparison"
    repo.save(
        Session(
            session_id=sid,
            title="Isolated Test 1 current pipeline",
            source=Source(kind=SourceKind.UPLOAD, uri=str(video), original_name=video.name, sha256=sha),
            profile=profile_name,
        )
    )
    settings = Settings(
        _env_file=None,
        data_dir=output / "runtime",
        models_dir=models,
        profiles_dir=profiles,
        profile=profile_name,
        proxy_height=720,
        trace_dir=output / "trace",
        engine_mode="embedded",
        redis_url=None,
        opencv_threads=1,
    )
    runner = SessionRunner(sid, repo, LocalBus(), settings, registry)
    fingerprint = {
        **pins,
        "source": str(video),
        "profile": profile.model_dump(mode="json"),
        "sources": {"runner": str(runner_module.__file__), "badminton": str(badminton_module.__file__)},
        "artifact_receipts": model_receipts,
        "python": sys.version,
        "torch": torch.__version__,
        "opencv": cv2.__version__,
        "onnxruntime": onnxruntime.__version__,
        "torch_threads": torch.get_num_threads(),
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "platform": platform.platform(),
        "annotation_input": False,
        "registry_before": registry.status(),
        "start_unix": time.time(),
    }
    save(output / "preflight.json", fingerprint)
    try:
        with trace_session(settings.trace_dir, sid, sha):
            with trace_span("media_preparation"):
                runner._ensure_media()
            with trace_span("analysis"):
                runner._analyse()
        if runner._transcode_thread is not None:
            runner._transcode_thread.join()
        if core_source_hashes() != fingerprint["core_source_sha256"]:
            raise RuntimeError("production source changed during tuning inference")
        if digest(profile_path) != fingerprint["profile_sha256"]:
            raise RuntimeError("profile changed during tuning inference")
        if digest(Path(__file__)) != fingerprint["runner_sha256"]:
            raise RuntimeError("runner changed during tuning inference")
        state = repo.get(sid)
        live = repo.events(sid).query()
        all_events = repo.events(sid).query(live_only=False)
        with (output / "events-all.jsonl").open("x") as f:
            for e in all_events:
                f.write(e.model_dump_json() + "\n")
        with (output / "events-current.jsonl").open("x") as f:
            for e in live:
                f.write(e.model_dump_json() + "\n")
        save(output / "session.json", state.model_dump(mode="json"))
        sport = runner.sport
        receipt = {
            **fingerprint,
            "status": state.status.value,
            "elapsed_seconds": time.time() - fingerprint["start_unix"],
            "event_counts": dict(Counter(e.type for e in live)),
            "media": state.media.model_dump(mode="json"),
            "frontier_frame": state.frontier_frame,
            "analysed_frames": state.analysed_frames,
            "degraded": sport.degraded(),
            "pipeline": sport.describe_pipeline(),
            "perception_models": sport.perception.models,
            "perception_runtimes": sport.perception.runtimes,
            "effective_profile": sport.perception.profile.model_dump(mode="json"),
            "registry_after": registry.status(),
            "public_state": sport.public_state(),
            "analytics": sport.analytics(),
            "proxy_sha256": digest(repo.media_paths(sha).proxy),
        }
        save(output / "inference.json", receipt)
        if state.status is not SessionStatus.ANALYSED:
            raise RuntimeError(state.status_detail)
        print("COMPLETE", receipt["event_counts"], flush=True)
    finally:
        if runner.sport is not None:
            runner.sport.close()
        repo.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--video", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--profile", default="cpu-dev")
    a = p.parse_args()
    run(a.video, a.output, a.models.resolve(strict=True), a.profile)
