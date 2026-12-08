"""Streaming rally segmentation.

States: ``IDLE → IN_PLAY → ENDING → (CLOSED, mergeable) → IDLE``.  Thresholds follow the
validated legacy ``detect_rallies.py`` (start: 3 consecutive observed frames moving > 3 px/frame;
end: 10 consecutive unobserved frames or ≥7 of the last 10 observed frames slower than 3 px/frame;
15-frame look-ahead cancels a false end; rallies < 2 s are dropped; gaps ≤ 0.75 s are merged).

Two upgrades over the legacy detector:

* **contact-driven start** — a detected contact while IDLE starts an exchange at that contact;
  the separate classifier checks service evidence rather than assuming it is a serve;
* **replay/cut suppression** — a discontinuity closes the visible exchange without declaring a
  sporting outcome, and clears motion history before the next scene can start another exchange.

The FSM is fed one frame at a time and is fully deterministic; it never needs to look back
further than its own buffers, and look-ahead is expressed as delayed confirmation.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import StrEnum
from math import isfinite


class RallyState(StrEnum):
    IDLE = "idle"
    IN_PLAY = "in_play"
    ENDING = "ending"
    CLOSED = "closed"  # ended, waiting out the merge window before finalising


@dataclass(frozen=True)
class RallyParams:
    fps: float
    start_speed: float = 3.0  # px/frame
    start_visible: int = 3
    end_gap: int = 10  # invisible frames
    stationary_window: int = 10
    stationary_count: int = 7
    stationary_speed: float = 3.0
    end_lookahead: int = 15
    min_duration_s: float = 2.0
    merge_gap_s: float = 0.75
    resume_speed: float = 6.0

    def __post_init__(self) -> None:
        if isinstance(self.fps, bool) or not isfinite(self.fps) or self.fps <= 0:
            raise ValueError("rally FPS must be positive and finite")
        for name in ("start_visible", "end_gap"):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if type(self.end_lookahead) is not int or self.end_lookahead < 0:
            raise ValueError("end_lookahead must be a nonnegative integer")
        for name in ("start_speed", "stationary_speed", "resume_speed", "min_duration_s", "merge_gap_s"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
        if type(self.stationary_window) is not int or self.stationary_window < 1:
            raise ValueError("stationary_window must be a positive integer")
        if type(self.stationary_count) is not int or not 1 <= self.stationary_count <= self.stationary_window:
            raise ValueError("stationary_count must fit the stationary window")

    @property
    def min_frames(self) -> int:
        return int(round(self.min_duration_s * self.fps))

    @property
    def merge_frames(self) -> int:
        return int(round(self.merge_gap_s * self.fps))


@dataclass(frozen=True)
class RallySegment:
    start: int
    end: int
    serve_frame: int | None  # legacy name: first contact anchor, not verified service
    reason: str  # why it ended: gap | stationary | cut | flush

    @property
    def length(self) -> int:
        return self.end - self.start + 1


@dataclass
class RallyUpdate:
    """Output of one FSM step."""

    started: int | None = None  # provisional rally start (frame)
    cancelled_start: int | None = None  # a provisional start that turned out to be noise / too short
    finalized: RallySegment | None = None
    # Preserve an actual rejected interval for diagnosis; None means no prior
    # interval exists (e.g. a boundary at the start frame), never a zero-length rally.
    cancelled_segment: RallySegment | None = None


@dataclass
class RallyFSM:
    params: RallyParams
    state: RallyState = RallyState.IDLE
    start: int | None = None
    serve: int | None = None
    tentative_end: int | None = None
    end_reason: str = ""
    closed: RallySegment | None = None
    _run_visible: int = 0
    _run_start: int | None = None
    _invisible: int = 0
    _recent: deque[tuple[bool, float]] = field(default_factory=lambda: deque(maxlen=10))
    _last_in_play_frame: int | None = None
    _last_contact_frame: int | None = None

    def __post_init__(self) -> None:
        self._recent = deque(self._recent, maxlen=self.params.stationary_window)

    def on_contact(self, frame: int) -> RallyUpdate:
        """A detected hit: start or keep an exchange alive, subject to merge time."""
        upd = RallyUpdate()
        if self.state is RallyState.IDLE:
            self._open(frame, upd)
            self.serve = frame
        elif self.state is RallyState.ENDING:
            self.state, self.tentative_end = RallyState.IN_PLAY, None
        elif self.state is RallyState.CLOSED and self.closed is not None:
            if frame - self.closed.end <= self.params.merge_frames:
                self._reopen(upd)
            else:
                self._finalize(upd)
                self._open(frame, upd)
        if self.serve is None and self.state is RallyState.IN_PLAY:
            self.serve = frame
        # An accepted new hit contradicts pre-contact rest. Terminal stationary
        # support must be rebuilt from observations after this contact, rather
        # than immediately undoing the resume with the old history.
        self._recent.clear()
        self._last_contact_frame = frame
        return upd

    def step(self, frame: int, visible: bool, speed: float, replay: bool = False) -> RallyUpdate:
        """Consume observed shuttle evidence from one temporal coordinate segment.

        ``visible`` means an independently observed shuttle location, not the
        availability of an interpolated position. ``speed`` must use compatible
        observed positions; NaN represents unavailable motion. Callers signal
        non-replay context changes with ``on_discontinuity`` before any current
        frame contact. Ordinary missing samples retain the gap/look-ahead policy.
        """
        if replay:
            return self.on_discontinuity(frame)
        p = self.params
        upd = RallyUpdate()
        self._recent.append((visible, speed))

        if visible:
            self._invisible = 0
            # Closing a stationary terminal must not weaken the existing
            # ENDING resume gate into the lower idle-start motion threshold.
            # A slow pickup can satisfy start motion without contradicting
            # the observed rest that closed this exchange.
            motion_threshold = (
                p.resume_speed
                if self.state is RallyState.CLOSED
                and self.closed is not None
                and self.closed.reason == "stationary"
                and (
                    frame - self.closed.end <= p.merge_frames
                    or (
                        self._run_visible > 0
                        and self._run_start is not None
                        and self._run_start - self.closed.end <= p.merge_frames
                    )
                )
                else p.start_speed
            )
            if speed > motion_threshold:
                if self._run_visible == 0:
                    self._run_start = frame
                self._run_visible += 1
            else:
                self._run_visible = 0
        else:
            self._invisible += 1
            self._run_visible = 0

        if self.state is RallyState.IDLE:
            if self._run_visible >= p.start_visible and self._run_start is not None:
                self._open(self._run_start, upd)
        elif self.state is RallyState.IN_PLAY:
            self._last_in_play_frame = frame
            if self._invisible >= p.end_gap:
                self._begin_end(frame - p.end_gap, "gap")
            elif self._stationary():
                self._begin_end(frame - p.stationary_window + 1, "stationary")
        elif self.state is RallyState.ENDING:
            assert self.tentative_end is not None
            if visible and speed > p.resume_speed:
                self.state, self.tentative_end = RallyState.IN_PLAY, None
            elif frame - self.tentative_end >= p.end_lookahead:
                self._close(self.tentative_end, self.end_reason, upd)
        elif self.state is RallyState.CLOSED:
            assert self.closed is not None
            recovery_started_in_time = (
                self._run_visible > 0
                and self._run_start is not None
                and self._run_start - self.closed.end <= p.merge_frames
            )
            if recovery_started_in_time and self._run_visible >= p.start_visible:
                self._reopen(upd)
            elif frame - self.closed.end > p.merge_frames and not recovery_started_in_time:
                self._finalize(upd)
                if self._run_visible >= p.start_visible and self._run_start is not None:
                    self._open(self._run_start, upd)
        if self.state is RallyState.IN_PLAY:
            if upd.started is not None:
                # A motion-started exchange must build its own terminal
                # history. Idle rest cannot immediately close the new rally.
                self._recent.clear()
                self._recent.append((visible, speed))
            # A motion-driven open/reopen or an ENDING resume consumes this
            # frame as in-play evidence too. Retain it if the next callback
            # is a cut; the previous active frontier predates the recovery.
            self._last_in_play_frame = frame
        return upd

    def on_discontinuity(self, frame: int) -> RallyUpdate:
        """Finish pre-boundary evidence and prevent history/merges across a cut.

        Call before handling contacts or observations at ``frame``. An open
        exchange ends no later than ``frame - 1`` (or its earlier tentative end)
        with reason ``cut``. An already closed exchange retains its existing
        end/reason. Minimum-duration cancellation still applies. A new scene
        requires its own contact or observed-motion evidence to start again.
        """
        upd = RallyUpdate()
        if self.state in (RallyState.IN_PLAY, RallyState.ENDING):
            assert self.start is not None
            if self.start >= frame:
                # No sample in this exchange precedes the boundary. In
                # particular, never emit a segment containing replay evidence.
                upd.cancelled_start = self.start
            else:
                last = self._last_in_play_frame if self._last_in_play_frame is not None else frame - 1
                end = min(frame - 1, last)
                if self.tentative_end is not None:
                    end = min(end, self.tentative_end)
                self._close(end, "cut", upd)
        if self.state is RallyState.CLOSED:
            self._finalize(upd)
        self.state, self.start, self.serve, self.tentative_end = RallyState.IDLE, None, None, None
        self.closed, self.end_reason = None, ""
        self._recent.clear()
        self._run_visible, self._run_start, self._invisible = 0, None, 0
        self._last_in_play_frame, self._last_contact_frame = None, None
        return upd

    def flush(self, frame: int) -> RallyUpdate:
        """End of stream: close and finalise any open rally."""
        upd = RallyUpdate()
        if self.state in (RallyState.IN_PLAY, RallyState.ENDING):
            end = self.tentative_end if self.tentative_end is not None else frame
            self._close(end, "flush", upd)
        if self.state is RallyState.CLOSED:
            self._finalize(upd)
        return upd

    # ------------------------------------------------------------------ internals
    def _stationary(self) -> bool:
        p = self.params
        vis = [s for v, s in self._recent if v]
        return (
            len(self._recent) == p.stationary_window
            and sum(1 for s in vis if s < p.stationary_speed) >= p.stationary_count
        )

    def _open(self, start: int, upd: RallyUpdate) -> None:
        self.state, self.start, self.serve, self.tentative_end = RallyState.IN_PLAY, start, None, None
        self._recent.clear()
        self._last_contact_frame = None
        self._last_in_play_frame = start
        upd.started = start

    def _begin_end(self, tentative: int, reason: str) -> None:
        self.state, self.tentative_end, self.end_reason = (
            RallyState.ENDING,
            max(tentative, self.start or 0, self._last_contact_frame or 0),
            reason,
        )

    def _close(self, end: int, reason: str, upd: RallyUpdate) -> None:
        assert self.start is not None
        self.closed = RallySegment(self.start, max(end, self.start), self.serve, reason)
        self.state = RallyState.CLOSED

    def _reopen(self, upd: RallyUpdate) -> None:
        assert self.closed is not None
        self.start, self.serve = self.closed.start, self.closed.serve_frame
        self.closed, self.state, self.tentative_end = None, RallyState.IN_PLAY, None

    def _finalize(self, upd: RallyUpdate) -> None:
        seg = self.closed
        self.closed, self.state, self.start, self.serve = None, RallyState.IDLE, None, None
        self._last_contact_frame = None
        if seg is None:
            return
        if seg.length < self.params.min_frames:
            upd.cancelled_start = seg.start
            upd.cancelled_segment = seg
        else:
            upd.finalized = seg


def segment_offline(
    frames: list[int],
    visible: list[bool],
    speed: list[float],
    params: RallyParams,
    contacts: set[int] | None = None,
    replay: list[bool] | None = None,
) -> list[RallySegment]:
    """Run the FSM over full arrays, admitting no contacts from known replays."""
    fsm = RallyFSM(params)
    out: list[RallySegment] = []
    contacts = contacts or set()
    for k, f in enumerate(frames):
        is_replay = replay[k] if replay is not None else False
        # The discontinuity must win over a replay contact. Calling
        # on_contact first can reopen a retained gap or erase its true end.
        if not is_replay and f in contacts:
            u = fsm.on_contact(f)
            if u.finalized:
                out.append(u.finalized)
        u = fsm.step(f, visible[k], speed[k], is_replay)
        if u.finalized:
            out.append(u.finalized)
    u = fsm.flush(frames[-1] if frames else 0)
    if u.finalized:
        out.append(u.finalized)
    return out
