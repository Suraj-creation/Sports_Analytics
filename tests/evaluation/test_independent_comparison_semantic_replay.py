"""Synthetic fixtures exercise the independent comparison input guards, not accuracy."""

import hashlib
import json
import sqlite3

import msgpack
import pytest

from bai_engine.schema import Event, Provenance
from evaluation.tools import production_external_semantic_replay as replay


def save(path, value):
    path.write_text(json.dumps(value))


def refresh_export_receipt(run):
    names = ("preflight.json", "inference.json", "events-all.jsonl", "events-current.jsonl")
    text = "".join(f"{replay.sha(run / name)}  {name}\n" for name in names)
    # Labels and metric artifacts are intentionally inaccessible to replay.
    (run / "final-output.sha256").write_text(text + "a" * 64 + "  not-available-reference.json\n")


@pytest.fixture
def independent(tmp_path, monkeypatch):
    run = tmp_path / "completed"
    run.mkdir()
    sid = "TestIndependent"
    source = tmp_path / "source.mp4"
    source.write_bytes(b"source identity fixture; not decoded")
    source_sha = replay.sha(source)
    proxy = run / "runtime/media" / source_sha / "proxy.mp4"
    proxy.parent.mkdir(parents=True)
    proxy.write_bytes(b"proxy identity fixture")
    profile_path = run / "profiles/cpu-dev.yaml"
    profile_path.parent.mkdir()
    profile_path.write_text("device: cpu\n")
    profile = {"name": "cpu-dev"}
    media = {"width": 16, "height": 8, "n_frames": 3, "fps_num": 30, "fps_den": 1}
    commit = "b" * 40
    preflight = {
        "sha": commit,
        "source": str(source),
        "source_sha256": source_sha,
        "annotation_input": False,
        "profile": profile,
        "profile_sha256": replay.sha(profile_path),
    }
    models = {"shuttle": "fixture-model"}
    runtimes = {"shuttle": {"actual_backend": "fixture-cpu"}}
    info = {
        **preflight,
        "status": "analysed",
        "analysed_frames": 3,
        "frontier_frame": 2,
        "media": media,
        "proxy_sha256": replay.sha(proxy),
        "effective_profile": profile,
        "event_counts": {"calibration": 1},
        "perception_models": models,
        "perception_runtimes": runtimes,
    }
    session = {
        "session_id": sid,
        "status": "analysed",
        "media": media,
        "source": {"kind": "upload", "sha256": source_sha, "uri": str(source)},
        "profile": "cpu-dev",
        "frontier_frame": 2,
        "analysed_frames": 3,
    }
    for name, document in (("preflight", preflight), ("inference", info), ("session", session)):
        save(run / (name + ".json"), document)
    database = run / "runtime/sessions.sqlite"
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE sessions (session_id TEXT, body TEXT)")
        db.execute("INSERT INTO sessions VALUES (?,?)", (sid, json.dumps(session)))
    event = Event(
        session_id=sid,
        type="calibration",
        frame_start=0,
        frame_end=0,
        pts_us=0,
        provenance=Provenance(model="fixture-model"),
        payload={},
    )
    for name in ("events-all.jsonl", "events-current.jsonl"):
        (run / name).write_text(event.model_dump_json() + "\n")
    refresh_export_receipt(run)
    (run / "code-pin.txt").write_text(commit + "\n" + commit + "\n")
    (run / "worktree-status.txt").write_text("?? evaluation/annotations/\n")
    recorded_code = {"sports/badminton/src/fixture.py": hashlib.sha256(b"fixture").hexdigest()}
    monkeypatch.setattr(replay, "committed_core_source_hashes", lambda _: recorded_code)
    cache = run / "runtime/sessions" / sid / "perception"
    cache.mkdir(parents=True)
    wire = {
        "v": 26,
        "start": 0,
        "end": 2,
        "models": models,
        "ci": {"frame_size": [16, 8], "fps": 30.0, "profile": profile, "loaded_models": models, "runtimes": runtimes},
        "frames": [{"f": index} for index in range(3)],
    }
    packet = cache / "seg_00000.msgpack"
    packet.write_bytes(msgpack.packb(wire))
    return run, sid, source, packet, info, session, wire


def test_independent_completed_run_binds_actual_layout_and_cache_without_label_access(independent):
    run, sid, _, packet, info, _, _ = independent
    loaded = replay.load_finished_input(run, sid)
    assert loaded.layout == "completed-independent-annotation-comparison"
    assert loaded.events_path == run / "events-all.jsonl"
    assert loaded.cache_directory == packet.parent
    assert loaded.expected_caches == {packet.name: replay.sha(packet)}
    assert loaded.profile == info["effective_profile"]
    assert loaded.media["n_frames"] == 3
    assert "after completion" in loaded.cache_digest_scope
    assert not (run / "run.json").exists()


