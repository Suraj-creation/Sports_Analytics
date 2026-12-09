"""The plugin with court-line calibration, end to end on a synthetic broadcast.

A video cuts between the main camera (wide, then panning and zooming), a close-up (no court) and a side
camera.  Without any click: the court is calibrated from sampled frames, every frame gets its view
(main / alt / none) and camera, only the main camera's frames are analysed, the court is drawn in every
view that shows it, the scene timeline is recorded, and all of it survives the cache and a restart."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest
from test_court_lines import err

from bai_badminton.court import REFERENCE_POINTS
from bai_badminton.plugin import BadmintonSession, StaleCacheError
from bai_badminton.testing.court_render import MAIN, SIDE, Camera, noise_frame, render
from bai_engine.config import Profile
from bai_engine.decode import DecodedChunk
from bai_engine.runtime.registry import ModelRegistry
from bai_engine.schema import MediaInfo, Session, Source, SourceKind, TrackObject
from bai_engine.store import EventStore

REPO_ROOT = Path(__file__).resolve().parents[3]
W, H = 1280, 720
N = 160
PROFILE = Profile.model_validate(
    {
        "name": "t",
        "shuttle": {"model": "none", "backend": "none"},
        "player_detector": {"model": "none", "backend": "none"},
        "pose": {"model": "none", "backend": "none"},
        "stroke": {"model": "none", "backend": "none"},
    }
)


def camera_at(k: int) -> Camera | None:
    """The shot list: main (still, then a pan + zoom) · close-up · side camera · main again."""
    if k < 40:
        return MAIN
    if k < 70:
        u = k - 40
        return Camera(MAIN.centre, (0.06 * u, 0.08 * u, 0.0), MAIN.f * (1 + 0.02 * u))
    if k < 90:
        return None
    if k < 120:
        return SIDE
    return MAIN


_cache: dict[int, np.ndarray] = {}


def frame(k: int) -> np.ndarray:
    if k not in _cache:
        cam = camera_at(k)
        _cache[k] = noise_frame(k) if cam is None else render(cam, players=[(0.3, -4.0), (-0.8, 4.2)])
    return _cache[k]


def make_session(tmp_path: Path) -> tuple[BadmintonSession, EventStore]:
    media = MediaInfo(fps_num=25, fps_den=1, n_frames=N, width=W, height=H, duration_us=int(N / 25 * 1e6))
    sess = Session(
        title="t",
        source=Source(kind=SourceKind.UPLOAD, uri="x.mp4", original_name="x.mp4", sha256="0" * 64),
        media=media,
    )
    store = EventStore(tmp_path / "e.sqlite", sess.session_id)
    return open_session(sess, store, tmp_path), store


def open_session(sess: Session, store: EventStore, tmp_path: Path) -> BadmintonSession:
    s = BadmintonSession(sess, store, PROFILE, ModelRegistry(REPO_ROOT / "models"), lambda evs: None)
    s.attach_frames(frame, tmp_path / "session")
    return s


def chunk(a: int, b: int) -> DecodedChunk:
    return DecodedChunk(start=a, frames=[frame(k) for k in range(a, b)])


@pytest.fixture(scope="module")
def keyframes() -> list[np.ndarray]:
    return [frame(k) for k in (5, 20, 35, 80, 100, 110, 130, 150)]


def test_the_court_is_calibrated_without_a_click(tmp_path: Path, keyframes: list[np.ndarray]) -> None:
    s, store = make_session(tmp_path)
    s.seed(keyframes)
    cal = store.query(types=["calibration"])[-1]
    p = cal.payload
    assert p["mode"] == "lines" and p["method"] == "court_lines_v1" and p["validity"] == "per_frame"
    assert p["quality"]["precision"] > 0.8 and p["camera"]["centre_m"][1] < -15  # behind the near baseline
    assert p["coverage"] == pytest.approx(7 / 8)  # the close-up has no court
    assert p["selected_court_samples"] == [0, 1, 2, 6, 7]
    assert p["selected_court_coverage"] == pytest.approx(.625)
    assert err(np.asarray(p["H"]), MAIN.H) < 2.0  # the main camera (seen most), not the side camera
    assert p["net_top"] is not None and cal.confidence is not None and cal.confidence > 0.8
    assert s.perception.mode == "lines"


@pytest.mark.parametrize("contested", [False, True])
def test_fixed_camera_requires_repeatable_court_ownership(tmp_path: Path, monkeypatch, contested: bool) -> None:
    from dataclasses import replace

    from bai_badminton import plugin

    frames = [render(MAIN, players=[(x, -4)]) for x in (-1.0, 0.0, 1.0, 2.0)]
    target = plugin.detect_court(frames[0])
    assert target is not None
    neighbour_h = target.H @ np.array([[1, 0, -6.7], [0, 1, 0], [0, 0, 1]], dtype=float)
    neighbour = replace(target, H=neighbour_h, pose=plugin.camera_pose(neighbour_h, (W, H)), support=2 * target.support)
    raw_fits = (neighbour, neighbour if contested else target, target, target)
    observations = {id(image): fit for image, fit in zip(frames, raw_fits, strict=True)}
    monkeypatch.setattr(plugin, "detect_court", lambda image: observations[id(image)])
    session, store = make_session(tmp_path)

    session.seed(frames)

    calibrations = store.query(types=["calibration"])
    if contested:
        assert not calibrations
        assert session.calibration is None
    else:
        payload = calibrations[-1].payload
        np.testing.assert_array_equal(payload["H"], target.H)
        assert payload["selected_court_samples"] == [0, 1, 2, 3]
        assert payload["selected_court_coverage"] == 1.0
        assert payload["coverage"] == 1.0


def test_fixed_camera_rejects_a_lock_without_distinct_verification(tmp_path: Path, monkeypatch) -> None:
    from bai_badminton import plugin

    frames = [render(MAIN, players=[(x, -4)]) for x in (-1.0, 0.0, 1.0)]
    frames.insert(1, frames[0].copy())
    target = plugin.detect_court(frames[0])
    assert target is not None
    monkeypatch.setattr(plugin, "detect_court", lambda _: target)
    monkeypatch.setattr(
        plugin, "verify_locked_court", lambda image, _h: target if np.array_equal(image, frames[0]) else None
    )
    session, store = make_session(tmp_path)

    session.seed(frames)

    assert not store.query(types=["calibration"])
    assert session.calibration is None


def test_source_warm_start_records_the_selected_observation(tmp_path: Path, keyframes: list[np.ndarray]) -> None:
    from fractions import Fraction
    from hashlib import sha256

    from bai_engine.decode import SourceFrameSample

    s, store = make_session(tmp_path)
    samples = [
        SourceFrameSample(image, i * 2, 2, 1001 * i, Fraction(1, 30000))
        for i, image in enumerate([frame(80), *keyframes])
    ]

    s.seed_from_source(samples)

    payload = store.query(types=["calibration"])[-1].payload
    observation = payload["source_reference"]
    selected = next(sample for sample in samples if sample.seek_index == observation["seek_index"])
    assert selected.seek_index > 0
    assert observation == {
        "schema_version": 1,
        "media_sha256": s.session.source.sha256,
        "seek_index": selected.seek_index,
        "stream_index": 2,
        "pts": selected.pts,
        "time_base": [1, 30000],
        "bgr24_sha256": sha256(selected.image.tobytes()).hexdigest(),
    }
    assert payload["ref_frame"] is None
    assert err(np.asarray(payload["H"]), MAIN.H) < 2.0


def test_every_frame_gets_its_view_and_only_the_main_camera_is_analysed(
    tmp_path: Path, keyframes: list[np.ndarray]
) -> None:
    s, store = make_session(tmp_path)
    s.seed(keyframes)
    frames = []
    for a in range(0, N, 40):
        p = s.perceive(chunk(a, a + 40))
        assert p.cam_ref == s.perception.ref_id
        s.ingest(p)
        frames += p.frames
    s.flush()
    H_ref = np.asarray(store.query(types=["calibration"])[-1].payload["H"])
    for k, fp in enumerate(frames):
        cam = camera_at(k)
        if cam is None:
            assert fp.view == "none" and fp.cam is None and fp.replay, k
            continue
        expected = "alt" if cam is SIDE else "main"
        assert fp.view == expected, (k, fp.view)
        assert fp.replay is (expected != "main")
        assert fp.cam is not None
        # the drawn court (pose · reference calibration) lands on the court in every view that shows it
        assert err(fp.cam @ H_ref, cam.H, symmetric=cam is SIDE) < 5.0, k
    assert {fp.head for fp in frames if fp.view == "main"} == {0}
    assert {fp.head for fp in frames if fp.view == "alt"} == {1}
    scenes = store.query(types=["scene"])
    assert [e.payload["view"] for e in scenes] == ["main", "none", "alt", "main"]
    assert all(e.payload["analysed"] == (e.payload["view"] == "main") for e in scenes)


def test_camera_rows_carry_the_camera_and_the_fit_quality(tmp_path: Path, keyframes: list[np.ndarray]) -> None:
    s, _ = make_session(tmp_path)
    s.seed(keyframes)
    s.perceive(chunk(0, 80))
    p = s.perceive(chunk(80, 130))
    rows = [t for t in s.tracks_from_perception(p) if t.obj is TrackObject.CAMERA]
    assert len(rows) == 50
    by_frame = {t.frame_idx: t for t in rows}
    assert by_frame[85].track_id == -1 and not by_frame[85].visible
    assert by_frame[110].track_id == 1 and by_frame[110].visible and by_frame[110].conf > 0.6
    assert by_frame[125].track_id == 0


def test_scene_survives_the_perception_cache(tmp_path: Path, keyframes: list[np.ndarray]) -> None:
    s, _ = make_session(tmp_path)
    s.seed(keyframes)
    p = s.perceive(chunk(80, 120))
    q = s.decode_perception(s.encode_perception(p), diagnostic=True)
    assert [(f.view, f.head, f.court_q) for f in q.frames] == [(f.view, f.head, f.court_q) for f in p.frames]
    assert all((a.cam is None) == (b.cam is None) for a, b in zip(p.frames, q.frames, strict=True))


def test_court_line_tracking_resumes_after_a_restart_without_the_reference_image(
    tmp_path: Path, keyframes: list[np.ndarray]
) -> None:
    s, store = make_session(tmp_path)
    s.seed(keyframes)
    ref = s.perception.ref_id
    sess = s.session
    del s
    again = open_session(sess, store, tmp_path)
    assert again.perception.mode == "lines" and again.perception.ref_id == ref and again.engine._cam_ref == ref
    p = again.perceive(chunk(120, 150))
    assert all(fp.view == "main" and fp.cam is not None for fp in p.frames)


def _clicks(offset: np.ndarray | float) -> dict[str, list[float]]:
    names = ("far_left", "far_right", "near_right", "near_left")
    corners = np.array([REFERENCE_POINTS[n] for n in names])
    img = cv2.perspectiveTransform(corners.reshape(-1, 1, 2), MAIN.H).reshape(-1, 2) + offset
    return dict(zip(names, img.tolist(), strict=True))


def test_a_clicked_calibration_is_refined_onto_the_painted_lines(tmp_path: Path) -> None:
    s, store = make_session(tmp_path)
    clicks = _clicks(np.random.default_rng(1).normal(0, 3, (4, 2)))
    reply = s.handle({"cmd": "calibrate", "points": clicks, "frame": 10})
    assert reply["ok"] and reply["mode"] == "lines" and reply["adjusted_px"] is not None
    p = store.query(types=["calibration"])[-1].payload
    assert p["source"] == "human" and p["method"] == "human+court_lines_v1"
    assert err(np.asarray(p["H"]), MAIN.H) < 2.0  # better than the clicks


@pytest.mark.parametrize("source", ["human", "auto"])
def test_a_calibration_from_before_court_lines_is_upgraded_on_reanalysis(
    tmp_path: Path, keyframes: list[np.ndarray], source: str
) -> None:
    """An analysis log from the old pipeline: one homography, no mode. Re-analysing must not keep a fixed court
    (the overlay slid off the court and was drawn on close-ups): a hand-placed calibration is refined onto the
    lines of its frame, an automatic one is replaced by court-line detection."""
    from bai_badminton.court import Homography

    s, store = make_session(tmp_path)
    shifted = np.array([[1, 0, 4.0], [0, 1, -3.0], [0, 0, 1]]) @ MAIN.H  # clicked a few px off
    s.engine.set_calibration(0, Homography(shifted, 1.0, 4), source=source, ref_frame=10 if source == "human" else None)
    assert "mode" not in store.query(types=["calibration"])[-1].payload
    again = open_session(s.session, store, tmp_path)  # the runner of the re-analysis
    again.seed(keyframes)
    p = store.query(types=["calibration"])[-1].payload
    assert again.perception.mode == "lines" and p["mode"] == "lines"
    assert p["method"] == ("human+court_lines_v1" if source == "human" else "court_lines_v1")
    assert err(np.asarray(p["H"]), MAIN.H) < 2.0


def test_a_chunk_cached_against_another_calibration_is_stale(tmp_path: Path, keyframes: list[np.ndarray]) -> None:
    s, _ = make_session(tmp_path)
    s.seed(keyframes)
    old = s.encode_perception(s.perceive(chunk(0, 20)))
    s.handle({"cmd": "calibrate", "points": _clicks(1.5), "frame": 20})
    with pytest.raises(StaleCacheError):
        s.decode_perception(old, diagnostic=True)
