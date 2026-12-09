"""Session runner and engine service.

One :class:`SessionRunner` thread per active session:

1. **Ingest** — (YouTube download) → probe/validate → plan → start the proxy/HLS transcode on a
   worker thread.  The session becomes ``ready_to_play`` as soon as the first HLS segment exists.
2. **Warm start** — sample keyframes across the *source* (cheap keyframe seeks) to seed the
   shuttle background model and propose a court calibration before the first chunk.
3. **Progressive analysis** — the *main cursor* walks HLS segments in order (decode → perceive →
   cache → temporal engine → tracks/events/status published).  When the viewer seeks far ahead of
   the analysis frontier, a *preview cursor* perceives segments around the playhead (overlays
   appear immediately); their perception is cached so the main cursor reuses it. A sport with
   private sequential matcher state opts out of both cache reads and seek-ahead perception.
4. **Commands** (calibrate, correct, …) are applied between chunks on the runner thread, so the
   temporal engine is never touched concurrently.

:class:`EngineService` owns the runners and consumes commands from the bus — the same code runs
embedded in the API process (development) or as the dedicated GPU engine container.
"""

from __future__ import annotations

import contextlib
import queue
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from fractions import Fraction
from inspect import getattr_static
from pathlib import Path
from typing import Any, cast

import av
import cv2
import numpy as np

from bai_engine.bus import Bus, topic
from bai_engine.config import Profile, Settings, load_profile
from bai_engine.decode import DecodedChunk, Frame, SegmentDecoder, SourceFrameSample
from bai_engine.media import MediaError, Tools, hls_status, plan_proxy, probe, transcode, validate
from bai_engine.media.ffmpeg import FFmpegJob
from bai_engine.media.proxy import ProxyPlan, build_sprite, media_writer_lock
from bai_engine.obs import ANALYSIS_RATE, DEGRADED, EVENTS_TOTAL, FRONTIER_LEAD, QUEUE_DEPTH, get_logger
from bai_engine.runtime.registry import ModelRegistry
from bai_engine.schema import (
    Event,
    EventStatus,
    MediaInfo,
    Session,
    SessionStatus,
    SourceKind,
    TrackObject,
    samples_to_table,
)
from bai_engine.sources import YouTubeSource, parse_youtube_url
from bai_engine.sport import SourceAwareSeed, SportSession, get_plugin
from bai_engine.store import SessionRepository
from bai_engine.trace import trace_frames, trace_session, trace_span
from bai_engine.wire import encode_tracks

log = get_logger(__name__)
#: session.meta key holding human events to re-apply after a re-analysis
CARRY_KEY = "carried_human"


class _SessionGoneError(KeyError):
    """The session was deleted while its runner was active."""


@dataclass
class _Shared:
    playhead: int = 0
    playing: bool = False
    stop: threading.Event = field(default_factory=threading.Event)
    commands: queue.Queue[dict[str, Any]] = field(default_factory=queue.Queue)