@pytest.mark.parametrize(
    "change,reason",
    [
        ("incomplete", "frontier"),
        ("annotation_input", "frontier"),
        ("source", "source bytes"),
        ("proxy", "proxy bytes"),
        ("export", "export bytes"),
        ("session", "saved completed session"),
        ("profile", "effective profile"),
        ("code", "not clean/pinned"),
        ("gap", "chronology"),
        ("wrong_runtime", "identity mismatch"),
        ("missing_packet", "full frontier"),
    ],
)
def test_independent_comparison_input_guards(independent, change, reason):
    run, sid, source, packet, info, session, wire = independent
    if change == "incomplete":
        info["frontier_frame"] = 0
        save(run / "inference.json", info)
    elif change == "annotation_input":
        info["annotation_input"] = True
        save(run / "inference.json", info)
    elif change == "source":
        source.write_bytes(b"changed source")
    elif change == "proxy":
        (run / "runtime/media" / info["source_sha256"] / "proxy.mp4").write_bytes(b"changed proxy")
    elif change == "export":
        (run / "events-all.jsonl").write_text("")
    elif change == "session":
        session["players"] = [{"player_id": "different"}]
        save(run / "session.json", session)
    elif change == "profile":
        (run / "profiles/cpu-dev.yaml").write_text("device: gpu\n")
    elif change == "code":
        (run / "worktree-status.txt").write_text(" M sports/badminton/src/core.py\n")
    elif change == "gap":
        wire["frames"][1]["f"] = 2
        packet.write_bytes(msgpack.packb(wire))
    elif change == "wrong_runtime":
        wire["ci"]["runtimes"] = {}
        packet.write_bytes(msgpack.packb(wire))
    elif change == "missing_packet":
        packet.unlink()
    with pytest.raises(ValueError, match=reason):
        replay.load_finished_input(run, sid)


def test_recorded_commit_must_be_full_hex():
    with pytest.raises(ValueError, match="full recorded Git commit"):
        replay.committed_core_source_hashes("main")


def resolved_motion_case():
    names = (
        "sports/badminton/src/bai_badminton/events/contact.py",
        "sports/badminton/src/bai_badminton/components.py",
    )
    old = {name: "old" for name in names}
    new = {name: "new" for name in names}
    manifest = {
        "schema": "controlled-semantic-source-intervention:v1",
        "source_report_sha256": "report",
        "baseline_proof_sha256": "proof",
        "executed_source_sha256": dict(new),
        "changes": {name: {"recorded": old[name], "current": new[name]} for name in names},
        "hypothesis": "Reject unresolved image motion before peak competition.",
        "contact_provider_override": {
            "implementation": "contact-resolved-motion-v1",
            "params": {"observation_cell_px": 2.5},
        },
    }
    proof = {
        "schema": replay.REPLAY_SCHEMA,
        "baseline_parity": True,
        "geometry_bracket": False,
        "contact_motion_reliability": False,
        "source_report_sha256": "report",
        "executed_source_sha256": dict(old),
        "harness_source_sha256": {"replay.py": "fixture"},
    }
    return (
        manifest,
        proof,
        {"report_sha": "report", "proof_sha": "proof", "current_sources": new, "recorded_sources": old},
    )


def test_resolved_motion_arm_requires_explicit_two_file_provider_delta():
    manifest, proof, args = resolved_motion_case()
    assert replay.require_source_intervention(manifest, proof, **args) == manifest["changes"]


@pytest.mark.parametrize(
    "override",
    [
        {"implementation": "arbitrary", "params": {"observation_cell_px": 2.5}},
        {"implementation": "contact-resolved-motion-v1", "params": {"observation_cell_px": 0}},
        {"implementation": "contact-resolved-motion-v1", "params": {"observation_cell_px": float("inf")}},
        {"implementation": "contact-resolved-motion-v1", "params": {"observation_cell_px": True}},
        {"implementation": "contact-resolved-motion-v1", "params": {"observation_cell_px": 2.5, "p_min": 0.2}},
    ],
)
def test_resolved_motion_arm_cannot_change_unapproved_settings(override):
    manifest, proof, args = resolved_motion_case()
    manifest["contact_provider_override"] = override
    with pytest.raises(ValueError, match="exact two-file delta"):
        replay.require_source_intervention(manifest, proof, **args)


def test_resolved_motion_arm_cannot_modify_rally_policy():
    manifest, proof, args = resolved_motion_case()
    manifest["rally_evidence_options"] = {"use_short_exchange_evidence": True}
    with pytest.raises(ValueError, match="exact two-file delta"):
        replay.require_source_intervention(manifest, proof, **args)


def test_resolved_motion_arm_cannot_modify_additional_core_source():
    manifest, proof, args = resolved_motion_case()
    name = "engine/src/extra.py"
    args["current_sources"][name] = "extra"
    manifest["executed_source_sha256"][name] = "extra"
    manifest["changes"][name] = {"recorded": None, "current": "extra"}
    with pytest.raises(ValueError, match="exact two-file delta"):
        replay.require_source_intervention(manifest, proof, **args)


def test_resolved_motion_trace_artifacts_are_bound_by_manifest(tmp_path):
    for name in (*replay.REPLAY_OUTPUT_ARTIFACTS, "contact_guard_trace.jsonl", "guard_execution_trace.jsonl"):
        (tmp_path / name).write_text("fixture trace-only bytes\n")
    hashes = replay.replay_output_hashes(tmp_path, trace=False, guard_trace=True)
    manifest = {"contact_guard_trace": True, "output_artifact_sha256": hashes}
    replay.verify_replay_output_artifacts(tmp_path, manifest)
    (tmp_path / "contact_guard_trace.jsonl").write_text("changed eligibility evidence\n")
    with pytest.raises(ValueError, match="artifact bytes"):
        replay.verify_replay_output_artifacts(tmp_path, manifest)