class SessionRunner(threading.Thread):
    #: a finished runner stays resident this long without commands (corrections, calibration)
    RESIDENT_IDLE_S = 30 * 60

    def __init__(
        self,
        session_id: str,
        repo: SessionRepository,
        bus: Bus,
        settings: Settings,
        registry: ModelRegistry,
        attach: bool = False,
    ) -> None:
        super().__init__(name=f"session-{session_id[-6:]}", daemon=True)
        self.session_id = session_id
        self.attach = attach
        self.repo = repo
        self.bus = bus
        self.settings = settings
        self.registry = registry
        self.shared = _Shared()
        self.tools = Tools.resolve(settings.ffmpeg, settings.ffprobe)
        self.sport: SportSession | None = None
        self.plan: ProxyPlan | None = None
        self._transcode_thread: threading.Thread | None = None
        self._transcode_job: FFmpegJob | None = None
        self._transcode_error: str | None = None
        self._rate_t0 = time.perf_counter()
        self._rate_frames = 0
        self.main_k = 0
        self._reused_session_id: str | None = None

    # ================================================================== helpers
    @property
    def session(self) -> Session:
        s = self.repo.get(self.session_id)
        if s is None:
            raise _SessionGoneError(self.session_id)
        return s

    def _status(self, status: SessionStatus | None = None, detail: str | None = None, **extra: Any) -> None:
        if status is not None:
            self.repo.set_status(self.session_id, status, detail)
        s = self.session
        meta = dict(s.meta)
        if self.sport is not None:
            meta["degraded"] = self.sport.degraded()
            capabilities = getattr(self.sport, "capabilities", None)
            if callable(capabilities):
                meta["capabilities"] = capabilities()
            if meta != s.meta:
                self.repo.update(self.session_id, meta=meta)
        n = s.media.n_frames if s.media else 0
        msg = {
            "type": "status",
            "generation": str(s.meta.get("analysis_generation") or ""),
            "status": s.status.value,
            "detail": s.status_detail,
            "n_frames": n,
            "frontier_frame": s.frontier_frame,
            "analysed_frames": s.analysed_frames,
            "analysis_revision": int(meta.get("analysis_revision", 0)),
            "degraded": meta.get("degraded", []),
            "capabilities": meta.get("capabilities", {}),
            "playhead": self.shared.playhead,
            **extra,
        }
        self.bus.publish(topic(self.session_id, "status"), msg)

    @property
    def analysis_revision(self) -> int:
        return int(self.session.meta.get("analysis_revision", 0))

    def _emit_events(self, events: list[Event]) -> None:
        for e in events:
            EVENTS_TOTAL.labels(type=e.type, status=e.status.value).inc()
        self.bus.publish(
            topic(self.session_id, "events"),
            {
                "type": "events",
                "analysis_revision": self.analysis_revision,
                "generation": str(self.session.meta.get("analysis_generation") or ""),
                "events": [e.model_dump(mode="json") for e in events],
            },
        )

    def command(self, cmd: dict[str, Any]) -> None:
        if cmd.get("cmd") == "playhead":
            self.shared.playhead = max(0, int(cmd.get("frame", 0)))
            self.shared.playing = bool(cmd.get("playing", False))
        else:
            self.shared.commands.put(cmd)

    def stop(self) -> None:
        self.shared.stop.set()
        job = getattr(self, "_transcode_job", None)
        if job is not None:
            job.cancel()

    def _run_media_job(self, job: FFmpegJob) -> None:
        """Register each child encoder, including sprites, with this runner's stop."""
        self._transcode_job = job
        if self.shared.stop.is_set():
            job.cancel()
        job.run()

    # ================================================================== ingest
    def _ensure_media(self) -> None:
        s = self.session
        # Only attempt the fast-exit path when we already have a valid SHA-256
        # (YouTube sessions start with sha256=None until the video is downloaded).
        if s.source.sha256 and len(s.source.sha256) == 64:
            mp = self.repo.media_paths(s.source.sha256)
            saved_status = hls_status(mp)
            if s.media is not None and saved_status.ended and saved_status.segments > 0:
                self.plan = ProxyPlan(
                    fps=s.media.fps,
                    height=s.media.height,
                    frames_per_segment=int(s.meta["frames_per_segment"]),
                    encoder="existing",
                    audio=s.media.has_audio,
                )
                return
        self._status(SessionStatus.INGESTING, "Preparing video")
        src = Path(s.source.uri)
        if s.source.kind is SourceKind.YOUTUBE and not src.exists():
            yt = YouTubeSource(
                parse_youtube_url(s.source.uri),
                max_height=self.settings.youtube_max_height,
                max_bytes=self.settings.max_upload_bytes,
                max_duration_s=self.settings.max_duration_s,
            )
            stored = yt.download(
                self.repo.data_dir / "media",
                on_progress=lambda f: self._status(None, None, ingest_progress=round(f * 0.5, 3)),
            )
            self.repo.update(
                self.session_id,
                source=s.source.model_copy(
                    update={"uri": str(stored.path), "sha256": stored.sha256, "original_name": stored.original_name}
                ),
                title=s.title if s.title != "YouTube video" else (stored.original_name or s.title),
            )
            s = self.session
            previous = self.repo.reuse_downloaded_source(s)
            if previous is not None:
                self._reused_session_id = previous.session_id
                self._status()
                log.info("session.reused_source", session=self.session_id, saved_session=previous.session_id)
                return
            src = stored.path
            mp = self.repo.media_paths(stored.sha256)
        else:
            # Uploaded file — sha256 was set at upload time, always valid here
            mp = self.repo.media_paths(s.source.sha256)
        pr = probe(src, self.tools, self.settings.ffprobe_timeout_s)
        validate(pr, self.settings.max_duration_s)
        plan = plan_proxy(pr, self.tools, max_height=self.settings.proxy_height, prefer_gpu=True)
        self.plan = plan
        n_est = int(pr.duration_s * float(plan.fps))
        display_width, display_height = pr.display_size
        width = round(display_width * plan.height / display_height / 2) * 2
        media = MediaInfo(
            fps_num=plan.fps.numerator,
            fps_den=plan.fps.denominator,
            n_frames=n_est,
            width=width,
            height=plan.height,
            duration_us=int(pr.duration_s * 1e6),
            has_audio=pr.has_audio,
            source_width=pr.width,
            source_height=pr.height,
            source_codec=pr.codec,
            source_fps=str(pr.fps),
            variable_frame_rate=pr.variable_frame_rate,
        )
        self.repo.update(
            self.session_id,
            media=media,
            meta={
                **s.meta,
                "frames_per_segment": plan.frames_per_segment,
                "encoder": plan.encoder,
                "source_rotation": pr.rotation,
                "source_video_stream_index": pr.video_stream_index,
            },
        )
        mp.root.mkdir(parents=True, exist_ok=True)

        def run() -> None:
            try:
                with media_writer_lock(mp, self.shared.stop):
                    # Another session may have prepared these bytes while this
                    # worker waited. Never launch a second encoder over them.
                    if not hls_status(mp).ended:
                        job = transcode(
                            str(src),
                            mp,
                            plan,
                            self.tools,
                            pr.duration_s,
                            on_progress=lambda f: self.bus.publish(
                                topic(self.session_id, "status"),
                                {"type": "ingest", "progress": round(f, 3)},
                            ),
                        )
                        self._run_media_job(job)
                    if self.shared.stop.is_set():
                        return
                    st = hls_status(mp)
                    # A successful child exit is not a completion certificate.
                    # Without a playable segment the first-ready wait would
                    # otherwise never finish; without ENDLIST analysis could
                    # wait forever for another segment after the writer exits.
                    if st.segments == 0 or not st.ended:
                        raise MediaError("Proxy preparation did not produce a complete HLS playlist")
                    n = sum(round(d * float(plan.fps)) for d in st.durations)
                    cur = self.session
                    if cur.media is not None and n > 0:
                        self.repo.update(self.session_id, media=cur.media.model_copy(update={"n_frames": n}))
                    if not mp.sprite_meta.exists():
                        with contextlib.suppress(MediaError):
                            build_sprite(mp.proxy, mp, self.tools, pr.duration_s, run_job=self._run_media_job)
            except Exception as e:
                if self.shared.stop.is_set():
                    return
                self._transcode_error = str(e)
                log.error("transcode.failed", session=self.session_id, error=str(e))

        self._transcode_thread = threading.Thread(target=run, name=f"transcode-{self.session_id[-6:]}", daemon=True)
        self._transcode_thread.start()
        # wait for the first playable segment
        while hls_status(mp).segments == 0:
            if self._transcode_error:
                raise MediaError(self._transcode_error)
            if self.shared.stop.wait(0.2):
                return
        self._status(SessionStatus.READY_TO_PLAY, "Video ready — analysis starting")

    # ================================================================== warm start
    def _sample_keyframes(self, n: int = 24) -> list[np.ndarray]:
        return [sample.image for sample in self._sample_source_frames(n)]

    def _sample_source_frames(self, n: int = 24) -> list[SourceFrameSample]:
        s = self.session
        assert s.media is not None
        out: list[SourceFrameSample] = []
        try:
            rotation = s.meta.get("source_rotation")
            stream_index = s.meta.get("source_video_stream_index")
            if rotation is None or stream_index is None:
                source_info = probe(Path(s.source.uri), self.tools, self.settings.ffprobe_timeout_s)
                rotation = source_info.rotation if rotation is None else rotation
                stream_index = source_info.video_stream_index
            with av.open(s.source.uri) as c:
                st = next((stream for stream in c.streams.video if stream.index == stream_index), None)
                if st is None:
                    raise MediaError("validated source video stream is unavailable")
                dur = (st.duration * st.time_base) if st.duration else Fraction(s.media.duration_us, 1_000_000)
                for i in range(n):
                    t = float(dur) * (i + 0.5) / n
                    target = (st.start_time or 0) + int(t / st.time_base)
                    c.seek(target, stream=st, any_frame=False)
                    for fr in c.decode(st):
                        if fr.pts is not None and fr.pts < target:
                            continue
                        img = fr.to_ndarray(format="bgr24")
                        if rotation in (90, 180, 270):
                            img = np.ascontiguousarray(np.rot90(img, int(rotation) // 90))
                        # bgr24 decoding yields uint8; rotation and resize preserve its dtype.
                        image = cast(
                            Frame, cv2.resize(img, (s.media.width, s.media.height), interpolation=cv2.INTER_AREA)
                        )
                        time_base = fr.time_base or st.time_base
                        source_clock = Fraction(time_base.numerator, time_base.denominator)
                        out.append(SourceFrameSample(image, i, st.index, fr.pts, source_clock))
                        break
        except (av.FFmpegError, OSError, MediaError) as e:
            log.warning("keyframes.failed", error=str(e))
        return out

    def _seed_sport(self) -> None:
        assert self.sport is not None
        # An optional port must be explicitly supplied, not synthesized by a
        # generic proxy's __getattr__. Legacy plugins still accept pixels only.
        if getattr_static(self.sport, "seed_from_source", None) is not None and callable(
            getattr(self.sport, "seed_from_source", None)
        ):
            cast(SourceAwareSeed, self.sport).seed_from_source(self._sample_source_frames())
        else:
            self.sport.seed(self._sample_keyframes())

    # ================================================================== analysis loop
    def _cache_path(self, k: int) -> Path:
        d = self.repo.paths(self.session_id).root / "perception"
        d.mkdir(parents=True, exist_ok=True)
        return d / f"seg_{k:05d}.msgpack"

    @property
    def _requires_sequential_perception(self) -> bool:
        # Optional plugin capability; existing stateless plugins retain previews
        # and cache reuse. A persisted result cannot restore private matcher state.
        return getattr(self.sport, "requires_sequential_perception", False) is True

    def _segment_bounds(self, perception: Any, k: int, *, require_full: bool = False) -> tuple[int, int]:
        """Validate the plugin's inclusive canonical interval before it can mutate semantics.

        The host supports both record objects and mapping-based plugin results;
        it never interprets the domain payload. A final segment may be shorter.
        """
        assert self.plan is not None
        if isinstance(perception, Mapping):
            start, end = perception.get("start"), perception.get("end")
        else:
            start, end = getattr(perception, "start", None), getattr(perception, "end", None)
        expected_start = k * self.plan.frames_per_segment
        planned_end = expected_start + self.plan.frames_per_segment - 1
        if (
            type(start) is not int or type(end) is not int
            or start != expected_start or not start <= end <= planned_end
            or (require_full and end != planned_end)
        ):
            raise ValueError(f"Perception chunk has invalid frame bounds for segment {k}: {start!r}, {end!r}")
        return start, end

    def _perceive(self, dec: SegmentDecoder, k: int, *, require_full: bool = False) -> Any:
        assert self.sport is not None
        cp = self._cache_path(k)
        if not self._requires_sequential_perception and cp.exists():
            try:
                cached = self.sport.decode_perception(cp.read_bytes())
                self._segment_bounds(cached, k, require_full=require_full)
                return cached
            except ValueError as e:  # stale (made against another calibration reference) or unreadable
                log.info("perception.cache_stale", segment=k, reason=str(e))
        with trace_span("decode", segment=k) as details:
            chunk: DecodedChunk = dec.decode_segment(k)
            decoded_bounds = self._segment_bounds(chunk, k, require_full=require_full)
            details.update(
                frame_start=chunk.start, frame_end=chunk.end, frames=len(chunk.frames),
                shape=list(chunk.frames[0].shape) if chunk.frames else None,
            )
        with trace_frames(chunk.start, chunk.end), trace_span("perception", cache_reused=False) as details:
            p = self.sport.perceive(chunk)
            if self._segment_bounds(p, k, require_full=require_full) != decoded_bounds:
                raise ValueError(f"Perception chunk does not cover decoded segment {k}")
            details.update(output_type=type(p).__name__, models=getattr(p, "models", {}))
        # Stateful results are still useful diagnostics, but never substitute
        # for processing every preceding frame with the same live matcher.
        tmp = cp.with_suffix(".tmp")
        with trace_frames(chunk.start, chunk.end), trace_span("perception_persistence") as details:
            encoded = self.sport.encode_perception(p)
            tmp.write_bytes(encoded)
            tmp.replace(cp)
            details["bytes"] = len(encoded)
        return p

    def _publish_tracks(self, samples: list[Any], start: int, end: int, write: bool = True) -> None:
        with trace_frames(start, end), trace_span("track_persistence_and_transport", samples=len(samples), write=write):
            self._publish_tracks_impl(samples, start, end, write)

    def _publish_tracks_impl(self, samples: list[Any], start: int, end: int, write: bool = True) -> None:
        if not samples:
            return
        if write:
            ts = self.repo.tracks(self.session_id)
            for obj in (TrackObject.SHUTTLE, TrackObject.PLAYER, TrackObject.CAMERA, TrackObject.RACKET):
                part = [x for x in samples if x.obj is obj and start <= x.frame_idx <= end]
                if part:
                    ts.write_chunk(obj, start, end, samples_to_table(part))
        self.bus.publish(
            topic(self.session_id, "tracks"),
            {
                "type": "tracks",
                "analysis_revision": self.analysis_revision,
                "generation": str(self.session.meta.get("analysis_generation") or ""),
                "from": start,
                "to": end,
                "bin": encode_tracks(samples, start, end),
            },
        )

    def _drain_commands(self) -> None:
        assert self.sport is not None
        while True:
            try:
                cmd = self.shared.commands.get_nowait()
            except queue.Empty:
                return
            reply_to = cmd.get("reply_to")
            try:
                result = self.sport.handle(cmd)
            except Exception as e:
                log.warning("command.failed", cmd=cmd.get("cmd"), error=str(e))
                result = {"ok": False, "error": str(e)}
            if reply_to:
                self.bus.publish(reply_to, {"type": "reply", "cmd": cmd.get("cmd"), "result": result})
            self.bus.publish(
                topic(self.session_id, "state"),
                {
                    "type": "state",
                    "analysis_revision": self.analysis_revision,
                    "generation": str(self.session.meta.get("analysis_generation") or ""),
                    "state": self.sport.public_state(),
                    "analytics": self.sport.analytics(),
                },
            )

    def run(self) -> None:
        with trace_session(getattr(self.settings, "trace_dir", None), self.session_id, self.session.source.sha256):
            self._run_session()

    def _run_session(self) -> None:
        try:
            with trace_span("media_preparation"):
                self._ensure_media()
            if self._reused_session_id is not None:
                return
            if self.shared.stop.is_set():
                return
            if self.attach:
                self._attach()
            else:
                with trace_span("analysis"):
                    self._analyse()
            self._resident()
        except _SessionGoneError:
            log.info("session.gone", session=self.session_id)
        except Exception as e:  # a runner failure must never kill the service
            if self.shared.stop.is_set():
                log.info("session.stopped", session=self.session_id, error=str(e))
                return
            log.exception("session.failed", session=self.session_id)
            with contextlib.suppress(Exception):
                self._status(SessionStatus.FAILED, f"Analysis failed: {e}")
        finally:
            # A joined runner is the service's deletion/reanalysis fence. It must
            # include the media writer, not just the temporal-analysis thread.
            stop_requested = self.shared.stop.is_set()
            # Fence jobs that have not yet registered (including sprite work),
            # and cancel a job even if its media thread already failed.
            self.stop()
            worker = getattr(self, "_transcode_thread", None)
            if worker is not None:
                worker.join()
            if stop_requested:
                with contextlib.suppress(_SessionGoneError):
                    if self.session.status not in (SessionStatus.ANALYSED, SessionStatus.FAILED):
                        self._status(SessionStatus.FAILED, "Processing stopped. Retry to restart analysis.")
            # Models remain available through resident command handling and are
            # released when this runner exits, including stop and failure paths.
            try:
                close = getattr(self.sport, "close", None)
                if callable(close):
                    close()
            except Exception as exc:
                log.warning("session.close_failed", session=self.session_id, error=str(exc))

    def _analyse(self) -> None:
        s = self.session
        assert s.media is not None and self.plan is not None
        profile: Profile = load_profile(s.profile, self.settings.profiles_dir)
        with trace_span("component_initialization", profile=profile.name):
            self.sport = self._create_sport()
        for d in self.sport.degraded():
            DEGRADED.labels(reason=d["stage"]).inc()
        with trace_span("warm_start"):
            self._seed_sport()
        mp = self.repo.media_paths(s.source.sha256 or "")
        dec = SegmentDecoder(mp, self.plan.frames_per_segment)
        F = self.plan.frames_per_segment
        fps = float(self.plan.fps)
        lead_segs = max(1, int(profile.lead_buffer_s * fps / F))
        self._status(SessionStatus.ANALYSING, "Analysing", lead_buffer_s=profile.lead_buffer_s)
        k = 0
        last_bounds: tuple[int, int] | None = None
        while not self.shared.stop.is_set():
            self._drain_commands()
            st = hls_status(mp)
            QUEUE_DEPTH.labels(session=self.session_id).set(max(0, st.segments - k))
            if k >= st.segments:
                if st.ended or self._transcode_error:
                    break
                self.shared.stop.wait(0.15)
                continue
            # Seek previews mutate perception state. Sequential plugins must
            # advance only the main cursor, including when old caches exist.
            play_k = self.shared.playhead // F
            if not self._requires_sequential_perception and play_k > k + lead_segs + 2:
                for pk in range(play_k, min(play_k + 2, st.segments)):
                    if not self._cache_path(pk).exists():
                        p = self._perceive(dec, pk, require_full=pk < st.segments - 1)
                        start, end = self._segment_bounds(p, pk, require_full=pk < st.segments - 1)
                        self._publish_tracks(self.sport.tracks_from_perception(p), start, end, write=True)
                        break
            p = self._perceive(dec, k, require_full=k < st.segments - 1)
            start, end = self._segment_bounds(p, k, require_full=k < st.segments - 1)
            if last_bounds is not None and start != last_bounds[1] + 1:
                raise ValueError(f"Non-contiguous canonical frame interval at segment {k}")
            with trace_frames(start, end), trace_span("temporal_ingest"):
                self.sport.ingest(p)
            self._publish_tracks(self.sport.drain_tracks(), start, end)
            last_bounds = start, end
            k += 1
            self.main_k = k
            self._progress(end, fps)
        if not self.shared.stop.is_set():
            if last_bounds is None:
                raise MediaError(self._transcode_error or "No canonical frames were available for analysis")
            self.sport.flush()
            self._publish_tracks(self.sport.drain_tracks(), *last_bounds)
            self._apply_carried()
            self.bus.publish(
                topic(self.session_id, "state"),
                {
                    "type": "state",
                    "analysis_revision": self.analysis_revision,
                    "generation": str(self.session.meta.get("analysis_generation") or ""),
                    "state": self.sport.public_state(),
                    "analytics": self.sport.analytics(),
                },
            )
            if self._transcode_error:
                self._status(SessionStatus.FAILED, f"Video processing failed: {self._transcode_error}")
            else:
                self._status(SessionStatus.ANALYSED, "Analysis complete")

    def _create_sport(self) -> SportSession:
        s = self.session
        profile: Profile = load_profile(s.profile, self.settings.profiles_dir)
        store = self.repo.events(self.session_id)
        sport = get_plugin(s.sport).create_session(s, store, profile, self.registry, self._emit_events)
        attach = getattr(sport, "attach_frames", None)
        if attach is not None:  # lets a calibration name its reference frame (camera tracking)
            attach(self._decode_frame, self.repo.paths(self.session_id).root)
        return sport

    def _decode_frame(self, frame_idx: int) -> Any:
        """One frame of the analysis proxy (what perception sees), by absolute index."""
        assert self.plan is not None
        mp = self.repo.media_paths(self.session.source.sha256 or "")
        return SegmentDecoder(mp, self.plan.frames_per_segment).decode_frame(frame_idx)

    def _attach(self) -> None:
        """Re-attach to a finished analysis: rebuild the sport session's state from the log so
        commands work — nothing is perceived or re-emitted."""
        self.sport = self._create_sport()
        restore = getattr(self.sport, "restore", None)
        n = restore(self.session.frontier_frame) if restore else 0
        log.info("session.attached", session=self.session_id, rallies=n)
        self.bus.publish(
            topic(self.session_id, "state"),
            {
                "type": "state",
                "analysis_revision": self.analysis_revision,
                "generation": str(self.session.meta.get("analysis_generation") or ""),
                "state": self.sport.public_state(),
                "analytics": self.sport.analytics(),
            },
        )
        self._status(SessionStatus.ANALYSED, "Analysis complete")

    def _resident(self) -> None:
        """Stay available for commands after analysis; exit after RESIDENT_IDLE_S without any
        (a later command re-attaches)."""
        if self.sport is None:
            return
        idle_since = time.monotonic()
        while not self.shared.stop.is_set():
            if not self.shared.commands.empty():
                self._drain_commands()
                idle_since = time.monotonic()
            elif time.monotonic() - idle_since > self.RESIDENT_IDLE_S:
                log.info("session.idle_exit", session=self.session_id)
                return
            self.shared.stop.wait(0.1)

    def _apply_carried(self) -> None:
        """Re-apply human corrections carried across a re-analysis (see EngineService)."""
        s = self.session
        raw = s.meta.get(CARRY_KEY)
        if not raw:
            return
        carry = getattr(self.sport, "carry_over", None)
        if carry is not None:
            n = carry([Event.model_validate(x) for x in raw])
            log.info("session.carried_over", session=self.session_id, events=len(raw), applied=n)
        self.repo.update(self.session_id, meta={k: v for k, v in s.meta.items() if k != CARRY_KEY})

    def _progress(self, frontier: int, fps: float) -> None:
        self._rate_frames += 1
        now = time.perf_counter()
        frames_done = frontier + 1
        elapsed = max(1e-6, now - self._rate_t0)
        rate_x = frames_done / fps / elapsed
        ANALYSIS_RATE.labels(session=self.session_id).set(rate_x)
        lead_ms = (frontier - self.shared.playhead) / fps * 1000
        FRONTIER_LEAD.labels(session=self.session_id).set(lead_ms)
        self.repo.update(self.session_id, frontier_frame=frontier, analysed_frames=frames_done)
        assert self.sport is not None
        self._status(None, None, rate_x=round(rate_x, 2), lead_ms=round(lead_ms), semantic_frame=frontier)
        if self._rate_frames % 4 == 0:
            self.bus.publish(
                topic(self.session_id, "state"),
                {
                    "type": "state",
                    "analysis_revision": self.analysis_revision,
                    "generation": str(self.session.meta.get("analysis_generation") or ""),
                    "state": self.sport.public_state(),
                    "analytics": self.sport.analytics(),
                },
            )


class EngineService:
    """Owns session runners; consumes engine commands from the bus."""

    def __init__(self, repo: SessionRepository, bus: Bus, settings: Settings) -> None:
        self.repo = repo
        self.bus = bus
        self.settings = settings
        self.registry = ModelRegistry(settings.models_dir)
        self.runners: dict[str, SessionRunner] = {}
        self._reanalysing: set[str] = set()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="engine-commands", daemon=True)

    def start(self) -> None:
        cv2.setNumThreads(self.settings.opencv_threads)
        interrupted = self.repo.mark_interrupted()
        if interrupted:
            log.info("engine.interrupted_sessions", count=interrupted)
        self._thread.start()
        log.info("engine.started", profile=self.settings.profile)

    def shutdown(self, timeout: float = 15.0) -> None:
        self._stop.set()
        deadline = time.monotonic() + max(0.0, timeout)
        with self._lock:
            runners = list(self.runners.values())
        for r in runners:
            r.stop()
        # The API closes the repository and bus immediately after this fence.
        # A consumer still returning from next_command must not dispatch a late
        # start or access those resources after shutdown reports completion.
        if self._thread.ident is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout=max(0.0, deadline - time.monotonic()))
            if self._thread.is_alive():
                raise TimeoutError("The engine command consumer did not stop")
        for r in runners:
            r.join(timeout=max(0.0, deadline - time.monotonic()))
            if r.is_alive():
                raise TimeoutError("A session writer did not stop")

    def stop_session(self, session_id: str, timeout: float = 15.0) -> None:
        """Stop a session's runner and wait for it (used before deleting a session)."""
        with self._lock:
            r = self.runners.get(session_id)
            if r is not None:
                r.stop()
                r.join(timeout=timeout)
                if r.is_alive():
                    raise TimeoutError("The session writer did not stop")
                self.runners.pop(session_id, None)
                self._reanalysing.discard(session_id)

    def _loop(self) -> None:
        while not self._stop.is_set():
            cmd = self.bus.next_command(timeout=0.5)
            if self._stop.is_set():
                return
            if cmd is None:
                continue
            try:
                self.dispatch(cmd)
            except Exception:
                if cmd.get("cmd") == "reanalyse":
                    # Keep successful prior results available when a backup or
                    # writer-stop guard rejects an asynchronously accepted command.
                    sid = cmd.get("session_id")
                    with contextlib.suppress(Exception):
                        session = self.repo.get(sid) if isinstance(sid, str) else None
                        if session is not None:
                            detail = "Reanalysis could not start; existing results were preserved. Check server logs."
                            self.repo.update(session.session_id, status_detail=detail)
                            self.bus.publish(
                                topic(session.session_id, "status"),
                                {
                                    "type": "status",
                                    "status": session.status.value,
                                    "detail": detail,
                                    "n_frames": session.media.n_frames if session.media else 0,
                                    "frontier_frame": session.frontier_frame,
                                    "analysed_frames": session.analysed_frames,
                                    "analysis_revision": int(session.meta.get("analysis_revision", 0)),
                                    "degraded": session.meta.get("degraded", []),
                                    "capabilities": session.meta.get("capabilities", {}),
                                },
                            )
                # Formatting/log I/O must not delay rejection feedback to the UI.
                log.exception("engine.command_failed", cmd=cmd.get("cmd"))

    def dispatch(self, cmd: dict[str, Any]) -> None:
        sid = cmd.get("session_id")
        if not sid:
            return
        name = cmd.get("cmd")
        with self._lock:
            if self._stop.is_set():
                return
            runner = self.runners.get(sid)
            if name in ("start", "reanalyse"):
                session = self.repo.get(sid)
                if session is None:
                    return
                if name == "reanalyse" and sid in self._reanalysing:
                    if (
                        runner is not None
                        and runner.is_alive()
                        and session.status not in (SessionStatus.ANALYSED, SessionStatus.FAILED)
                    ):
                        log.info("reanalysis.coalesced", session=sid)
                        return
                    self._reanalysing.discard(sid)
                if runner is not None and runner.is_alive():
                    if name == "start":
                        return
                    runner.stop()
                    runner.join(timeout=30)
                    if runner.is_alive():
                        raise RuntimeError(
                            "The session writer did not stop; reanalysis was refused without resetting results"
                        )
                attach = False
                if name == "reanalyse":
                    self._reset_semantics(sid)
                    self.repo.set_status(sid, SessionStatus.ANALYSING, "Reanalysis requested; saved results backed up")
                    self._reanalysing.add(sid)
                else:
                    attach = self._prepare_start(sid)
                runner = SessionRunner(sid, self.repo, self.bus, self.settings, self.registry, attach=attach)
                self.runners[sid] = runner
                runner.start()
                return
            if name == "stop":
                if runner:
                    runner.stop()
                self._reanalysing.discard(sid)
                return
        if runner is None or not runner.is_alive():
            if name == "playhead":
                return
            # Commands re-attach to completed results; only an explicit retry rebuilds interrupted work.
            self.dispatch({"cmd": "start", "session_id": sid})
        # A start can be refused after shutdown begins or if the session was
        # deleted. Re-read ownership under the same lock as lifecycle changes.
        with self._lock:
            if self._stop.is_set():
                return
            runner = self.runners.get(sid)
            if runner is not None:
                runner.command(cmd)

    def _prepare_start(self, sid: str) -> bool:
        """Decide how a (re)started runner begins. Returns True to re-attach to a finished
        analysis. An interrupted analysis can't resume mid-log, so it restarts from a clean log
        while keeping human inputs. Stateless plugins can reuse compatible perception caches;
        sequential plugins may need fresh inference because caches cannot restore matcher state."""
        s = self.repo.get(sid)
        if s is None:
            return False
        # Empty detections are a valid completed result. Completion must not depend
        # on whether the model happened to emit an event.
        if s.status is SessionStatus.ANALYSED:
            return True
        if self.repo.events(sid).last_seq() == 0 and s.analysed_frames == 0:
            return False
        self._reset_semantics(sid)
        return False

    def _reset_semantics(self, sid: str) -> None:
        """Drop the event log and tracks (keeping the perception cache) for a full re-analysis.

        Human inputs survive: the latest manual calibration is re-appended to the new log, and
        human-verified events are carried in session meta and re-applied (matched by frames)
        when the new analysis finishes.
        """
        store = self.repo.events(sid)
        live = store.query()
        human = [e for e in live if e.status is EventStatus.HUMAN_VERIFIED]
        manual_cal = [e for e in live if e.type == "calibration" and e.payload.get("source") == "human"]
        s = self.repo.get(sid)
        meta = dict(s.meta) if s else {}

        def carry_key(event: dict[str, Any]) -> tuple[str, str | int]:
            # Session-wide policies are independent of the frame at which a
            # marker is drawn; each marker kind has one latest value.
            marker = event.get("payload", {}).get("marker") if event.get("type") == "match_phase" else None
            if marker in ("match_start", "reviewed_intervals"):
                return ("match_phase", marker)
            return (event["type"], event["frame_start"])

        # Stored sequence expresses edit order; event queries are ordered by
        # frame instead. Current-log edits supersede already-carried metadata.
        previous = sorted(meta.get(CARRY_KEY) or [], key=lambda item: item.get("seq") or 0)
        carried = {carry_key(d): d for d in previous}
        for e in sorted(human, key=lambda event: event.seq or 0):
            data = e.model_dump(mode="json")
            carried[carry_key(data)] = data
        backup = self.repo.reset_analysis(sid)
        log.info("analysis.backed_up", session=sid, backup=str(backup))
        meta["analysis_revision"] = int(self.repo.get(sid).meta.get("analysis_revision", 0))
        meta.pop("degraded", None)
        meta.pop("capabilities", None)
        if manual_cal:
            c = manual_cal[-1]
            self.repo.events(sid).append(Event.model_validate(c.model_dump(exclude={"event_id", "seq", "supersedes"})))
        if carried:
            meta[CARRY_KEY] = list(carried.values())
        else:
            meta.pop(CARRY_KEY, None)
        meta["analysis_generation"] = self.repo.get(sid).meta["analysis_generation"]
        self.repo.update(sid, meta=meta)
        self.bus.publish(
            topic(sid, "status"),
            {
                "type": "analysis_reset",
                "session_id": sid,
                "generation": meta["analysis_generation"],
                "analysis_revision": meta["analysis_revision"],
                "calibration": manual_cal[-1].payload if manual_cal else None,
            },
        )
