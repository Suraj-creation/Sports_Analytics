"""Badminton match engine — the sequential temporal layer of the platform.

Consumes perception chunks **in frame order** and appends canonical events to the session's
event store.  Everything here is deterministic given the perception input, so the whole
semantic pipeline can be replayed from recorded perception (golden tests, re-analysis after a
model upgrade, CPU development without weights).

Latency model (VOD): a frame is *finalised* once ``lookahead`` frames after it have been seen
(gap filling, contact scoring and rally-end confirmation need that context).  Points are
emitted after the rally end plus the OCR waiting window.  With the analysis frontier running
ahead of playback by the lead buffer, all of this is invisible to the viewer.

Event flow::

    contact (provisional) ─► stroke (at next contact / rally end) ─► contact confirmed
    rally_start (provisional) ─► rally_end ─► point (+ game_end / interval / side_switch /
    match_end) ─► highlight (if notable)
"""

from __future__ import annotations

from collections import Counter, deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import asdict, dataclass, field, replace
from hashlib import sha256
from json import dumps, loads
from threading import RLock
from typing import Any

import numpy as np

from bai_badminton.analytics.match import RallyRecord
from bai_badminton.components import (
    BASELINE_IMPLEMENTATIONS,
    DOMAIN_PORTS,
    ActivityInference,
    Analytics,
    AssociatedExitRallySegmentation,
    ContactEvidenceRallySegmentation,
    ContactInference,
    DomainContext,
    EvidenceRallySegmentation,
    ExchangeEvidenceRallySegmentation,
    IdentityInference,
    OutcomeInference,
    OutcomeInput,
    RallySegmentation,
    ScoreRules,
    register_domain_components,
)
from bai_badminton.court import Homography
from bai_badminton.events.activity import ActivityInterval, ActivityObservation, ActivityState
from bai_badminton.events.contact import (
    ATTRIBUTION_MIN_PROXIMITY,
    ATTRIBUTION_POLICY,
    CONTACT_MODEL,
    ContactCandidate,
    build_contact_evidence,
)
from bai_badminton.events.contact_evidence import (
    ContactEvidenceInputs,
    Reliability,
    assess_contact_evidence,
    assess_flight_endpoint,
)
from bai_badminton.events.exchange_evidence import ContactParticipantContext, ContactParticipantObservation
from bai_badminton.events.match_phase import (
    MatchPhaseTracker,
    Phase,
    PhaseDecision,
    PhaseParams,
    RallyEvidence,
    serve_formation,
)
from bai_badminton.events.rally_evidence import ObservationKind, RallyObservation
from bai_badminton.events.rally_fsm import RallySegment, RallyState
from bai_badminton.events.rally_motion import (
    image_exit_return_supported,
    observed_participant_motion,
    trajectory_continuation_supported,
)
from bai_badminton.events.rally_outcome import CourtImageGeometry, Outcome
from bai_badminton.events.scene import SceneSegment, SceneSegmenter
from bai_badminton.events.stroke import (
    RuleStrokeClassifier,
    StrokeClassifier,
    StrokeContext,
    StrokePrediction,
    assess_smash,
    jump_features,
    post_contact_motion,
)
from bai_badminton.identity_review import TRACKER_IDENTITY_EVIDENCE_TYPES
from bai_badminton.observations import PlayerSeries, WindowObs
from bai_badminton.ontology import get_ontology
from bai_badminton.participant_contact import (
    ParticipantSnapshot,
    has_target_court_provenance,
    participant_contact_evidence,
    participant_window,
)
from bai_badminton.participant_geometry import (
    GeometryBracketPolicy,
    ParticipantGeometryResult,
    estimate_participant_geometry,
)
from bai_badminton.participation import ParticipantTracker
from bai_badminton.perception.calibration_state import CalibrationState
from bai_badminton.perception.camera import project
from bai_badminton.perception.keypoints import KP
from bai_badminton.perception.shuttle_post import Track, process
from bai_badminton.perception_types import ChunkPerception, FramePerception, PersonObs, ScoreReading
from bai_badminton.racket_admission import POLICY as RACKET_ADMISSION_POLICY
from bai_badminton.racket_admission import admit_racket_candidates
from bai_badminton.rules import (
    PLAYERS,
    SCORE_REVIEW_EVENT_TYPES,
    MatchConfig,
    MatchState,
    RallyResult,
    Transition,
    other,
)
from bai_badminton.score_ocr import ScoreReconciler, ScoreTransitionRef
from bai_engine.components import ComponentRegistry
from bai_engine.schema import (
    Actors,
    ConfidenceBand,
    Event,
    EventStatus,
    Evidence,
    EvidenceKind,
    Provenance,
    StateSnapshot,
    TrackObject,
    TrackSample,
)
from bai_engine.store import EventStore
from bai_engine.timeline import Timeline
from bai_engine.trace import trace_frames, trace_span

EmitFn = Callable[[list[Event]], None]


@dataclass(frozen=True)
class EngineConfig:
    fps: float
    frame_width: int
    frame_height: int
    lookahead: int = 40  # frames of future context before a frame is final
    context_back: int = 45  # past frames re-processed with each window (spike/gap context)
    history: int = 1800  # frames retained in memory (rally outcome & jump windows)
    ocr_wait_s: float = 4.0
    score_reconciliation_s: float = 30.0  # bounded late scoreboard updates; 0 disables reconciliation
    highlight_min_score: float = 4.0
    checkpoint_every_s: float = 10.0
    match: MatchConfig = field(default_factory=MatchConfig)
    phase: PhaseParams = field(default_factory=PhaseParams)
    profile: str = "unknown"
    match_format_known: bool = True  # a rule placeholder is not a confirmed format
    participant_geometry_policy: GeometryBracketPolicy | None = None


_OPPONENT = {"P1": "P2", "P2": "P1"}
_SCORE_TRANSITION_POLICY = "unique_source_transition_v1"


def box_tuple(b: Any) -> tuple[float, float, float, float]:
    return float(b[0]), float(b[1]), float(b[2]), float(b[3])


def keypoint_rows(k: Any) -> tuple[tuple[float, float, float], ...] | None:
    """(x, y, score) rows as plain floats (track rows), or None."""
    return None if k is None else tuple((float(r[0]), float(r[1]), float(r[2])) for r in k)


def _usable_camera_pose(fp: FramePerception, *, allow_alternate: bool = False) -> Any:
    """Reject missing, stale, non-finite or singular camera transforms."""
    if fp.cam_lost or fp.cam is None or fp.scene == "none":
        return None
    if fp.calibration_state not in (None, CalibrationState.VALID) and not (allow_alternate and fp.scene == "alt"):
        return None
    try:
        cam = np.asarray(fp.cam, dtype=np.float64)
        if cam.shape != (3, 3) or not np.isfinite(cam).all() or np.linalg.cond(cam) >= 1e12:
            return None
    except (TypeError, ValueError, np.linalg.LinAlgError):
        return None
    return cam


def camera_sample(fp: FramePerception, *, context_id: str | None = None) -> TrackSample:
    """The per-frame CAMERA track row: pose (reference px → frame px; ``None``: no court in view), the physical
    camera that shot the frame (``track_id``: 0 = the main camera, -1 = none) and the court-line fit's
    precision (``conf``)."""
    cam = _usable_camera_pose(fp, allow_alternate=True)
    return TrackSample(
        frame_idx=fp.frame_idx,
        obj=TrackObject.CAMERA,
        context_id=context_id or f"{fp.shot_id}:{fp.content_epoch}",
        detector_observed=fp.detector_observed,
        visible=cam is not None,
        cam=tuple(float(v) for v in cam.ravel()) if cam is not None else None,
        track_id=(
            fp.head
            if fp.scene == "main" and fp.head is not None
            else (
                0
                if fp.scene == "main" and cam is not None
                else (fp.head if fp.scene == "alt" and fp.head not in (None, 0) else -1)
            )
        ),
        conf=float(fp.court_q) if fp.court_q is not None else 0.0,
    )


def _stabilise(p: PersonObs, Ginv: Any, homography: Homography | None = None) -> PersonObs:
    """Map image evidence to the reference view without moving its ground point.

    Reboxing a transformed rectangle changes its bottom-centre under rotation
    or projective registration. Project the original detector ground point
    separately before constructing the axis-aligned reference-view envelope.
    """
    x1, y1, x2, y2 = (float(v) for v in p.bbox)
    q = project(Ginv, [[x1, y1], [x2, y1], [x2, y2], [x1, y2]])
    court_xy = None
    if homography is not None:
        reference_feet = project(Ginv, [[(x1 + x2) / 2, y2]])
        cx, cy = homography.image_to_court(reference_feet)[0]
        court_xy = (float(cx), float(cy))
    kps = None
    if p.kps is not None:
        kps = np.array(p.kps, dtype=np.float64, copy=True)
        kps[:, :2] = project(Ginv, kps[:, :2])
    return PersonObs(
        track_id=p.track_id,
        bbox=np.array([q[:, 0].min(), q[:, 1].min(), q[:, 0].max(), q[:, 1].max()]),
        conf=p.conf,
        court_xy=court_xy,
        kps=kps,
        appearance=p.appearance,
        raw_track_id=p.raw_track_id,
        detector_matched=p.detector_matched,
        identity_method=p.identity_method,
        racket=p.racket.transformed(Ginv) if p.racket is not None else None,
        pose_frame_idx=p.pose_frame_idx,
        racket_frame_idx=p.racket_frame_idx,
    )


@dataclass
class _Calib:
    homography: Homography
    geometry: CourtImageGeometry


@dataclass
class _Contact:
    cand: ContactCandidate
    event: Event
    stroke_event: Event | None = None


@dataclass
class _PendingRally:
    seg: RallySegment
    contacts: list[_Contact]
    start_event: Event | None
    admission: dict[str, Any] | None = None


@dataclass
class _RallyEvents:
    """Events produced for one completed rally (needed to re-emit on corrections)."""

    rally_end: Event
    point: Event | None
    transitions: list[Event]
    record: RallyRecord
    geometry_winner: str | None
    outcome: str
    evidence: RallyEvidence = field(default_factory=RallyEvidence)
    observed_winner: str | None = None  # winner seen by OCR/geometry, whether or not the rally counted
    override: bool | None = None  # human official / not-official mark
    presence: dict[str, list[tuple[float, float]]] = field(default_factory=dict)
    decision_missing: bool = False  # historical winner without an accepted point requires review
    score_evidence_dirty: bool = False  # an automatic evidence revision must be durable even without a point change


class BadmintonMatchEngine:
    def __init__(
        self,
        session_id: str,
        cfg: EngineConfig,
        store: EventStore,
        emit: EmitFn | None = None,
        stroke_classifier: StrokeClassifier | None = None,
        player_names: dict[str, str | None] | None = None,
        *,
        contact_inference: ContactInference | None = None,
        activity_tracker: ActivityInference | None = None,
        rally_segmenter: RallySegmentation | None = None,
        outcome_inference: OutcomeInference | None = None,
        score_rules: ScoreRules | None = None,
        analytics: Analytics | None = None,
        identity_provider: IdentityInference | None = None,
        transactional_components: dict[str, Any] | None = None,
    ) -> None:
        self.session_id = session_id
        self.cfg = cfg
        self.store = store
        self._emit_cb = emit
        self._score_lock = RLock()
        self._score_transaction_depth = 0
        self.timeline = Timeline.from_rate(cfg.fps, 10**9)
        self.ont = get_ontology()
        supplied = {
            "identity": identity_provider,
            "contact": contact_inference,
            "stroke": stroke_classifier,
            "activity": activity_tracker,
            "rally": rally_segmenter,
            "outcome": outcome_inference,
            "scoring": score_rules,
            "analytics": analytics,
        }
        defaults = ComponentRegistry()
        register_domain_components(defaults)
        context = DomainContext(cfg.fps, cfg.frame_width, cfg.frame_height, cfg.match)
        self._owned_component_handles = {}
        selected = {}
        for kind, port in supplied.items():
            if port is None:
                handle = defaults.create(
                    kind,
                    BASELINE_IMPLEMENTATIONS[kind],
                    context=context,
                    configuration={},
                    match_format=cfg.match.discipline if cfg.match_format_known else "unknown",
                    context_identity={"session": session_id, "profile": cfg.profile},
                )
                self._owned_component_handles[kind] = handle
                port = handle.instance
            if not isinstance(port, DOMAIN_PORTS[kind]):
                raise TypeError(f"incompatible {kind} component interface")
            selected[kind] = port
        self.contact_inference = selected["contact"]
        self.stroke_clf = selected["stroke"]
        self.score_rules = selected["scoring"]
        self.outcome_inference = selected["outcome"]
        self.identity_provider = selected["identity"]
        self.identity = self.identity_provider.named_resolver()
        self.participants: ParticipantTracker | None = None
        self._participant_births: dict[str, str] = {}
        self._participant_shot_id: tuple[int, int] | None = None
        self._participant_last_coverage: int | None = None
        self._participant_reference_changed = False
        # A configured sport format and score-slot names do not identify a
        # physical athlete. Machine contacts remain anonymous; interval-scoped
        # identity and hitter reviews are separate accepted evidence.
        self._multi_person_identity_ambiguous = True
        self.activity = selected["activity"]
        self.doubles_teams = self.identity_provider.team_tracker()
        self._current_team_key: tuple[Any, ...] | None = None
        self._activity_positions: deque[tuple[int, dict[int, tuple[float, float]]]] = deque(
            maxlen=max(3, round(cfg.fps * 0.5))
        )
        self.fsm = selected["rally"]
        self.analytics = selected["analytics"]
        self._transactional_components = {
            "analytics": self.analytics,
            "activity": self.activity,
            "rally": self.fsm,
        }
        for kind, provider in (transactional_components or {}).items():
            if (
                kind not in selected
                or provider is not selected[kind]
                or not all(callable(getattr(provider, method, None)) for method in ("checkpoint", "restore"))
            ):
                raise ValueError("incompatible semantic checkpoint and restore dependency")
            self._transactional_components[kind] = provider
        self.ocr = ScoreReconciler(player_names=player_names or {})
        self.state: MatchState = self.score_rules.initial(cfg.match)
        self._base_state: MatchState = self.state  # score the first official rally is played from
        self.match_cfg = cfg.match
        self.phase = MatchPhaseTracker(cfg.phase)
        self._last_rally_end: int | None = None
        self._seed_checked = False  # mid-match start: base score read from the scoreboard (once)
        self.calibration: dict[int, _Calib] = {}
        self._main_calib: _Calib | None = None
        # Camera tracking: while ``_cam_ref`` matches the perception's reference view every frame carries
        # the camera pose ``G`` (reference px → frame px).  All geometry below (shuttle, player boxes and
        # skeletons) is kept *stabilised* — mapped through G⁻¹ into the reference view, where the one
        # calibration (court homography, net line, in/out geometry) is valid — and mapped back (``_raw_xy``)
        # wherever a pixel position leaves the engine for the screen.
        self._cam_ref: int | None = None
        self._cam: list[Any] = []  # per frame: G (3×3) or None; aligned with the buffers
        self._track_out: list[TrackSample] = []
        self.scenes = SceneSegmenter(min_frames=max(6, int(round(0.5 * cfg.fps))))

        # dense buffers (absolute frame = _buf0 + index)
        self._buf0 = 0
        self._sx: list[float] = []
        self._sy: list[float] = []
        self._svis: list[bool] = []
        self._sconf: list[float] = []
        self._shuttle_evidence: list[Any] = []
        self._content_epoch: list[int] = []
        # Raw proxy detections remain overlay evidence even when they cannot
        # be compared in the current stabilized reference. These private masks
        # describe analysis coordinates, not independent shuttle observations.
        self._temporal_valid: list[bool] = []
        self._coordinate_epoch = 0
        self._coordinate_context: list[tuple[int, bool, bool, bool, str]] = []
        self._replay: list[bool] = []
        self._shot: list[int] = []
        self._geometry_valid: list[bool] = []
        # Calibrations are replaced on review/reacquisition. Delayed outcomes
        # must use the immutable reference that produced these observations.
        self._frame_calib: list[_Calib | None] = []
        self._pose_stride: list[int] = []
        self._participant_frames: list[dict[str, ParticipantSnapshot]] = []
        self._participant_visible_counts: list[int] = []
        self._participant_identity_unresolved: list[bool] = []
        self._players: dict[str, dict[str, list[Any]]] = {
            pid: {"bbox": [], "kps": [], "court": [], "track_id": [], "racket": []} for pid in ("P1", "P2")
        }
        self._proc: Track | None = None  # processed shuttle over the current window
        self._proc0 = 0
        self._last_frame = -1
        # A later format confirmation must not authorize earlier observations.
        # Compatible image-space temporal evidence can nevertheless continue.
        self._format_known_from: int | None = 0 if cfg.match_format_known else None
        self._final = -1  # last finalised frame
        self._open_contacts: list[_Contact] = []
        self._last_contact_candidate: ContactCandidate | None = None
        self._rally_start_event: Event | None = None
        self._pending: list[_PendingRally] = []
        self._rallies: list[_RallyEvents] = []
        self._last_checkpoint_frame = 0
        self._ocr_seen = False
        self._ingesting = False
        self._provenance = {"perception": "unknown"}

    def close(self) -> None:
        for handle in self._owned_component_handles.values():
            handle.close()

    # ================================================================== inputs
    def set_match_format(
        self,
        match_format: str | None,
        frame: int,
        provenance: Provenance,
        *,
        decision: dict[str, Any] | None = None,
    ) -> list[Event]:
        """Apply a format decision at the next canonical frame, preserving history.

        Old temporal records finalize under their original format and only the
        observations available before this boundary. Runtime providers supply
        opaque checkpoints; their model objects are never deepcopied.
        """
        if match_format not in (None, "singles", "doubles"):
            raise ValueError("unsupported match format")
        if type(frame) is not int or frame < 0 or frame != self._last_frame + 1:
            raise ValueError("format boundary must be the next canonical frame")
        current = self.match_cfg.discipline if self.cfg.match_format_known else None
        if current == match_format:
            return []
        preserve_context = current is None and match_format == self.match_cfg.discipline
        with self._score_lock:
            references = {
                name: getattr(self, name)
                for name in (
                    "cfg",
                    "match_cfg",
                    "calibration",
                    "_main_calib",
                    "identity",
                    "participants",
                    "_participant_births",
                    "_participant_shot_id",
                    "_participant_last_coverage",
                    "_participant_reference_changed",
                    "_multi_person_identity_ambiguous",
                    "doubles_teams",
                    "_current_team_key",
                    "_coordinate_epoch",
                    "_format_known_from",
                )
            }
            temporal = deepcopy(
                {
                    name: getattr(self, name)
                    for name in (
                        "_proc",
                        "_proc0",
                        "_final",
                        "_open_contacts",
                        "_last_contact_candidate",
                        "_rally_start_event",
                        "_track_out",
                        "_activity_positions",
                    )
                }
            )
            events: list[Event] = []
            try:
                with self._score_transaction():
                    until = frame - 1
                    if until >= 0:
                        self._advance(until)
                        if not preserve_context:
                            self._emit_activity(self.activity.flush())
                            self._handle_fsm(self.fsm.flush(until), until)
                        ready = sorted(
                            (item for item in self._pending if item.seg.end <= until),
                            key=lambda item: (item.seg.start, item.seg.end),
                        )
                        ambiguous = self._ambiguous_pending_transitions(ready, 0, until=until) if ready else frozenset()
                        for pending in ready:
                            self._finalize_rally(pending, until=until, ambiguous_transitions=ambiguous)
                            self._pending.remove(pending)
                    new_match = self.match_cfg.model_copy(
                        update={"discipline": match_format or self.match_cfg.discipline}
                    )
                    self.cfg = replace(self.cfg, match=new_match, match_format_known=match_format is not None)
                    self.match_cfg = new_match
                    self._format_known_from = frame if match_format is not None else None

                    if not preserve_context:

                        def converted(calibration: _Calib) -> _Calib:
                            geometry = CourtImageGeometry.from_homography(
                                calibration.homography,
                                singles=new_match.discipline == "singles",
                            )
                            old = calibration.geometry
                            geometry = replace(
                                geometry,
                                net_ground_y=old.net_ground_y,
                                net_top_y=old.net_top_y,
                                net_x_min=old.net_x_min,
                                net_x_max=old.net_x_max,
                                net_tol_px=old.net_tol_px,
                            )
                            return _Calib(calibration.homography, geometry)

                        mapping = {id(value): converted(value) for value in self.calibration.values()}
                        self.calibration = {key: mapping[id(value)] for key, value in self.calibration.items()}
                        if self._main_calib is not None:
                            self._main_calib = mapping.get(id(self._main_calib)) or converted(self._main_calib)
                        self.fsm.reset()
                        self.activity.reset()
                        self.identity = self.identity_provider.named_resolver()
                        self.participants = None
                        self._participant_births = {}
                        self._participant_shot_id = self._participant_last_coverage = None
                        self._participant_reference_changed = False
                        self._multi_person_identity_ambiguous = True
                        self.doubles_teams = self.identity_provider.team_tracker()
                        self._current_team_key = None
                        self._activity_positions = deque(maxlen=max(3, round(self.cfg.fps * 0.5)))
                        self._last_contact_candidate = self._rally_start_event = None
                        self._open_contacts = []
                        self._proc = None
                        self._coordinate_epoch += 1
                    event = self._event(
                        "format_decision",
                        frame,
                        frame,
                        payload={
                            "match_format": match_format or "unknown",
                            "previous_format": current or "unknown",
                            "known": match_format is not None,
                            "policy_version": 2,
                            "temporal_reset": not preserve_context,
                            "rules_valid_from_frame": self._format_known_from,
                            "coordinate_epoch": self._coordinate_epoch,
                            "decision": decision or {},
                        },
                        confidence=None,
                        model=provenance.model,
                        status=EventStatus.CONFIRMED,
                    )
                    self._emit([event])
                    events.append(event)
            except BaseException:
                for name, value in {**references, **temporal}.items():
                    setattr(self, name, value)
                raise
            return events

    def set_camera_reference(self, cam_ref: int | None) -> None:
        """Tracking (re)started against reference view ``cam_ref`` (a restart / re-analysis restoring the
        calibration; ``None``: not tracked)."""
        if self.participants is not None and cam_ref != self._cam_ref:
            self._participant_reference_changed = True
        if cam_ref != self._cam_ref:
            self._coordinate_epoch += 1
        self._cam_ref = cam_ref

    def set_calibration(
        self,
        shot_id: int,
        homography: Homography,
        net_top_left: tuple[float, float] | None = None,
        net_top_right: tuple[float, float] | None = None,
        *,
        emit: bool = True,
        source: str = "auto",
        cam_ref: int | None = None,
        ref_frame: int | None = None,
        extra: dict[str, Any] | None = None,
    ) -> Event | None:
        """Install the court calibration for a camera shot (``emit=False`` when restoring).

        ``source`` is ``"human"`` for a calibration placed in the UI — those survive a re-analysis.
        ``cam_ref`` identifies the reference view the camera tracker measures poses against (``None``:
        the camera is not tracked and the calibration is taken to hold for the whole shot).  ``extra`` is
        the rest of the calibration record (mode, method, validity, quality, camera, …).
        """
        if self.participants is not None:
            self._participant_reference_changed = True
        self._coordinate_epoch += 1
        geom = CourtImageGeometry.from_homography(
            homography, net_top_left, net_top_right, singles=self.match_cfg.discipline == "singles"
        )
        self.calibration[shot_id] = _Calib(homography, geom)
        self._cam_ref = cam_ref
        self._main_calib = self.calibration[shot_id]  # broadcasts return to the main camera after cuts
        if shot_id == 0 or self.identity.net_image_y is None:
            self.identity.net_image_y = geom.net_ground_y
        if not emit:
            return None
        frame = max(self._last_frame, 0)
        quality = (extra or {}).get("quality") or {}
        # confidence: the court-line fit's precision when there is one (it is measured against the frame's own
        # lines); else the clicked points' fit error — exact for 4 points, so it says little
        conf = (
            float(quality["precision"])
            if "precision" in quality
            else float(np.clip(1.0 - homography.reprojection_error_px / 20.0, 0.0, 1.0))
        )
        ev = self._event(
            "calibration",
            frame,
            frame,
            payload={
                **(extra or {}),
                "shot_id": shot_id,
                **homography.to_json(),
                "net_ground_y": geom.net_ground_y,
                "net_top_y": geom.net_top_y,
                "source": source,
                "cam_ref": cam_ref,
                "ref_frame": ref_frame,
            },
            confidence=conf,
            status=EventStatus.CONFIRMED,
            model=str((extra or {}).get("method") or "calibration"),
        )
        self._emit([ev])
        return ev

    def on_ocr(self, reading: ScoreReading) -> None:
        with self._score_transaction():
            if reading.context is not None and reading.context.actual_replay_status == "replay":
                self._emit(
                    [
                        self._event(
                            "score_ocr_observation",
                            reading.frame_idx,
                            reading.frame_idx,
                            payload={
                                "rows": [{"name": name, "points": points} for name, points in reading.rows],
                                "context": asdict(reading.context),
                                "eligible_for_scoring": False,
                                "exclusion_reason": "known_broadcast_replay",
                                "recognizer_score": reading.conf,
                            },
                            confidence=None,
                            evidence=(
                                Evidence(kind=EvidenceKind.SCORE_OCR, frames=(reading.frame_idx, reading.frame_idx)),
                            ),
                            model="scoreboard_observation_v2",
                            status=EventStatus.PROVISIONAL,
                        )
                    ]
                )
                return
            self._ocr_seen = True
            stable = self.ocr.add(reading)
            if stable is not None:
                self._emit(
                    [
                        self._event(
                            "broadcast_score",
                            stable.frame_idx,
                            stable.frame_idx,
                            payload={
                                "rows": [{"name": name, "points": points} for name, points in stable.rows],
                                "player_mapping": dict(self.ocr.row_map) if self.ocr.row_map is not None else None,
                                "source": "broadcast_ocr",
                                "confirmation": "two_distinct_observations",
                                "context": asdict(stable.context) if stable.context is not None else None,
                            },
                            confidence=min(stable.conf, self.ocr.readings[-2].conf),
                            evidence=(
                                Evidence(
                                    kind=EvidenceKind.SCORE_OCR,
                                    frames=(self.ocr.readings[-2].frame_idx, stable.frame_idx),
                                ),
                            ),
                            model="scoreboard_observation_v1",
                            status=EventStatus.CONFIRMED,
                        )
                    ]
                )
            if not self._ingesting:
                self._reconcile_late_scores(reading.frame_idx)

    def _source_interval_eligible(self, start: int, end: int, override: bool | None = None) -> bool:
        tracker = MatchPhaseTracker(
            self.cfg.phase,
            match_start_frame=self.phase.match_start_frame,
            reviewed_intervals=self.phase.reviewed_intervals,
        )
        return tracker.decide(
            start,
            RallyEvidence(scoreboard="changed"),
            end=end,
            match_finished=self.state.finished,
            override=override,
        ).official

    def _unfinished_source_competitor(self, ref: ScoreTransitionRef, until: int) -> bool:
        for item in self._pending:
            seg = item.seg
            if not self._source_interval_eligible(seg.start, seg.end):
                continue
            candidate = self.ocr.source_transition(seg.start, seg.end, until, int(30 * self.cfg.fps))
            if (
                candidate is not None
                and candidate.after_frames[0] >= seg.start
                and candidate.transition_id == ref.transition_id
            ):
                return True
        start = self.fsm.start
        if (
            start is None
            or self.fsm.state is RallyState.IDLE
            or not ref.before_frames[1] < start <= ref.after_frames[0]
            or not self._source_interval_eligible(start, start)
        ):
            return False
        closed = self.fsm.closed
        if closed is not None:
            if any(r.record.start == closed.start and r.record.end == closed.end for r in self._rallies):
                return False
            candidate = self.ocr.source_transition(closed.start, closed.end, until, int(30 * self.cfg.fps))
            return candidate is not None and candidate.transition_id == ref.transition_id
        # Until canonical temporal processing reaches the source confirmation,
        # an apparently open exchange may already have ended in lookahead.
        return self._final < ref.after_frames[1] or (
            self.fsm.tentative_end is not None and self.fsm.tentative_end < ref.after_frames[0]
        )

    def _reconcile_late_scores(self, until: int) -> None:
        """Attach a delayed source +1 only to one eligible unresolved rally.

        Dense observation buffers may already have advanced. Keep each rally's
        original phase context and replace only its scoreboard evidence. Human
        winners, explicit exclusions, accepted decisions and orphan decisions
        remain authoritative. Expired candidates can still block an ambiguous
        association, but cannot themselves receive a late point.
        """
        horizon = int(self.cfg.score_reconciliation_s * self.cfg.fps)
        if horizon <= 0 or not self._rallies or self.state.finished or not self.cfg.match_format_known:
            return
        if self.ocr.readings:
            until = max(until, self.ocr.readings[-1].frame_idx)
        candidates: dict[str, list[tuple[_RallyEvents, ScoreTransitionRef, str, bool]]] = {}
        for rally in self._rallies:
            if (
                rally.point is not None
                or rally.decision_missing
                or rally.override is False
                or not self._rally_format_known(rally)
                or rally.rally_end.payload.get("winner_source") == "human"
                or until <= rally.record.end
            ):
                continue
            lookback = int(30 * self.cfg.fps)
            ref = self.ocr.source_transition(rally.record.start, rally.record.end, until, lookback)
            if ref is None:
                continue
            winner, source = self.ocr.winner_from_ocr(
                dict(self.state.score),
                rally.record.start,
                rally.record.end,
                until,
                None,
                lookback,
            )
            if source != "ocr" or winner not in PLAYERS:
                continue
            policy = rally.rally_end.payload.get("phase_policy", "legacy_heuristic_v1")
            tracker = MatchPhaseTracker(
                replace(self.cfg.phase, allow_heuristic_official=policy == "legacy_heuristic_v1"),
                phase=self.phase.phase,
                match_start_frame=self.phase.match_start_frame,
                reviewed_intervals=self.phase.reviewed_intervals,
            )
            evidence = replace(rally.evidence, scoreboard="changed")
            decision = tracker.decide(
                rally.record.start,
                evidence,
                end=rally.record.end,
                match_finished=self.state.finished,
                override=rally.override,
            )
            if not decision.official:
                continue
            candidates.setdefault(ref.transition_id, []).append(
                (
                    rally,
                    ref,
                    winner,
                    until - rally.record.end <= horizon,
                )
            )
        updated = False
        for group in candidates.values():
            # Preserve a raw association for ambiguous completed candidates, so
            # later refolds/restarts cannot turn absence of an accepted winner
            # into permission to choose the first candidate.
            if not any(candidate[3] for candidate in group):
                continue
            if self._unfinished_source_competitor(group[0][1], until):
                continue
            competitors = sorted(self._score_transition_owner(r.record.start, r.record.end) for r, _, _, _ in group)
            for rally, ref, winner, within_horizon in group:
                metadata = {
                    "winner_source": "ocr",
                    "score_transition_policy": _SCORE_TRANSITION_POLICY,
                    "score_transition": ref.to_public(),
                    "score_transition_competitors": competitors,
                    "score_reconciliation_expired": not within_horizon,
                }
                evidence = replace(rally.evidence, scoreboard="changed")
                if (
                    rally.observed_winner == winner
                    and rally.evidence == evidence
                    and all(rally.rally_end.payload.get(key) == value for key, value in metadata.items())
                ):
                    continue
                rally.observed_winner = winner
                rally.evidence = evidence
                rally.score_evidence_dirty = True
                rally.rally_end = rally.rally_end.model_copy(
                    update={
                        "payload": {
                            **rally.rally_end.payload,
                            **metadata,
                        }
                    }
                )
                updated = True
        if updated:
            self._refold(self._prov("late_score_ocr_v1"))
            self._maybe_seed_from_board()

    def ingest(self, chunk: ChunkPerception) -> None:
        # OCR belongs to the chunk's future frames. It can inform the initial
        # rally fold, but late reconciliation must see all current candidates.
        self._ingesting = True
        try:
            self._ingest_chunk(chunk)
        finally:
            self._ingesting = False

    def _ingest_chunk(self, chunk: ChunkPerception) -> None:
        if chunk.start != self._last_frame + 1:
            raise ValueError(f"chunk starts at {chunk.start}, expected {self._last_frame + 1}")
        self._provenance.update(chunk.models)
        for r in chunk.ocr:
            self.on_ocr(r)
        # A mismatched or absent reference cannot turn tracked input into
        # fixed-camera raw coordinates under an unrelated calibration.
        tracked = chunk.cam_ref is not None or self._cam_ref is not None
        reference_matches = chunk.cam_ref is not None and chunk.cam_ref == self._cam_ref
        for fp in chunk.frames:
            self._append(fp, tracked, reference_matches=reference_matches)
        self._last_frame = chunk.end
        self._emit_scenes(self.scenes.drain())
        self._advance(self._last_frame - max(self.cfg.lookahead, round(0.2 * self.cfg.fps) + 5))
        self._finalize_pending(self._last_frame)
        with self._score_transaction():
            self._reconcile_late_scores(self._last_frame)
        self._maybe_checkpoint()
        self._trim()

    def flush(self) -> None:
        """End of stream: finalise everything."""
        if self._last_frame < 0:
            return
        self._emit_scenes(self.scenes.flush())
        self._emit_activity(self.activity.flush())
        self._advance(self._last_frame)
        upd = self.fsm.flush(self._last_frame)
        self._handle_fsm(upd, self._last_frame)
        self._finalize_pending(self._last_frame + 10**9)

    def _emit_scenes(self, segs: list[SceneSegment]) -> None:
        """Scene timeline: one event per final segment (which camera, analysed or not, court-fit quality)."""
        if not segs:
            return
        self._emit(
            [
                self._event(
                    "scene",
                    s.start,
                    s.end,
                    payload={
                        "view": s.view,
                        "camera": s.head,
                        "analysed": s.view == "main",
                        "court_quality": s.quality,
                        "duration_s": round(s.frames / self.cfg.fps, 2),
                    },
                    confidence=s.quality,
                    model="scene_v1",
                    status=EventStatus.CONFIRMED,
                )
                for s in segs
            ]
        )

    def _emit_activity(self, interval: ActivityInterval | None) -> None:
        if interval is None:
            return
        self._emit(
            [
                self._event(
                    "activity_interval",
                    interval.start_frame,
                    interval.end_frame,
                    payload={
                        "state": interval.state.value,
                        "basis": interval.basis,
                        "evidence_coverage": interval.evidence_coverage,
                        "match_intent": interval.match_intent,
                    },
                    model=interval.version,
                    status=EventStatus.CONFIRMED,
                )
            ]
        )

    # ================================================================== buffering
    def _append(self, fp: FramePerception, tracked: bool = False, *, reference_matches: bool = True) -> None:
        G = _usable_camera_pose(fp) if tracked and reference_matches else None
        self._cam.append(G)
        Ginv = np.linalg.inv(G) if G is not None else None
        self._shuttle_evidence.append(fp.shuttle_observation)
        self._content_epoch.append(fp.content_epoch)
        sxy = fp.shuttle_observation.selected_xy if fp.shuttle_observation is not None else fp.shuttle_xy
        if sxy is not None and Ginv is not None:
            sx, sy = project(Ginv, [sxy])[0]
            sxy = (float(sx), float(sy))
        if sxy is not None:
            self._sx.append(float(sxy[0]))
            self._sy.append(float(sxy[1]))
            self._svis.append(True)
        else:
            self._sx.append(np.nan)
            self._sy.append(np.nan)
            self._svis.append(False)
        # A selected current heatmap alternative has its own model support.
        # Keep the argmax support on FramePerception as raw provenance; do not
        # lend that different peak's confidence to the associated trajectory.
        selected_support = fp.shuttle_conf
        selected_evidence = fp.shuttle_observation
        associated_selection = (
            selected_evidence is not None
            and selected_evidence.schema == "badminton-shuttle-association:v3"
        )
        if associated_selection:
            selected_support = (
                selected_evidence.selected_model_support
                if selected_evidence.selected_model_support is not None
                else 0.0
            )
        self._sconf.append(selected_support)
        self._temporal_valid.append(
            fp.scene == "main" and (not tracked or G is not None) and (sxy is None or bool(np.isfinite(sxy).all()))
        )
        self._replay.append(fp.replay)
        self._shot.append(fp.shot_id)
        # a tracked camera has one calibration (in the reference view) wherever the court is in view
        calib = (self._main_calib if G is not None else None) if tracked else self._calib(fp.shot_id)
        semantic_persons, racket_ambiguities = admit_racket_candidates(fp.persons, frame_idx=fp.frame_idx)
        persons = (
            [_stabilise(p, Ginv, calib.homography if calib is not None else None) for p in semantic_persons]
            if Ginv is not None
            else semantic_persons
        )
        self._emit(
            [
                self._event(
                    "racket_observation_ambiguity",
                    fp.frame_idx,
                    fp.frame_idx,
                    payload=ambiguity,
                    model=RACKET_ADMISSION_POLICY,
                    status=EventStatus.PROVISIONAL,
                )
                for ambiguity in racket_ambiguities
            ]
        )
        # A lost or non-main view cannot support authoritative court coordinates,
        # even if an upstream observation carries a stale position.
        geometry_unavailable = (
            fp.cam_lost
            or fp.scene != "main"
            or (tracked and G is None)
            or fp.calibration_state not in (None, CalibrationState.VALID)
        )
        if geometry_unavailable:
            calib = None
            persons = [replace(p, court_xy=None) for p in persons]
        for p in persons:
            if p.court_xy is None and calib is not None:
                feet = np.array([[(p.bbox[0] + p.bbox[2]) / 2, p.bbox[3]]])
                cx, cy = calib.homography.image_to_court(feet)[0]
                p.court_xy = (float(cx), float(cy))
        # A shot reset, long unavailable coverage, or recalibration can reuse
        # visual track IDs. Start a fresh deterministic epoch rather than link them.
        geometry_valid = not geometry_unavailable and calib is not None
        self._geometry_valid.append(geometry_valid)
        self._frame_calib.append(calib)
        self._coordinate_context.append((self._coordinate_epoch, tracked, G is not None, geometry_valid, fp.scene))
        self._pose_stride.append(
            (fp.pose_stride if type(fp.pose_stride) is int and fp.pose_stride >= 0 else -1)
            if geometry_valid and not fp.replay
            else 0
        )
        coverage_valid = geometry_valid and bool(self._provenance.get("player_detector")) and not fp.replay
        # Pending positive tracks are visual people before the participant
        # admission streak matures; do not mistake two mature episodes for two people.
        self._participant_visible_counts.append(len(persons))
        track_counts = Counter(person.track_id for person in persons)
        ambiguous_tracks = {track for track, count in track_counts.items() if count > 1}
        identity_unresolved = any(track < 0 for track in track_counts) or bool(ambiguous_tracks)
        self._participant_identity_unresolved.append(identity_unresolved)
        detector_coverage_valid = coverage_valid and fp.detector_observed is True
        reason = None
        if self.participants is not None:
            if self._participant_reference_changed:
                reason = "calibration_changed"
            elif self._participant_shot_id is not None and (fp.shot_id, fp.content_epoch) != self._participant_shot_id:
                reason = "visual_tracker_reset"
            elif (
                detector_coverage_valid
                and self._participant_last_coverage is not None
                and fp.frame_idx - self._participant_last_coverage > max(1, round(2 * self.cfg.fps))
            ):
                reason = "prolonged_coverage_loss"
        if self.participants is None or reason is not None:
            epoch = sha256(f"{self.session_id}:{fp.frame_idx}".encode()).hexdigest()[:16]
            self.participants = self.identity_provider.participant_tracker(epoch)
            self._participant_births.clear()
            if reason is not None:
                self._participant_last_coverage = None
                self.doubles_teams = self.identity_provider.team_tracker()
                self._activity_positions.clear()
                self._multi_person_identity_ambiguous = True
                self._emit(
                    [
                        self._event(
                            "identity_ambiguity",
                            fp.frame_idx,
                            fp.frame_idx,
                            payload={"reason": reason, "certainty": "hypothesis", "tracker_instance": epoch},
                            model="participant_tracker_v1",
                            status=EventStatus.PROVISIONAL,
                        )
                    ]
                )
        self._participant_reference_changed = False
        self._participant_shot_id = fp.shot_id, fp.content_epoch
        if detector_coverage_valid:
            self._participant_last_coverage = fp.frame_idx
        participant_frame = self.participants.update(
            fp.frame_idx,
            persons,
            coverage_valid=coverage_valid,
            absence_valid=coverage_valid and fp.detector_observed is True,
        )
        # Keep only the current observation of each provisional tracker episode.
        # Episode IDs never become durable roster IDs without explicit review.
        persons_by_track = {
            person.track_id: person for person in persons
            if person.track_id >= 0 and person.track_id not in ambiguous_tracks
        }
        snapshots: dict[str, ParticipantSnapshot] = {}
        for participant in participant_frame.participants:
            person = persons_by_track.get(participant.track_id)
            if person is not None:
                snapshots[participant.participant_id] = ParticipantSnapshot(
                    track_id=participant.track_id,
                    bbox=person.bbox.copy(),
                    kps=person.kps.copy() if person.kps is not None else None,
                    court_xy=person.court_xy,
                    detector_observed=fp.detector_observed,
                    detector_matched=person.detector_matched,
                    racket=person.racket,
                    pose_frame_idx=person.pose_frame_idx,
                    racket_frame_idx=person.racket_frame_idx,
                )
        participant_events = [
            self._event(
                "participant_observation",
                event.frame_idx,
                event.frame_idx,
                payload=asdict(event),
                model="participant_tracker_v1",
                status=EventStatus.PROVISIONAL,
            )
            for event in participant_frame.events
        ]
        for event in self._emit(participant_events):
            if event.payload.get("kind") in ("PARTICIPANT_FIRST_OBSERVED", "PLAYER_ENTERED"):
                self._participant_births[event.payload["participant_id"]] = event.event_id
            elif event.payload.get("kind") == "PLAYER_EXITED":
                self._participant_births.pop(event.payload["participant_id"], None)
        snapshots = {
            participant_id: replace(snapshot, observation_id=self._participant_births.get(participant_id))
            for participant_id, snapshot in snapshots.items()
        }
        self._participant_frames.append(snapshots)
        observation_by_track = {
            snapshot.track_id: self._participant_births[participant_id]
            for participant_id, snapshot in snapshots.items()
            if participant_id in self._participant_births
        }
        # Movement is a supporting visual cue, not evidence of match intent.
        positions = {
            p.track_id: (float((p.bbox[0] + p.bbox[2]) / 2), float(p.bbox[3]))
            for p in persons_by_track.values()
            if np.isfinite(p.conf) and p.conf >= 0.5 and np.isfinite(p.bbox).all()
        }
        movement = None
        if coverage_valid and not identity_unresolved:
            if self._activity_positions and self._activity_positions[-1][0] != fp.frame_idx - 1:
                self._activity_positions.clear()
            if len(self._activity_positions) >= 2:
                previous = self._activity_positions[0][1]
                common = positions.keys() & previous.keys()
                if len(common) >= 2:
                    movement = any(
                        np.hypot(positions[k][0] - previous[k][0], positions[k][1] - previous[k][1])
                        >= max(2.0, self.cfg.frame_height * 0.005)
                        for k in common
                    )
            self._activity_positions.append((fp.frame_idx, positions))
        else:
            self._activity_positions.clear()
        activity_estimate, activity_interval = self.activity.update(
            ActivityObservation(
                frame_idx=fp.frame_idx,
                view_valid=geometry_valid and not fp.replay,
                person_count=len(participant_frame.participants)
                if coverage_valid
                and not identity_unresolved
                and (detector_coverage_valid or participant_frame.participants)
                else None,
                moving=movement,
                shuttle_visible=True
                if (sxy if associated_selection else fp.shuttle_xy) is not None and selected_support >= 0.5
                else None,
                shuttle_position=(sxy[0] / self.cfg.frame_width, sxy[1] / self.cfg.frame_height)
                if geometry_valid and sxy is not None and selected_support >= 0.5 and np.isfinite(sxy).all()
                else None,
            )
        )
        self._emit_activity(activity_interval)
        # Doubles hypotheses require actual court-relative positions, not image-side fallback.
        by_track = persons_by_track
        team_geometry_valid = geometry_valid and not identity_unresolved and len(participant_frame.participants) == 4
        if team_geometry_valid:
            for participant in participant_frame.participants:
                obs = by_track.get(participant.track_id)
                if (
                    obs is None
                    or obs.court_xy is None
                    or not np.isfinite(obs.court_xy).all()
                    or abs(obs.court_xy[1]) < 0.35
                    or participant.side != ("near" if obs.court_xy[1] < 0 else "far")
                ):
                    team_geometry_valid = False
                    break
        team_estimate = self.doubles_teams.update(
            participant_frame,
            court_valid=team_geometry_valid,
            active_play_evidence=activity_estimate.state == ActivityState.ACTIVE_PLAY,
        )
        team_key = tuple((team.team_id, team.members, team.side) for team in team_estimate.teams)
        if team_estimate.status == "provisional" and team_key != self._current_team_key:
            self._emit(
                [
                    self._event(
                        "doubles_team_hypothesis",
                        fp.frame_idx,
                        fp.frame_idx,
                        payload=asdict(team_estimate),
                        model=team_estimate.version,
                        status=EventStatus.PROVISIONAL,
                    )
                ]
            )
            self._current_team_key = team_key
        elif team_estimate.status != "provisional" and self._current_team_key is not None:
            self._emit(
                [
                    self._event(
                        "doubles_team_hypothesis",
                        fp.frame_idx,
                        fp.frame_idx,
                        payload=asdict(team_estimate),
                        model=team_estimate.version,
                        status=EventStatus.PROVISIONAL,
                    )
                ]
            )
            self._current_team_key = None
        # The legacy P1/P2 resolver models two individuals. Three or more
        # visible court tracks cannot safely be forced into those slots.
        visible_ids = {p.track_id for p in persons if p.track_id >= 0 and np.isfinite(p.conf) and p.conf >= 0.5}
        if coverage_valid and len(visible_ids) >= 3 and not self._multi_person_identity_ambiguous:
            self._multi_person_identity_ambiguous = True
            self._emit(
                [
                    self._event(
                        "identity_ambiguity",
                        fp.frame_idx,
                        fp.frame_idx,
                        payload={
                            "reason": "multiple_court_tracks",
                            "certainty": "hypothesis",
                            "track_count": len(visible_ids),
                        },
                        model="participant_tracker_v1",
                        status=EventStatus.PROVISIONAL,
                    )
                ]
            )
        assigned = (
            self.identity.assign(persons, {k: v.value for k, v in self.state.ends.items()}, fp.frame_idx)
            if geometry_valid
            and not fp.replay
            and not identity_unresolved
            and not self._multi_person_identity_ambiguous
            and self.match_cfg.discipline != "doubles"
            else {}
        )
        for pid, buf in self._players.items():
            a = assigned.get(pid)
            buf["bbox"].append(a.bbox if a is not None else None)
            buf["kps"].append(a.kps if a is not None and a.pose_frame_idx == fp.frame_idx else None)
            buf["court"].append(a.court_xy if a is not None else None)
            buf["track_id"].append(a.track_id if a is not None and a.track_id >= 0 else None)
            buf["racket"].append(a.racket if a is not None and a.racket_frame_idx == fp.frame_idx else None)
        # identity-resolved track samples for the track store / live overlays (raw frame pixels)
        self._track_out.append(
            TrackSample(
                frame_idx=fp.frame_idx,
                obj=TrackObject.SHUTTLE,
                x=fp.shuttle_xy[0] if fp.shuttle_xy else None,
                y=fp.shuttle_xy[1] if fp.shuttle_xy else None,
                visible=fp.shuttle_xy is not None,
                conf=float(fp.shuttle_conf),
                model=self._provenance.get("shuttle", ""),
            )
        )
        raw = {q.track_id: q for q in fp.persons if q.track_id >= 0 and q.track_id not in ambiguous_tracks}
        if geometry_valid and not fp.replay:
            for person in fp.persons:
                racket = person.racket
                if (
                    racket is None or person.track_id < 0 or person.track_id in ambiguous_tracks
                    or person.detector_matched is not True
                    or person.racket_frame_idx != fp.frame_idx
                ):
                    continue
                radius = max(racket.axes) / 2
                x, y = racket.center
                self._track_out.append(
                    TrackSample(
                        frame_idx=fp.frame_idx,
                        obj=TrackObject.RACKET,
                        context_id=f"{fp.shot_id}:{fp.content_epoch}:{self._coordinate_epoch}",
                        track_id=person.track_id,
                        participant_observation_id=observation_by_track.get(person.track_id),
                        detector_matched=True,
                        x=x,
                        y=y,
                        bbox=(x - radius, y - radius, x + radius, y + radius),
                        conf=racket.confidence,
                        model=racket.method,
                    )
                )
        assigned_track_ids = {person.track_id for person in assigned.values()}
        if not fp.replay:
            # Missing/partial singles identity is independent of the number of
            # people previously seen. Preserve each unassigned visual track for
            # overlays, disjoint from named rows and named-player statistics.
            # Image boxes remain observations while calibration is unavailable;
            # only their court projection and participant claims are withheld.
            snapshots_by_track = {snapshot.track_id: snapshot for snapshot in snapshots.values()}
            for p in fp.persons:
                if (
                    p.track_id in assigned_track_ids
                    or (p.track_id < 0 and (p.raw_track_id is None or p.raw_track_id < 0))
                    or not np.isfinite(p.conf)
                    or not 0 <= p.conf <= 1
                    or not np.isfinite(p.bbox).all()
                ):
                    continue
                snapshot = snapshots_by_track.get(p.track_id)
                court_xy = (
                    snapshot.court_xy
                    if geometry_valid and snapshot is not None and has_target_court_provenance(snapshot)
                    else None
                )
                duplicate = p.track_id >= 0 and p.track_id in ambiguous_tracks
                display_id = p.track_id
                if p.track_id < 0 or duplicate:
                    display_id = -int(p.raw_track_id) - 2 if p.raw_track_id is not None and p.raw_track_id >= 0 else -1
                self._track_out.append(
                    TrackSample(
                        frame_idx=fp.frame_idx,
                        obj=TrackObject.PLAYER,
                        context_id=f"{fp.shot_id}:{fp.content_epoch}:{self._coordinate_epoch}",
                        track_id=display_id,
                        raw_track_id=p.raw_track_id,
                        detector_matched=p.detector_matched,
                        identity_method="ambiguous_duplicate_track" if duplicate else p.identity_method,
                        player_id=None,
                        participant_observation_id=observation_by_track.get(p.track_id),
                        detector_observed=fp.detector_observed,
                        x=float((p.bbox[0] + p.bbox[2]) / 2),
                        y=float(p.bbox[3]),
                        court_x=court_xy[0] if court_xy else None,
                        court_y=court_xy[1] if court_xy else None,
                        bbox=box_tuple(p.bbox),
                        keypoints=keypoint_rows(p.kps),
                        pose_frame_idx=p.pose_frame_idx,
                        conf=float(p.conf),
                        model=self._provenance.get("pose", self._provenance.get("player_detector", "")),
                    )
                )
        for pid, p in assigned.items():
            r = raw.get(p.track_id, p)
            self._track_out.append(
                TrackSample(
                    frame_idx=fp.frame_idx,
                    obj=TrackObject.PLAYER,
                    context_id=f"{fp.shot_id}:{fp.content_epoch}:{self._coordinate_epoch}",
                    track_id=p.track_id,
                    raw_track_id=p.raw_track_id,
                    detector_matched=p.detector_matched,
                    identity_method=p.identity_method,
                    player_id=pid,
                    participant_observation_id=observation_by_track.get(p.track_id),
                    detector_observed=fp.detector_observed,
                    x=float((r.bbox[0] + r.bbox[2]) / 2),
                    y=float(r.bbox[3]),
                    court_x=p.court_xy[0] if p.court_xy else None,
                    court_y=p.court_xy[1] if p.court_xy else None,
                    bbox=box_tuple(r.bbox),
                    keypoints=keypoint_rows(r.kps),
                    pose_frame_idx=r.pose_frame_idx,
                    conf=float(p.conf),
                    model=self._provenance.get("pose", self._provenance.get("player_detector", "")),
                )
            )
        if tracked:
            self._track_out.append(camera_sample(
                fp if reference_matches else replace(fp, cam=None, cam_lost=True),
                context_id=f"{fp.shot_id}:{fp.content_epoch}:{self._coordinate_epoch}",
            ))
        self.scenes.add(fp.frame_idx, fp.scene, fp.head, fp.court_q)

    def _raw_xy(self, frame: int, xy: tuple[float, float] | None) -> tuple[float, float] | None:
        """A stabilised (reference-view) image point as it appears in frame ``frame``'s pixels."""
        if xy is None:
            return None
        i = frame - self._buf0
        G = self._cam[i] if 0 <= i < len(self._cam) else None
        if G is None:
            return xy
        x, y = project(G, [xy])[0]
        return float(x), float(y)

    def _calib(self, shot_id: int) -> _Calib | None:
        return self.calibration.get(shot_id) or self._main_calib

    def drain_tracks(self) -> list[TrackSample]:
        """Identity-resolved per-frame samples appended since the last call."""
        out, self._track_out = self._track_out, []
        return out

    def _trim(self) -> None:
        keep_from = min(self._final - self.cfg.history, self._final - self.cfg.context_back - 1)
        pend = [p.seg.start for p in self._pending] + [c.cand.frame for c in self._open_contacts]
        if pend:
            ph = self.cfg.phase
            margin = max(60, int(max(ph.post_cut_s, ph.still_window_s) * self.cfg.fps) + 10)
            keep_from = min(keep_from, min(pend) - margin)
        drop = keep_from - self._buf0
        if drop <= 0:
            return
        for lst in (
            self._sx,
            self._sy,
            self._svis,
            self._sconf,
            self._shuttle_evidence,
            self._content_epoch,
            self._temporal_valid,
            self._coordinate_context,
            self._replay,
            self._shot,
            self._cam,
            self._geometry_valid,
            self._frame_calib,
            self._pose_stride,
            self._participant_frames,
            self._participant_visible_counts,
            self._participant_identity_unresolved,
        ):
            del lst[:drop]
        for buf in self._players.values():
            for lst in buf.values():
                del lst[:drop]
        self._buf0 += drop

    def _segment_breaks(self, lo: int, hi: int) -> np.ndarray:
        """Aligned boundaries for absolute frames [lo, hi], including coordinate changes."""
        a, b = lo - self._buf0, hi - self._buf0 + 1
        if not 0 <= a <= b <= len(self._shot):
            raise ValueError("segment bounds must be inside the retained frame buffer")
        n = b - a
        break_before = np.zeros(n, dtype=bool)
        for i, j in enumerate(range(a, b)):
            if j > 0:
                break_before[i] = (
                    self._shot[j] != self._shot[j - 1]
                    or self._content_epoch[j] != self._content_epoch[j - 1]
                    or self._replay[j] != self._replay[j - 1]
                    or self._coordinate_context[j] != self._coordinate_context[j - 1]
                )
        return break_before

    def _window(self, lo: int, hi: int) -> WindowObs:
        """Dense observation arrays for absolute frames [lo, hi]."""
        a, b = lo - self._buf0, hi - self._buf0 + 1
        n = b - a
        replay = np.asarray(self._replay[a:b], dtype=bool)
        break_before = self._segment_breaks(lo, hi)
        excluded = ~np.asarray(self._temporal_valid[a:b], dtype=bool)
        for index, evidence in enumerate(self._shuttle_evidence[a:b]):
            if evidence is not None and (
                evidence.status in {"ambiguous", "invalid"} or evidence.association_status == "rejected"
            ):
                excluded[index] = True
        # Ordinary raw absence may have independently bracketed reconstructed
        # context. Contradictory/invalid evidence is an interpolation barrier,
        # including for neighboring missing samples; it is not a camera cut.
        processing_breaks = break_before | excluded
        processing_breaks[1:] |= excluded[:-1]
        visible = np.asarray(self._svis[a:b], dtype=bool) & ~excluded
        track = process(
            Track.from_arrays(np.array(self._sx[a:b]), np.array(self._sy[a:b]), visible, np.array(self._sconf[a:b])),
            break_before=processing_breaks,
        )
        track.vis[excluded] = False
        track.interp[excluded] = False
        players = {}
        for pid, buf in self._players.items():
            s = PlayerSeries.empty(n)
            for i in range(n):
                bb = buf["bbox"][a + i]
                if bb is not None:
                    s.bbox[i] = bb
                k = buf["kps"][a + i]
                if k is not None:
                    s.kps[i] = k
                c = buf["court"][a + i]
                if c is not None:
                    s.court_xy[i] = c
                if "racket" in buf:
                    s.racket[i] = buf["racket"][a + i]
            players[pid] = s
        return WindowObs(
            frame0=lo,
            fps=self.cfg.fps,
            shuttle=track,
            players=players,
            replay=replay,
            pose_stride=np.array(self._pose_stride[a:b], dtype=np.int64),
            break_before=break_before,
            shuttle_evidence=tuple(self._shuttle_evidence[a:b]),
        )

    def _same_segment(self, first: int, last: int) -> bool:
        """Whether retained context establishes continuity between two frames."""
        if not self._buf0 <= first <= last <= self._last_frame:
            return False
        return not self._segment_breaks(first, last)[1:].any()

    @staticmethod
    def _select_contact_candidates(
        candidates: list[ContactCandidate], window: WindowObs,
    ) -> tuple[list[ContactCandidate], dict[int, dict[str, Any]]]:
        """One hypothesis per frame, independent of provider output order.

        A replacement provider may abstain, but its non-null attribution must
        reference a body actually present in its input window. Competing
        hypotheses require reconciliation by the provider, not last-write-wins
        selection in the host. Preserve conflicts as diagnostic evidence.
        """
        groups: dict[int, list[ContactCandidate]] = {}
        for candidate in candidates:
            groups.setdefault(candidate.frame, []).append(candidate)
        selected, rejected = [], {}
        for frame, group in sorted(groups.items()):
            reasons: set[str] = set()
            index = window.idx(frame)
            for candidate in group:
                target = candidate.player_id
                if candidate.evidence is not None and candidate.evidence.inputs.attribution_target != target:
                    reasons.add("candidate_evidence_attribution_mismatch")
                if target is not None:
                    body = window.players.get(target) if isinstance(target, str) else None
                    if body is None or not np.isfinite(body.bbox[index]).all() or body.height[index] <= 1:
                        reasons.add("attribution_target_outside_observations")
                if (
                    not isinstance(candidate.p, (int, float, np.floating))
                    or isinstance(candidate.p, bool)
                    or not np.isfinite(candidate.p) or not 0 <= candidate.p <= 1
                    or not isinstance(candidate.scores, dict)
                    or any(not isinstance(v, (int, float, np.floating)) or not np.isfinite(v)
                           for v in candidate.scores.values())
                ):
                    reasons.add("invalid_candidate_support")
            if not reasons and any(candidate != group[0] for candidate in group[1:]):
                reasons.add("conflicting_same_frame_candidates")
            if not reasons:
                selected.append(group[0])
            else:
                rejected[frame] = {
                    "reason": sorted(reasons)[0],
                    "reasons": sorted(reasons),
                    "candidate_count": len(group),
                    "models": sorted({candidate.model for candidate in group}),
                    "contact_eligible": False,
                    "policy": "one_valid_hypothesis_per_canonical_frame_v1",
                }
        return selected, rejected

    # ================================================================== frame advance
    def _advance(self, upto: int) -> None:
        start = self._final + 1
        if upto < start:
            return
        lo = max(self._buf0, start - max(self.cfg.context_back, round(0.2 * self.cfg.fps) + 5))
        w = self._window(lo, self._last_frame)
        self._proc, self._proc0 = w.shuttle, lo
        i0, i1 = w.idx(start), w.idx(upto) + 1
        a = w.frame0 - self._buf0
        b = a + w.n
        frames = (
            self._participant_frames[a:b] if 0 <= a <= b <= len(self._participant_frames) else [{} for _ in range(w.n)]
        )
        if self.match_cfg.discipline == "singles":
            # Extra/unresolved people remain missing cues, never an implicit
            # four-person inference mode for a singles session.
            frames = [
                snapshots
                if len(snapshots) == 2
                and len({snapshot.track_id for snapshot in snapshots.values()}) == 2
                and (
                    not 0 <= a + i < len(self._participant_visible_counts)
                    or self._participant_visible_counts[a + i] == 2
                )
                and (
                    not 0 <= a + i < len(self._participant_identity_unresolved)
                    or not self._participant_identity_unresolved[a + i]
                )
                else {}
                for i, snapshots in enumerate(frames)
            ]
        episode_window = participant_window(w, frames, restrict_target_court=True)
        use_episodes = bool(episode_window.players) or self.match_cfg.discipline == "doubles"
        contact_window = episode_window if use_episodes else w
        with trace_frames(start, upto), trace_span(
            "contact_candidates", provider=type(self.contact_inference).__name__,
            window_start=w.frame0, window_frames=w.n, selection_start=i0, selection_stop=i1,
            person_series=len(contact_window.players),
            observed_shuttle_samples=int(np.count_nonzero(contact_window.shuttle.vis & ~contact_window.shuttle.interp)),
        ) as execution:
            detected = list(self.contact_inference.detect(
                contact_window, start=i0, stop=i1,
                enforce_alternation=False, proximity_split=ATTRIBUTION_MIN_PROXIMITY,
            ))
            # A replacement contact provider may emit a hypothesis in an
            # excluded view or outside its requested selection. Context is
            # owned by the engine, so reject these before constructing
            # semantic evidence, changing the rally FSM or publishing events.
            output_count = len(detected)
            detected = [
                candidate for candidate in detected
                if type(candidate.frame) is int and i0 <= w.idx(candidate.frame) < i1
                and not w.replay[w.idx(candidate.frame)]
                and 0 <= candidate.frame - self._buf0 < len(self._temporal_valid)
                and self._temporal_valid[candidate.frame - self._buf0]
            ]
            eligible_count = len(detected)
            detected, conflicts = self._select_contact_candidates(detected, contact_window)
            execution.update(
                output_count=output_count,
                context_excluded_count=output_count - eligible_count,
                conflict_frame_count=len(conflicts),
                deduplicated_count=eligible_count - len(detected) - sum(
                    item["candidate_count"] for item in conflicts.values()
                ),
            )
        if use_episodes:
            # Contact evidence depends on visible bodies/poses, not whether a
            # human has assigned durable names. Singles previously discarded
            # these cues until AFTER selecting trajectory-only candidates.
            contacts = {}
            for candidate in detected:
                candidate = self._contact_with_observation_evidence(candidate, episode_window, frames)
                snapshot = frames[candidate.frame - w.frame0].get(candidate.player_id)
                idx = candidate.frame - self._buf0
                named = [
                    pid
                    for pid, series in self._players.items()
                    if snapshot is not None
                    and 0 <= idx < len(series["track_id"])
                    and series["track_id"][idx] == snapshot.track_id
                ]
                # Episode IDs never become actors or trigger singles alternation.
                # Preserve an existing unique named assignment at THIS frame only.
                actor = named[0] if self.match_cfg.discipline == "singles" and len(named) == 1 else None
                contacts[candidate.frame] = replace(candidate, player_id=actor)
        else:
            # Legacy/synthetic named observations without participant episodes.
            contacts = {
                c.frame: self._contact_with_observation_evidence(c, w, frames)
                for c in detected
            }
        t = w.shuttle
        observed = t.vis & ~t.interp
        spd = np.full(w.n, np.nan)
        adjacent = observed[1:] & observed[:-1]
        spd[1:] = np.where(adjacent, np.hypot(np.diff(t.x), np.diff(t.y)), np.nan)
        # A jump between camera shots or replay states is not shuttle motion.
        # NaN also prevents the FSM's stationary gate from treating the
        # unknown boundary speed as a measured zero.
        assert w.break_before is not None
        scene_breaks = w.break_before
        spd[scene_breaks] = np.nan
        for i in range(i0, i1):
            f = w.frame0 + i
            if scene_breaks[i]:
                # Close the old evidence before accepting a current-frame hit.
                self._handle_fsm(self.fsm.on_discontinuity(f), f)
            if f in conflicts:
                self._emit([self._event(
                    "contact_candidate_conflict", f, f, payload=conflicts[f],
                    model="contact_candidate_admission_v1", status=EventStatus.PROVISIONAL,
                )])
            c = contacts.get(f)
            if c is not None and c.scores.get("proximity", 0.0) < ATTRIBUTION_MIN_PROXIMITY:
                # A shuttle redirect/acceleration alone is not a stroke-producing
                # hit. Preserve the turn as inspectable diagnostic evidence.
                self._emit(
                    [
                        self._event(
                            "shuttle_turn",
                            f,
                            f,
                            payload={
                                "shuttle_xy": self._raw_xy(f, c.shuttle_xy),
                                "contact_eligible": False,
                                "reason": "insufficient_player_proximity",
                                "support": c.p,
                                "confidence_semantics": "uncalibrated_heuristic_support",
                            },
                            evidence=(Evidence(kind=EvidenceKind.COMPONENT_SCORES, scores=c.components),),
                            model=c.model,
                        )
                    ]
                )
                c = None
            if w.replay[i] or scene_breaks[i]:
                self._last_contact_candidate = None
            previous = self._last_contact_candidate
            if (
                c is not None
                and self.match_cfg.discipline == "singles"
                and previous is not None
                and c.player_id is not None
                and c.player_id == previous.player_id
                and c.frame - previous.frame < round(0.9 * self.cfg.fps)
            ):
                c = None
            if c is not None:
                self._last_contact_candidate = c
                if isinstance(self.fsm, ContactEvidenceRallySegmentation):
                    update = self.fsm.on_contact_evidence(f, c.evidence)
                else:
                    update = self.fsm.on_contact(f)
                self._handle_fsm(update, f)
                self._on_contact(c, w)
            if isinstance(self.fsm, EvidenceRallySegmentation):
                context_valid = bool(self._temporal_valid[f - self._buf0]) and not bool(w.replay[i])
                kind = (
                    ObservationKind.INVALID
                    if not context_valid
                    else ObservationKind.AMBIGUOUS
                    if w.shuttle_evidence[i] is not None and w.shuttle_evidence[i].status == "ambiguous"
                    else ObservationKind.OBSERVED
                    if observed[i]
                    else ObservationKind.RECONSTRUCTED
                    if t.vis[i] and t.interp[i]
                    else ObservationKind.MISSING
                )
                exit_supported = False
                if kind in {ObservationKind.MISSING, ObservationKind.RECONSTRUCTED, ObservationKind.AMBIGUOUS}:
                    if isinstance(self.fsm, AssociatedExitRallySegmentation):
                        exit_supported = self.fsm.exit_return_support(
                            w, i, frame_height=self.cfg.frame_height, raw_xy=self._raw_xy
                        ).supported
                    else:
                        exit_supported = image_exit_return_supported(
                            w,
                            i,
                            frame_height=self.cfg.frame_height,
                            raw_xy=self._raw_xy,
                            minimum_speed=self.fsm.params.start_speed,
                        )
                observation = RallyObservation(
                    frame=f,
                    kind=kind,
                    speed=float(spd[i]) if observed[i] and np.isfinite(spd[i]) else None,
                    shuttle_support=float(t.conf[i]) if observed[i] and np.isfinite(t.conf[i]) else None,
                    player_motion=observed_participant_motion(episode_window, frames, i),
                    context_valid=context_valid,
                    replay=bool(w.replay[i]),
                    continuation_supported=(
                        kind is ObservationKind.RECONSTRUCTED
                        and trajectory_continuation_supported(w, i, minimum_speed=self.fsm.params.start_speed)
                    ),
                    exit_return_supported=exit_supported,
                )
                update = self.fsm.step_evidence(observation)
            else:
                update = self.fsm.step(f, bool(observed[i]), float(spd[i]), bool(w.replay[i]))
            self._handle_fsm(update, f)
        self._final = upto

    def _handle_fsm(self, upd: Any, frame: int) -> None:
        # One step may finalize the old rally and start another. Consume the
        # old start reference before assigning the new one, or corrections and
        # short-rally cancellation attach to the wrong exchange.
        if upd.cancelled_start is not None:
            if self._rally_start_event is not None:
                segment = getattr(upd, "cancelled_segment", None)
                admission = getattr(self.fsm, "last_exchange_admission", None)
                if segment is None or admission is None or (
                    admission.get("start"), admission.get("end")
                ) != (segment.start, segment.end):
                    admission = None
                details = {
                    "schema": "rally-cancellation:v1",
                    "candidate_start": upd.cancelled_start,
                    "candidate_end": segment.end if segment is not None else None,
                    "duration_frames": segment.length if segment is not None else None,
                    "minimum_duration_frames": self.fsm.params.min_frames,
                    "terminal_reason": segment.reason if segment is not None else None,
                    "interval_status": "available" if segment is not None else "unavailable",
                    "admission": deepcopy(admission),
                    "semantics": "rejected_numerical_candidate;not_verified_physical_rally",
                }
                note = "rally shorter than minimum" if segment is not None else "rally cancelled; interval unavailable"
                retraction = self._rally_start_event.retract(self._prov("rally_fsm_v1"), note)
                evidence = retraction.evidence
                if segment is not None:
                    evidence += (Evidence(
                        kind=EvidenceKind.TRACK_WINDOW, frames=(segment.start, segment.end), obj="shuttle",
                        note="Rejected candidate interval; inspect observed gaps and independent contact witnesses.",
                    ),)
                self._emit([retraction.model_copy(update={"payload": {"cancellation": details}, "evidence": evidence})])
            for c in self._open_contacts:
                self._retract_contact(c, "rally cancelled")
            self._open_contacts, self._rally_start_event = [], None
        if upd.finalized is not None:
            seg: RallySegment = upd.finalized
            in_rally = [c for c in self._open_contacts if seg.start - 3 <= c.cand.frame <= seg.end + 3]
            self._open_contacts = [c for c in self._open_contacts if c not in in_rally]
            admission = (
                self.fsm.last_exchange_admission if isinstance(self.fsm, ExchangeEvidenceRallySegmentation) else None
            )
            if admission is not None and (admission.get("start"), admission.get("end")) != (seg.start, seg.end):
                raise ValueError("rally admission proof does not identify the finalized interval")
            self._pending.append(_PendingRally(seg, in_rally, self._rally_start_event, deepcopy(admission)))
            self._rally_start_event = None
        if upd.started is not None:
            self._rally_start_event = self._event(
                "rally_start",
                upd.started,
                upd.started,
                payload={"rally_no": self.state.rally_no + 1},
                confidence=0.6,
                model="rally_fsm_v1",
            )
            self._emit([self._rally_start_event])

    # ================================================================== contacts & strokes
    def _contact_with_observation_evidence(
        self, candidate: ContactCandidate, window: WindowObs, frames: list[dict[str, ParticipantSnapshot]]
    ) -> ContactCandidate:
        evidence = candidate.evidence or build_contact_evidence(window, candidate)
        inputs = evidence.inputs
        if inputs.frame != candidate.frame:
            raise ValueError("contact evidence frame differs from its selected candidate identity")
        if (
            inputs.context_start < window.frame0
            or inputs.context_stop > window.frame0 + window.n
            or inputs.available_through >= window.frame0 + window.n
        ):
            raise ValueError("contact evidence context/availability exceeds the supplied observation window")
        index = window.idx(candidate.frame)
        observation = window.shuttle_evidence[index] if window.shuttle_evidence is not None else None
        status = None
        association = None
        if observation is not None:
            status = "fresh_observed" if observation.status == "observed" else observation.status
            association = observation.association_status
            if inputs.motion is not None:
                # Least-squares fits can skip excluded positions between their
                # witnesses. A coherent numerical fit is not a continuous
                # physical trajectory if an intermediate association contradicts
                # it. Inspect the inclusive witness span, not only used samples.
                witnesses = inputs.motion.before_frames + inputs.motion.after_frames
                if witnesses:
                    statuses = set()
                    for frame in range(min(witnesses), max(witnesses) + 1):
                        item = window.shuttle_evidence[window.idx(frame)]
                        if item is None:
                            statuses.add("unknown")
                        elif item.status == "invalid" or item.association_status == "rejected":
                            statuses.add("rejected")
                        elif item.status == "ambiguous":
                            statuses.add("ambiguous")
                        elif item.status != "observed" or item.association_status == "unknown":
                            statuses.add("unknown")
                        elif item.association_status == "static_candidate" and association != "static_candidate":
                            # A static competitor is not support for a moving
                            # trajectory. Retain the explicitly static launch
                            # assessment when the candidate itself is static.
                            statuses.add("ambiguous")
                        else:
                            statuses.add(item.association_status)
                    statuses.add(association)
                    for barrier in ("rejected", "ambiguous", "unknown", "reacquisition"):
                        if barrier in statuses:
                            association = barrier
                            break
        player_frames, pose_frames, racket_frames = [], [], []
        for frame in range(inputs.context_start, inputs.context_stop):
            j = window.idx(frame)
            snapshot = frames[j].get(candidate.player_id) if 0 <= j < len(frames) else None
            if snapshot is None:
                continue
            if snapshot.detector_observed is True and snapshot.detector_matched is True:
                player_frames.append(frame)
            cadence = window.pose_stride[j] if window.pose_stride is not None else -1
            if snapshot.kps is not None and snapshot.pose_frame_idx == frame and cadence > 0 and frame % cadence == 0:
                wrists = np.asarray(snapshot.kps)[[9, 10]]
                if (np.isfinite(wrists).all(axis=1) & (wrists[:, 2] >= 0.3)).any():
                    pose_frames.append(frame)
            if snapshot.racket is not None and snapshot.racket_frame_idx == frame and snapshot.detector_matched is True:
                racket_frames.append(frame)
        return replace(
            candidate,
            evidence=assess_contact_evidence(
                replace(
                    inputs,
                    observation_status=status,
                    association_status=association,
                    player_observed=candidate.frame in player_frames,
                    pose_observed=len(pose_frames) >= 2,
                    racket_observed=candidate.frame in racket_frames,
                    player_observation_frames=tuple(player_frames),
                    pose_observation_frames=tuple(pose_frames),
                    racket_observation_frames=tuple(racket_frames),
                    participant_context=self._contact_participant_context(inputs, window, frames),
                )
            ),
        )

    def _contact_participant_context(
        self, inputs: ContactEvidenceInputs, window: WindowObs, frames: list[dict[str, ParticipantSnapshot]]
    ) -> ContactParticipantContext | None:
        """Retain simultaneous fresh episode observations, never infer named identity."""
        lo, hi = inputs.context_start - self._buf0, inputs.context_stop - self._buf0
        buffers = (self._shot, self._content_epoch, self._coordinate_context, self._geometry_valid, self._replay)
        if not 0 <= lo <= hi or any(hi > len(buffer) for buffer in buffers) or len(frames) != window.n:
            return None  # independent/legacy windows have no retained epoch proof
        if not self._same_segment(inputs.context_start, inputs.context_stop - 1):
            return None
        index = inputs.frame - self._buf0
        if not 0 <= index < len(self._coordinate_context):
            return None
        epoch = (self._shot[index], self._content_epoch[index], self._coordinate_context[index][0])
        observations = []
        for frame in range(inputs.context_start, min(inputs.context_stop, inputs.available_through + 1)):
            source = frame - self._buf0
            if not 0 <= source < len(self._geometry_valid) or not self._geometry_valid[source]:
                continue
            if (self._shot[source], self._content_epoch[source], self._coordinate_context[source][0]) != epoch:
                return None
            for participant_id, snapshot in sorted(frames[frame - window.frame0].items()):
                if (
                    snapshot.detector_observed is True
                    and snapshot.detector_matched is True
                    and snapshot.track_id >= 0
                    and snapshot.observation_id is not None
                    and snapshot.court_xy is not None
                    and has_target_court_provenance(snapshot)
                ):
                    observations.append(
                        ContactParticipantObservation(
                            frame,
                            participant_id,
                            snapshot.observation_id,
                            snapshot.track_id,
                            float(snapshot.court_xy[1]),
                        )
                    )
        # More people than the bounded witness contract can represent is unknown.
        if len(observations) > 256:
            return None
        return ContactParticipantContext(*epoch, tuple(observations))

    def _retract_contact(self, c: _Contact, note: str) -> None:
        """Withdraw a contact *and* the stroke classified from it (and its analytics)."""
        prov = self._prov("rally_fsm_v1")
        out = [c.event.retract(prov, note)]
        if c.stroke_event is not None:
            out.append(c.stroke_event.retract(prov, note))
        self._emit(out)

    def _participant_geometry_at(self, cand: ContactCandidate, window: WindowObs) -> ParticipantGeometryResult | None:
        """Optional episode geometry; observations and named identity remain unchanged."""
        policy = self.cfg.participant_geometry_policy
        if policy is None or cand.player_id is not None:
            return None
        lo = window.frame0 - self._buf0
        hi = lo + window.n
        if not 0 <= lo <= hi <= len(self._participant_frames):
            return ParticipantGeometryResult("unresolved", cand.frame, "retained_geometry_context_missing")
        try:
            result = estimate_participant_geometry(
                window,
                self._participant_frames[lo:hi],
                cand.frame - window.frame0,
                match_format=self.match_cfg.discipline if self.cfg.match_format_known else "unknown",
                geometry_valid=np.asarray(self._geometry_valid[lo:hi]),
                identity_unresolved=np.asarray(self._participant_identity_unresolved[lo:hi]),
                visible_counts=np.asarray(self._participant_visible_counts[lo:hi]),
                policy=policy,
            )
        except ValueError:
            return ParticipantGeometryResult("unresolved", cand.frame, "unaligned_geometry_context")
        if (
            cand.evidence is not None and result.estimate is not None
            and result.estimate.participant_id != cand.evidence.inputs.attribution_target
        ):
            # Estimated bracket geometry is a different evidence source. It
            # must not lend another body's features to this physical candidate.
            return replace(result, status="unresolved", estimate=None,
                           reason="selected_provider_attribution_disagreement")
        return result

    def _on_contact(self, c: ContactCandidate, w: WindowObs) -> None:
        i = c.frame - self._buf0
        buf = self._players.get(c.player_id or "")
        track_id = buf["track_id"][i] if buf is not None and 0 <= i < len(buf["track_id"]) else None
        payload: dict[str, Any] = {
            "shuttle_xy": list(self._raw_xy(c.frame, c.shuttle_xy) or ()) or None,
            "attribution_reason": c.attribution_reason,
            "attribution_policy": ATTRIBUTION_POLICY if c.attribution_reason else None,
            "contact_status": "estimated",
            "contact_method": c.model,
            "confidence_semantics": "uncalibrated_heuristic_support",
            "racket_contact_observed": False,
            "racket_overlap_observed": c.scores.get("racket_overlap", 0) >= 0.5,
            "racket_evidence_method": "opencv_ellipse_shaft_v1" if c.scores.get("racket_observed", 0) else None,
            "physical_evidence": c.evidence.to_payload() if c.evidence is not None else None,
            "physical_event_status": c.evidence.impact.reliability.value if c.evidence is not None else "insufficient",
            "temporal_role": "kinematic_activity_candidate;not_confirmed_physical_impact",
        }
        if isinstance(self.fsm, ContactEvidenceRallySegmentation):
            admission = self.fsm.last_contact_admission
            if admission is not None and admission.frame == c.frame:
                payload["rally_admission"] = asdict(admission)
        # For an unresolved named hitter, retain separately-scored provisional
        # track-episode evidence without asserting a player or team identity.
        lo = w.frame0 - self._buf0
        hi = lo + w.n
        if c.player_id is None and 0 <= lo <= hi <= len(self._participant_frames):
            if (
                self.match_cfg.discipline == "doubles"
                and 0 <= i < len(self._participant_identity_unresolved)
                and self._participant_identity_unresolved[i]
            ):
                payload["participant_hypothesis"] = {
                    "status": "unresolved",
                    "participant_id": None,
                    "track_id": None,
                    "observation_id": None,
                    "reason": "ambiguous_player_association",
                    "policy": ATTRIBUTION_POLICY,
                    "components": {},
                }
            else:
                payload["participant_hypothesis"] = participant_contact_evidence(
                    w,
                    self._participant_frames[lo:hi],
                    c.frame - w.frame0,
                    restrict_target_court=self.match_cfg.discipline == "doubles",
                )
        hypothesis = payload.get("participant_hypothesis")
        if c.evidence is not None and isinstance(hypothesis, dict) and hypothesis.get("status") == "provisional":
            selected = c.evidence.inputs.attribution_target
            independent = hypothesis.get("participant_id")
            if selected != independent:
                hypothesis.update(
                    status="unresolved", participant_id=None, track_id=None, observation_id=None,
                    reason="selected_provider_attribution_abstained" if selected is None
                    else "selected_provider_attribution_disagreement",
                    selected_provider_target=selected, independent_candidate=independent,
                )
        geometry_context = self._participant_geometry_at(c, w)
        if c.model != CONTACT_MODEL and isinstance(payload.get("participant_hypothesis"), dict):
            # This attribution helper is an independent legacy geometry scorer.
            # Label its scores rather than presenting them as the selected
            # provider's motion-reliability evidence.
            payload["participant_hypothesis"]["components_model"] = CONTACT_MODEL
            payload["participant_hypothesis"]["components_scope"] = "independent_participant_attribution"
        if geometry_context is not None:
            payload["participant_geometry_context"] = loads(dumps(asdict(geometry_context), allow_nan=False))
        ev = self._event(
            "contact",
            c.frame,
            c.frame,
            actors=Actors(player_id=c.player_id, track_id=track_id),
            payload=payload,
            confidence=c.p,
            band=ConfidenceBand.PROBABLE if c.p >= 0.6 else ConfidenceBand.UNCERTAIN,
            evidence=(
                Evidence(kind=EvidenceKind.COMPONENT_SCORES, scores=c.components),
                Evidence(kind=EvidenceKind.TRACK_WINDOW, obj="shuttle", frames=(c.frame - 3, c.frame + 3)),
            ),
            model=c.model,
        )
        self._emit([ev])
        prev = self._open_contacts[-1] if self._open_contacts else None
        self._open_contacts.append(_Contact(c, ev))
        if prev is not None and prev.stroke_event is None:
            self._classify(prev, next_frame=c.frame, is_serve=len(self._open_contacts) == 2, receiver=c)

    def _shuttle_around(self, frame: int) -> tuple[Track, int] | None:
        """Processed shuttle track covering ``frame`` and ``frame``'s index in it.

        ``_proc`` is only the *latest* window.  A rally is finalised ``ocr_wait_s`` after it ends (once
        the scoreboard OCR is live), by which time that window has moved past its last contact — a
        negative index there either wraps silently or raises.  Re-derive a window around the frame
        from the dense buffers instead; ``None`` when the frame has left them."""
        if self._proc is not None and 0 <= frame - self._proc0 < len(self._proc):
            return self._proc, frame - self._proc0
        if not self._buf0 <= frame <= self._last_frame:
            return None
        lo = max(self._buf0, frame - self.cfg.context_back)
        w = self._window(lo, min(self._last_frame, frame + self.cfg.lookahead))
        return w.shuttle, frame - lo

    def _post_contact_kinematics(self, frame: int, next_frame: int | None = None) -> tuple[float | None, float | None]:
        """Estimate shuttle velocity from consistent observed positions after contact."""
        located = self._shuttle_around(frame)
        if located is None:
            return None, None
        t, i = located
        next_idx = i + next_frame - frame if next_frame is not None else None
        lo = frame - i
        # Synthetic callers may supply an independent track. Use boundaries
        # only when they can be aligned to retained perception unambiguously.
        breaks = (
            self._segment_breaks(lo, lo + len(t) - 1)
            if self._buf0 <= lo and lo + len(t) - 1 <= self._last_frame
            else None
        )
        return post_contact_motion(
            t.x,
            t.y,
            t.vis,
            t.interp,
            i,
            self.cfg.fps,
            float(self.cfg.frame_height),
            next_contact_idx=next_idx,
            break_before=breaks,
        )

    def _player_at(
        self, pid: str | None, frame: int
    ) -> tuple[np.ndarray | None, np.ndarray | None, tuple[float, float] | None]:
        if pid is None:
            return None, None, None
        i = frame - self._buf0
        if not (0 <= i < len(self._players[pid]["bbox"])):
            return None, None, None
        b = self._players[pid]
        return b["bbox"][i], b["kps"][i], b["court"][i]

    def _admit_stroke_prediction(
        self, prediction: StrokePrediction,
    ) -> tuple[StrokePrediction, dict[str, float] | None]:
        """Canonical class or explicit abstention, independent of score-map order."""
        model = getattr(prediction, "model", None) or self.stroke_clf.name
        scores = getattr(prediction, "probs", None)
        if not isinstance(scores, dict) or not scores or any(
            key not in self.ont.strokes or not isinstance(value, (int, float, np.floating))
            or isinstance(value, bool) or not np.isfinite(value) or not 0 <= value <= 1
            for key, value in scores.items()
        ):
            return StrokePrediction({"unknown": 0.0}, model, "invalid_classifier_output"), None
        # Preserve valid raw support for review when the provider abstained or
        # tied. Lexical order is only for serialization, never an actor/class vote.
        ordered = dict(sorted(scores.items(), key=lambda item: (-item[1], item[0])))
        reason = prediction.abstention_reason
        best = next(iter(ordered.values()))
        if reason is None and sum(value == best for value in ordered.values()) > 1:
            reason = "classifier_top_score_tie"
        if reason is not None:
            return StrokePrediction({"unknown": 0.0}, model, reason), dict(list(ordered.items())[:4])
        return replace(prediction, probs=ordered), None

    def _classify(self, c: _Contact, next_frame: int | None, is_serve: bool, receiver: ContactCandidate | None) -> None:
        cand = c.cand
        # Even an untrusted next-hit link remains an upper bound: its sample
        # must never be used to estimate the preceding shot's outgoing speed.
        motion_next_frame = next_frame
        endpoint = assess_flight_endpoint(receiver.evidence if receiver is not None else None)
        endpoint_frame = next_frame
        endpoint_event = next(
            (item.event.event_id for item in reversed(self._open_contacts) if item.cand is receiver), None
        ) if receiver is not None else None
        if next_frame is not None and not self._same_segment(cand.frame, next_frame):
            next_frame, receiver = None, None
        elif receiver is not None and not self._same_segment(cand.frame, receiver.frame):
            receiver = None
        if (
            receiver is None or next_frame != receiver.frame or next_frame <= cand.frame
            or receiver.evidence is None or receiver.evidence.inputs.frame != receiver.frame
            or endpoint.reliability not in {Reliability.CONFIRMED, Reliability.PROBABLE}
        ):
            next_frame, receiver = None, None
        serve, serve_evidence = self._serve_context(cand.frame, initial=is_serve)
        bbox, _, court_xy = self._player_at(cand.player_id, cand.frame)
        context_source = "named_player" if cand.player_id is not None else None
        index = cand.frame - self._buf0
        current_snapshots = self._participant_frames[index] if 0 <= index < len(self._participant_frames) else {}
        if cand.player_id is not None:
            named = self._players.get(cand.player_id)
            track = named["track_id"][index] if named is not None and 0 <= index < len(named["track_id"]) else None
            matches = [snapshot for snapshot in current_snapshots.values() if snapshot.track_id == track]
            if (
                len(matches) != 1 or matches[0].detector_observed is not True
                or matches[0].detector_matched is not True or not has_target_court_provenance(matches[0])
                or not 0 <= index < len(self._geometry_valid) or not self._geometry_valid[index]
            ):
                bbox, court_xy, context_source = None, None, None
        # A camera cut can withhold P1/P2 identity while two current court
        # observations still support shot geometry. Use that evidence only for
        # classification; never restore names, score slots or credited players.
        singles_context_supported = (
            self.match_cfg.discipline == "singles"
            and 0 <= index < len(self._geometry_valid)
            and self._geometry_valid[index] is True
            and 0 <= index < len(self._participant_identity_unresolved)
            and self._participant_identity_unresolved[index] is False
            and 0 <= index < len(self._participant_visible_counts)
            and self._participant_visible_counts[index] == 2
            and len(current_snapshots) == 2
            and len({snapshot.track_id for snapshot in current_snapshots.values()}) == 2
            and all(
                has_target_court_provenance(snapshot)
                and snapshot.detector_observed is True
                and snapshot.detector_matched is True
                and np.asarray(snapshot.bbox).shape == (4,)
                and np.isfinite(snapshot.bbox).all()
                and snapshot.bbox[2] > snapshot.bbox[0]
                and snapshot.bbox[3] > snapshot.bbox[1]
                for snapshot in current_snapshots.values()
            )
        )
        if cand.player_id is None and (self.match_cfg.discipline == "doubles" or singles_context_supported):
            hypothesis = c.event.payload.get("participant_hypothesis")
            if (
                isinstance(hypothesis, dict)
                and hypothesis.get("status") == "provisional"
                and 0 <= index < len(self._participant_frames)
            ):
                snapshot = self._participant_frames[index].get(hypothesis.get("participant_id"))
                if (
                    snapshot is not None
                    and 0 <= index < len(self._geometry_valid) and self._geometry_valid[index]
                    and 0 <= index < len(self._participant_identity_unresolved)
                    and not self._participant_identity_unresolved[index]
                    and has_target_court_provenance(snapshot)
                    and snapshot.detector_observed is True
                    and snapshot.detector_matched is True
                    and snapshot.track_id == hypothesis.get("track_id")
                    and snapshot.observation_id is not None
                    and snapshot.observation_id == hypothesis.get("observation_id")
                ):
                    if (
                        np.asarray(snapshot.bbox).shape == (4,) and np.isfinite(snapshot.bbox).all()
                        and (snapshot.bbox[2:] > snapshot.bbox[:2]).all()
                    ):
                        bbox = snapshot.bbox
                    if snapshot.court_xy is not None and np.isfinite(snapshot.court_xy).all():
                        court_xy = snapshot.court_xy
                    if bbox is not None or court_xy is not None:
                        context_source = "provisional_track_episode"
        # Revalidate at delayed classification time. A contact's old payload may
        # refer to a detector episode or calibration that has since changed.
        geometry_context = None
        if self.cfg.participant_geometry_policy is not None and cand.player_id is None:
            window = self._window(self._buf0, self._last_frame)
            geometry_context = self._participant_geometry_at(cand, window)
            if geometry_context is not None and geometry_context.estimate is not None and court_xy is None:
                bbox = geometry_context.estimate.bbox_estimate
                court_xy = geometry_context.estimate.court_xy_estimate
                context_source = "detector_bracket_geometry"
        speed, vy = self._post_contact_kinematics(cand.frame, motion_next_frame)
        above_head: bool | None = None
        if bbox is not None and cand.shuttle_xy is not None and context_source != "detector_bracket_geometry":
            above_head = bool(cand.shuttle_xy[1] < bbox[1] + 0.12 * (bbox[3] - bbox[1]))
        flight = (next_frame - cand.frame) / self.cfg.fps if next_frame is not None else None
        hitter_side = None
        if cand.player_id is not None:
            hitter_side = self.state.ends[cand.player_id].value
        elif court_xy is not None and np.isfinite(court_xy).all() and abs(court_xy[1]) > 1e-6:
            # This is a current geometric half, never a team, name or scoring slot.
            hitter_side = "near" if court_xy[1] < 0 else "far"
        ctx = StrokeContext(
            frame=cand.frame,
            player_id=cand.player_id,
            is_serve=serve,
            hitter_court_xy=court_xy,
            speed_after_px_s=speed,
            frame_height_px=float(self.cfg.frame_height),
            flight_time_s=flight,
            vy_after_px_s=vy,
            hitter_side=hitter_side,
            contact_above_head=above_head,
            extra={"flight_endpoint": {
                "candidate_frame": endpoint_frame,
                "event_id": endpoint_event,
                "status": endpoint.reliability.value,
                "reasons": list(endpoint.reasons),
                "used": next_frame is not None,
                "semantics": "supported_endpoint_estimate;not_verified_flight",
            }},
        )
        with trace_frames(c.cand.frame, c.cand.frame), trace_span(
            "stroke_classification", provider=type(self.stroke_clf).__name__,
            contact_event_id=c.event.event_id, endpoint_event_id=endpoint_event,
            endpoint_status=endpoint.reliability.value, supported_endpoint_frame=next_frame,
        ) as execution:
            pred, provider_scores = self._admit_stroke_prediction(self.stroke_clf.predict(ctx))
            execution.update(model=pred.model, top_class=pred.top[0], scores=pred.probs)
        stroke, p = pred.top
        payload: dict[str, Any] = {
            "stroke": stroke,
            "label": self.ont.stroke(stroke).label,
            "probs": dict(sorted(pred.probs.items(), key=lambda kv: (-kv[1], kv[0]))[:4]),
            "is_serve": serve,
            "serve_evidence": serve_evidence,
            "contact_status": "estimated",
            "classification_status": "unknown" if stroke == "unknown" else "estimated",
            "physical_event_status": c.event.payload.get("physical_event_status", "insufficient"),
            "physical_evidence_event_id": c.event.event_id,
            "confidence_semantics": "uncalibrated_heuristic_support"
            if pred.model == RuleStrokeClassifier.name
            else "model_score",
            "hitter_court_xy": list(court_xy) if court_xy else None,
            "speed_px_s": speed,
            "flight_time_s": flight,
            "flight_endpoint": ctx.extra["flight_endpoint"],
            "contact_event_id": c.event.event_id,
            "receiver_id": receiver.player_id if receiver else None,
        }
        if provider_scores is not None:
            payload["abstained_provider_scores"] = provider_scores
        if geometry_context is not None:
            payload["participant_geometry_context"] = loads(dumps(asdict(geometry_context), allow_nan=False))
        if context_source is not None:
            payload["classification_context_source"] = context_source
            if context_source == "provisional_track_episode":
                payload["classification_context_detector_scope"] = "unique_current_person_match"
        if "participant_hypothesis" in c.event.payload:
            payload["participant_hypothesis"] = c.event.payload["participant_hypothesis"]
        if cand.attribution_reason is not None:
            payload["attribution_reason"] = cand.attribution_reason
            payload["attribution_policy"] = ATTRIBUTION_POLICY
        if pred.abstention_reason is not None:
            payload["classification_abstention_reason"] = pred.abstention_reason
        if receiver is not None:
            _, _, rc = self._player_at(receiver.player_id, receiver.frame)
            payload["receiver_court_xy"] = list(rc) if rc else None
            # Retain the legacy field for existing clients, but disclose that
            # these are receiver feet rather than an observed shuttle landing.
            payload["landing_court_xy"] = list(rc) if rc else None
            payload["landing_source"] = "receiver_position"
        comps: dict[str, float] = {}
        if stroke == "smash" or (
            stroke != "unknown" and pred.model == RuleStrokeClassifier.name and pred.probs.get("smash", 0.0) > 0.3
        ):
            jf = self._jump_features(cand.player_id, cand.frame)
            sa = assess_smash(pred.probs.get("smash", 0.0), speed, float(self.cfg.frame_height), above_head, jf)
            payload["p_smash"] = round(sa.p_smash, 3)
            comps = {k: round(v, 4) for k, v in sa.components.items()}
            if sa.p_smash >= 0.5:
                stroke, p = "smash", max(p, sa.p_smash)
                payload["stroke"], payload["label"] = "smash", self.ont.stroke("smash").label
                if sa.p_jump is not None:
                    payload["p_jump"] = round(sa.p_jump, 3)
                    if sa.p_jump >= 0.5:
                        payload["subtype"] = "jump_smash"
                        payload["label"] = self.ont.subtypes["jump_smash"]["label"]
        margin = pred.margin
        conf = None if stroke == "unknown" else float(min(p, 0.99))
        band = self.ont.band(conf)
        if margin < 0.15 and band is ConfidenceBand.CONFIRMED:
            band = ConfidenceBand.PROBABLE
        ev = self._event(
            "stroke",
            cand.frame,
            cand.frame,
            actors=Actors(
                player_id=cand.player_id,
                track_id=c.event.actors.track_id,
                opponent_id=_OPPONENT.get(cand.player_id or ""),
            ),
            payload=payload,
            confidence=conf,
            band=band,
            evidence=(
                Evidence(kind=EvidenceKind.EVENT, event_id=c.event.event_id),
                Evidence(kind=EvidenceKind.COMPONENT_SCORES, scores=comps or {"margin": round(margin, 4)}),
            )
            + (
                (
                    Evidence(
                        kind=EvidenceKind.POSE,
                        frames=(
                            cand.evidence.inputs.pose_observation_frames[0],
                            cand.evidence.inputs.pose_observation_frames[-1],
                        ),
                    ),
                )
                if cand.evidence is not None and cand.evidence.inputs.pose_observation_frames
                else ()
            ),
            model=pred.model,
            status=EventStatus.CONFIRMED,
        )
        c.stroke_event = ev
        confirmed_contact = c.event.correct(
            status=EventStatus.CONFIRMED, payload={**c.event.payload, "stroke_event_id": ev.event_id}
        )
        c.event = confirmed_contact
        self._emit([ev, confirmed_contact])
        # CONFIRMED is the finalized ledger lifecycle, not visual proof of
        # racket contact; contact_status and the heuristic method stay explicit.

    def _serve_context(self, frame: int, *, initial: bool) -> tuple[bool | None, dict[str, Any]]:
        """Qualify an initial hit without assuming that a segment starts at serve.

        Incoming observed motion establishes that play was already underway.
        Otherwise a stationary diagonal service formation over 0.6 seconds is
        supporting evidence only, never verified service or official play.
        Doubles/anonymous formations remain unresolved until their roles are
        supported; subsequent hits can still receive ordinary shot estimates.
        """
        evidence: dict[str, Any] = {"method": "service_context_v1", "status": "not_initial"}
        if not initial:
            return False, evidence
        end = frame - self._buf0
        length = max(3, round(0.6 * self.cfg.fps))
        start = end - length
        if start < 0 or end > len(self._svis):
            return None, {**evidence, "status": "unknown", "reason": "insufficient_precontact_context"}
        if not self._same_segment(frame - length, frame):
            return None, {**evidence, "status": "unknown", "reason": "discontinuous_precontact_context"}
        # Exclude the immediate contact-scoring neighbourhood. Two consecutive
        # moving steps are observed incoming flight, even after an FSM gap/cut.
        moving = 0
        for i in range(start + 1, max(start + 1, end - 3)):
            if (
                self._svis[i - 1]
                and self._svis[i]
                and self._temporal_valid[i - 1]
                and self._temporal_valid[i]
                and np.hypot(self._sx[i] - self._sx[i - 1], self._sy[i] - self._sy[i - 1]) > 3
            ):
                moving += 1
                if moving >= 2:
                    return False, {**evidence, "status": "nonserve", "reason": "observed_incoming_flight"}
            else:
                moving = 0
        if (
            self.match_cfg.discipline != "singles"
            or not all(self._geometry_valid[start:end])
            or any(self._replay[start:end])
            or len(set(self._shot[start : end + 1])) != 1
        ):
            return None, {**evidence, "status": "unknown", "reason": "unsupported_service_formation"}
        positions: dict[str, tuple[float, float]] = {}
        for pid, buf in self._players.items():
            points = buf["court"][start:end]
            ids = buf["track_id"][start:end]
            if (
                len(points) != length
                or any(p is None for p in points)
                or any(t is None for t in ids)
                or len(set(ids)) != 1
            ):
                return None, {**evidence, "status": "unknown", "reason": "incomplete_player_history"}
            xy = np.asarray(points, dtype=float)
            if (
                not np.isfinite(xy).all()
                or np.linalg.norm(np.percentile(xy, 90, axis=0) - np.percentile(xy, 10, axis=0))
                > self.cfg.phase.still_max_m
            ):
                return None, {**evidence, "status": "unknown", "reason": "players_not_stationary"}
            positions[pid] = tuple(np.median(xy, axis=0))
        if not serve_formation(positions.get("P1"), positions.get("P2"), self.cfg.phase.court_tol_m):
            return None, {**evidence, "status": "unknown", "reason": "unsupported_service_formation"}
        return True, {
            **evidence,
            "status": "estimated",
            "reason": "stationary_diagonal_formation",
            "observed_history_s": length / self.cfg.fps,
        }

    def _jump_features(self, pid: str | None, frame: int) -> dict[str, float] | None:
        if pid is None:
            return None
        lo = frame - max(1, round(22 * self.cfg.fps / 30))
        hi = frame + max(1, round(8 * self.cfg.fps / 30))
        a, b = lo - self._buf0, hi - self._buf0
        buf = self._players[pid]
        if a < 0 or b > len(buf["kps"]):
            return None
        if not self._same_segment(lo, hi - 1) or not all(self._geometry_valid[a:b]) or any(self._replay[a:b]):
            return None
        n = b - a
        ank = np.full((n, 2), np.nan)
        hips = np.full(n, np.nan)
        hts = np.full(n, np.nan)
        episodes: set[tuple[int, str]] = set()
        for i in range(n):
            k = buf["kps"][a + i]
            bb = buf["bbox"][a + i]
            if k is None or bb is None:
                continue
            source = a + i
            tid = buf["track_id"][source]
            snapshots = self._participant_frames[source] if source < len(self._participant_frames) else {}
            matches = [s for s in snapshots.values() if s.track_id == tid]
            joints = np.asarray(k)[[KP.L_ANKLE, KP.R_ANKLE, KP.L_HIP, KP.R_HIP]]
            if (
                len(matches) != 1 or matches[0].pose_frame_idx != self._buf0 + source
                or matches[0].detector_matched is not True or matches[0].detector_observed is not True
                or matches[0].track_id < 0 or matches[0].observation_id is None
                or not np.isfinite(joints).all() or not (joints[:, 2] >= 0.3).all()
                or not np.isfinite(bb).all() or bb[3] <= bb[1]
            ):
                continue
            episodes.add((matches[0].track_id, matches[0].observation_id))
            ank[i] = (k[KP.L_ANKLE, 1], k[KP.R_ANKLE, 1])
            hips[i] = (k[KP.L_HIP, 1] + k[KP.R_HIP, 1]) / 2
            hts[i] = bb[3] - bb[1]
        if len(episodes) != 1 or np.isnan(hips).mean() > 0.5:
            return None
        return jump_features(ank, hips, hts, frame - lo, fps=self.cfg.fps)

    # ================================================================== rally end → point
    @contextmanager
    def _score_transaction(self) -> Iterator[None]:
        """Commit a score decision and its projections together, including retries.

        Perception buffers are outside this unit of work. Only scoring bookkeeping
        is restored on failure; subscribers see events after the SQLite commit.
        The engine lock also protects rollback after a failed commit.
        """
        with self._score_lock:
            if self._score_transaction_depth:
                yield
                return
            saved = None
            provider_checkpoints = [
                (provider, provider.checkpoint()) for provider in self._transactional_components.values()
            ]
            try:
                with self.store.transaction():
                    saved = deepcopy(
                        {
                            name: getattr(self, name)
                            for name in (
                                "state",
                                "_base_state",
                                "phase",
                                "_rallies",
                                "_pending",
                                "ocr",
                                "_last_rally_end",
                                "_seed_checked",
                            )
                        }
                    )
                    self._score_transaction_depth = 1
                    try:
                        yield
                    finally:
                        self._score_transaction_depth = 0
            except BaseException:
                if saved is not None:
                    for name, value in saved.items():
                        setattr(self, name, value)
                for provider, checkpoint in provider_checkpoints:
                    provider.restore(checkpoint)
                raise
            finally:
                self._score_transaction_depth = 0

    def _finalize_pending(self, frontier: int) -> None:
        with self._score_lock:
            wait = int(self.cfg.ocr_wait_s * self.cfg.fps) if self._ocr_seen else 0
            ready = sorted(
                (p for p in self._pending if frontier >= p.seg.end + wait), key=lambda p: (p.seg.start, p.seg.end)
            )
            if not ready:
                return
            with self._score_transaction():
                ambiguous = self._ambiguous_pending_transitions(ready, wait)
                for p in ready:
                    self._finalize_rally(p, until=p.seg.end + wait, ambiguous_transitions=ambiguous)
                    self._pending.remove(p)
                # Reconcile all completed candidates before any seed/refold.
                # A partial batch must never make a shared increment look unique.
                self._reconcile_late_scores(frontier)
                if not ambiguous:
                    self._maybe_seed_from_board()

    def _ambiguous_pending_transitions(
        self, pending: list[_PendingRally], wait: int, *, until: int | None = None
    ) -> frozenset[str]:
        groups: dict[str, set[str]] = {}
        if until is None:
            until = max(item.seg.end + wait for item in pending)
        intervals = [(item.seg.start, item.seg.end, None) for item in self._pending]
        intervals.extend(
            (r.record.start, r.record.end, r.override)
            for r in self._rallies
            if r.point is None
            and not r.decision_missing
            and self._rally_format_known(r)
            and r.rally_end.payload.get("winner_source") != "human"
        )
        for start, end, override in intervals:
            ref = self.ocr.source_transition(start, end, until, int(30 * self.cfg.fps))
            if ref is None or not self._source_interval_eligible(start, end, override):
                continue
            winner, source = self.ocr.winner_from_ocr(
                dict(self.state.score),
                start,
                end,
                until,
                None,
                int(30 * self.cfg.fps),
            )
            if source == "ocr" and winner in PLAYERS:
                groups.setdefault(ref.transition_id, set()).add(self._score_transition_owner(start, end))
        return frozenset(key for key, owners in groups.items() if len(owners) > 1)

    def _finalize_rally(
        self,
        p: _PendingRally,
        until: int,
        *,
        ambiguous_transitions: frozenset[str] = frozenset(),
    ) -> None:
        with self._score_transaction():
            if any(r.record.start == p.seg.start and r.record.end == p.seg.end for r in self._rallies):
                return  # the same observation interval was already decided
            self._finalize_rally_once(p, until, ambiguous_transitions)

    def _finalize_rally_once(
        self,
        p: _PendingRally,
        until: int,
        ambiguous_transitions: frozenset[str] = frozenset(),
    ) -> None:
        seg = p.seg
        # classify the last stroke (no next contact) before deciding the rally
        if p.contacts and p.contacts[-1].stroke_event is None:
            self._classify(p.contacts[-1], next_frame=None, is_serve=len(p.contacts) == 1, receiver=None)
        outcome, fault, check, conf_s = self._outcome(seg)
        before = self.state
        geometry_winner: str | None = None
        if fault in ("near", "far") and not self._multi_person_identity_ambiguous:
            loser = next(pid for pid, e in before.ends.items() if e.value == fault)
            geometry_winner = other(loser)  # type: ignore[arg-type]
        evidence = self._phase_evidence(seg, until)
        phase_before = self.phase.phase
        decision = self.phase.decide(seg.start, evidence, end=seg.end, match_finished=before.finished)
        observed, source = self.ocr.winner_from_ocr(
            dict(before.score), seg.start, seg.end, until, geometry_winner, lookback=int(30 * self.cfg.fps)
        )
        source_transition = self.ocr.source_transition(seg.start, seg.end, until, lookback=int(30 * self.cfg.fps))
        self._last_rally_end = seg.end
        format_known = self._format_known_for(seg)
        winner = observed if decision.official and format_known else None
        association = "candidate" if source_transition is not None else "unavailable"
        if source_transition is not None and source_transition.after_frames[0] < seg.start:
            association = "source_transition_before_rally"
        if winner in PLAYERS and source == "ocr" and not before.finished:
            if source_transition is None:
                winner, association = None, "missing_source_transition"
            elif source_transition.after_frames[0] < seg.start:
                winner, association = None, "source_transition_before_rally"
            elif source_transition.transition_id in ambiguous_transitions:
                winner, association = None, "ambiguous_rally_association"
            elif (sequence_status := self._source_score_sequence_status(source_transition, winner, before)) is not None:
                winner, association = None, sequence_status
            elif self.ocr.claim_transition(source_transition, self._score_transition_owner(seg.start, seg.end)):
                association = "claimed"
            else:
                winner, association = None, "claimed_by_another_rally"
        if not format_known:
            association = "match_format_unknown"
        loser_pid = other(winner) if winner in ("P1", "P2") else None  # type: ignore[arg-type]
        shots = [
            {
                **(c.stroke_event.payload if c.stroke_event else {}),
                "event_id": c.stroke_event.event_id if c.stroke_event else None,
                "frame": c.cand.frame,
                "player_id": c.cand.player_id,
                "stroke": c.stroke_event.payload.get("stroke") if c.stroke_event else "unknown",
                "subtype": c.stroke_event.payload.get("subtype") if c.stroke_event else None,
                "is_serve": c.stroke_event.payload.get("is_serve") if c.stroke_event else False,
            }
            for c in p.contacts
        ]
        rally_no = before.rally_no + 1 if decision.official else None
        conf = 0.97 if source == "ocr" else conf_s
        rally_end = self._event(
            "rally_end",
            seg.start,
            seg.end,
            payload={
                "rally_no": rally_no,
                "serve_frame": next((s["frame"] for s in shots if s.get("is_serve") is True), None),
                "initial_contact_frame": seg.serve_frame,
                "end_reason": seg.reason,
                "outcome": outcome,
                "fault_side": fault,
                "winner": winner,
                "loser": loser_pid,
                "observed_winner": observed,
                "winner_source": source,
                "score_transition_policy": _SCORE_TRANSITION_POLICY,
                "score_transition": source_transition.to_public() if source_transition is not None else None,
                "score_transition_status": association,
                "match_format_known": format_known,
                "match_format": self.match_cfg.discipline if format_known else "unknown",
                "match_format_policy": "rally_bound_format_v2",
                "rally_admission": p.admission,
                "rule_check": check,
                "n_shots": len(shots),
                "shots": shots,
                "rally_start_event_id": p.start_event.event_id if p.start_event else None,
                "duration_s": round((seg.end - seg.start + 1) / self.cfg.fps, 2),
                **self._phase_payload(decision, evidence, None),
            },
            confidence=conf if winner else 0.2,
            evidence=(
                Evidence(
                    kind=EvidenceKind.TRACK_WINDOW,
                    obj="shuttle",
                    frames=(max(seg.start, seg.end - int(3 * self.cfg.fps)), seg.end),
                ),
                Evidence(kind=EvidenceKind.SCORE_OCR if source == "ocr" else EvidenceKind.COURT, note=source),
                *self._source_score_evidence(source_transition),
            ),
            model="rally_outcome_v1",
            status=EventStatus.CONFIRMED,
        )
        self._emit([rally_end])
        if decision.phase is not phase_before:
            self._emit_phase(decision, phase_before, seg.start, rally_end.event_id)
        record = RallyRecord(
            rally_id=rally_end.event_id,
            rally_no=rally_no or 0,
            start=seg.start,
            end=seg.end,
            winner=winner,
            loser=loser_pid,
            outcome=outcome,
            shots=shots,
            score_after=dict(before.score),
            game_no=before.game_no,
            flags_before=before.flags(self.match_cfg),
            duration_s=(seg.end - seg.start + 1) / self.cfg.fps,
            official=decision.official,
        )
        if decision.official:
            # Accept shots only when their rally is accepted as official play.
            for c in p.contacts:
                if c.stroke_event is not None:
                    self.analytics.on_stroke(c.stroke_event)
        point: Event | None = None
        transitions: list[Event] = []
        if winner in ("P1", "P2") and not before.finished:
            res = self.score_rules.apply(before, winner, self.match_cfg)  # type: ignore[arg-type]
            point, transitions = self._point_events(res, rally_end, seg, source)
            self.state = res.after
            record.score_after = self._score_after(res)
            record.score_available = True
            self.store.put_state(
                StateSnapshot(
                    session_id=self.session_id,
                    frame_idx=seg.end,
                    state=self.state.to_public(self.match_cfg),
                    event_seq=point.seq,
                )
            )
        presence = self._presence(seg)
        if decision.official:
            for pid, pts in presence.items():
                self.analytics.on_presence(pid, pts)
        self.analytics.on_rally(record)
        self._rallies.append(
            _RallyEvents(
                rally_end, point, transitions, record, geometry_winner, outcome, evidence, observed, None, presence
            )
        )
        if not decision.official:
            return
        h = self.analytics.score_rally(record)
        if h.score >= self.cfg.highlight_min_score:
            self._emit(
                [
                    self._event(
                        "highlight",
                        seg.start,
                        seg.end,
                        actors=Actors(player_id=h.player),
                        payload=h.to_public(),
                        confidence=None,
                        model="highlight_mmr_v1",
                        status=EventStatus.CONFIRMED,
                        evidence=tuple(Evidence(kind=EvidenceKind.EVENT, event_id=eid) for eid in h.evidence_ids),
                    )
                ]
            )

    # ================================================================== match phase
    def _phase_evidence(self, seg: RallySegment, until: int) -> RallyEvidence:
        """Evidence for "was this rally official play?" (see :mod:`bai_badminton.events.match_phase`)."""
        ph, fps = self.cfg.phase, self.cfg.fps
        if seg.start < self._buf0:
            # A motion-only exchange can outlast the bounded dense buffer.
            # Its retained terminal evidence cannot reconstruct serve context.
            return RallyEvidence(
                calibrated=False,
                gap_s=(seg.start - self._last_rally_end) / fps if self._last_rally_end is not None else None,
                scoreboard=self.ocr.board_change(seg.start, seg.end, until, lookback=int(30 * fps)),
            )
        lo = max(self._buf0, seg.start - int(ph.still_window_s * fps))
        # A formation from another coordinate context cannot establish a serve.
        boundaries = self._segment_breaks(lo, seg.start)
        if boundaries.any():
            lo += int(np.flatnonzero(boundaries)[-1])
        a, b = lo - self._buf0, seg.start - self._buf0 + 1
        pos: dict[str, tuple[float, float]] = {}
        spread: list[float] = []
        for pid in PLAYERS:
            pts = [c for c in self._players[pid]["court"][a:b] if c is not None]
            if len(pts) < max(2, (b - a) // 3):
                continue
            arr = np.asarray(pts, dtype=float)
            med = np.median(arr, axis=0)
            pos[pid] = (float(med[0]), float(med[1]))
            # robust extent of the feet track (detector jitter on the far player is large)
            spread.append(float(np.linalg.norm(np.percentile(arr, 90, axis=0) - np.percentile(arr, 10, axis=0))))
        both = len(pos) == 2
        cut_lo = max(self._buf0, seg.start - int(ph.post_cut_s * fps)) - self._buf0
        recent_shots = {*self._shot[cut_lo : b - 1], self._shot_at(seg.start)}
        return RallyEvidence(
            calibrated=(
                0 <= seg.start - self._buf0 < len(self._geometry_valid) and self._geometry_valid[seg.start - self._buf0]
            ),
            formation=serve_formation(pos.get("P1"), pos.get("P2"), ph.court_tol_m) if both else None,
            still=all(x <= ph.still_max_m for x in spread) if both else None,
            gap_s=(seg.start - self._last_rally_end) / fps if self._last_rally_end is not None else None,
            after_cut=(
                any(self._replay[cut_lo : b - 1])
                or len(recent_shots) > 1
                or bool(self._segment_breaks(self._buf0 + cut_lo, seg.start).any())
            ),
            scoreboard=self.ocr.board_change(seg.start, seg.end, until, lookback=int(30 * fps)),
        )

    def _phase_payload(
        self, d: PhaseDecision, ev: RallyEvidence, override: bool | None, *, policy: str | None = None
    ) -> dict[str, Any]:
        if policy is None:
            policy = "legacy_heuristic_v1" if self.cfg.phase.allow_heuristic_official else "evidence_required_v1"
        return {
            "phase_policy": policy,
            "official": d.official,
            "phase": d.phase.value,
            "phase_reason": d.reason,
            "phase_basis": d.basis,
            "phase_evidence": ev.to_public(),
            "phase_override": override,
        }

    def _emit_phase(self, d: PhaseDecision, previous: Phase, frame: int, rally_event_id: str | None) -> None:
        self._emit(
            [
                self._event(
                    "match_phase",
                    frame,
                    frame,
                    payload={
                        "phase": d.phase.value,
                        "previous": previous.value,
                        "reason": d.reason,
                        "basis": d.basis,
                        "rally_event_id": rally_event_id,
                    },
                    confidence=1.0 if d.basis in ("human", "scoreboard") else 0.7,
                    model="match_phase_v1",
                    status=EventStatus.CONFIRMED,
                )
            ]
        )

    def _maybe_seed_from_board(self) -> None:
        """Video starting mid-game: once the scoreboard rows are mapped to players, take the score
        before the first official rally from the board instead of assuming 0-0, and re-fold.

        Only the current game's points are known (not earlier games or the server), so the match
        state is a partial observation; the ``match_phase`` event records the basis."""
        with self._score_transaction():
            self._seed_from_board()

    def _seed_from_board(self) -> None:
        if self._seed_checked or self.ocr.row_map is None or not self.cfg.match_format_known:
            return
        first = next((r for r in self._rallies if r.record.official and self._rally_format_known(r)), None)
        if first is None:
            return
        self._seed_checked = True
        ref = ScoreTransitionRef.from_public(first.rally_end.payload.get("score_transition"))
        reading = (
            next((item for item in self.ocr.readings if item.frame_idx == ref.before_frames[1]), None)
            if ref is not None and ref.before_frames[0] < first.record.start
            else self.ocr.stable_reading_before(first.record.start, first.record.start - int(30 * self.cfg.fps))
        )
        if reading is None:
            return
        mapping = self.ocr.mapping_at(reading)
        val = (reading.rows[0][1], reading.rows[1][1])
        cfg = self.match_cfg
        if mapping is None or val == (0, 0) or max(val) >= cfg.point_cap:
            return
        hi, lo = max(val), min(val)
        if hi >= cfg.points_to_win and hi - lo >= 2:
            return  # a finished game's score: not a starting point
        score = {mapping[0]: val[0], mapping[1]: val[1]}
        self._base_state = self._base_state.model_copy(update={"score": score, "server_known": False})
        f = first.record.start
        seed = self._emit(
            [
                self._event(
                    "match_phase",
                    f,
                    f,
                    payload={
                        "phase": self.phase.phase.value,
                        "basis": "scoreboard",
                        "reason": "video starts mid-game: starting score read from the scoreboard",
                        "base_state": self._base_state.model_dump(mode="json"),
                        "state_after": self._base_state.to_public(cfg),
                        "server_known": False,
                    },
                    confidence=0.9,
                    model="score_ocr",
                    status=EventStatus.CONFIRMED,
                )
            ]
        )[0]
        self.store.put_state(
            StateSnapshot(
                session_id=self.session_id,
                frame_idx=f,
                state=self._base_state.to_public(cfg),
                event_seq=seed.seq,
            )
        )
        self._refold(self._prov("score_ocr"), force=True)

    @staticmethod
    def _score_after(res: RallyResult) -> dict[str, int]:
        if Transition.GAME_END in res.transitions:
            g = res.after.completed_games[-1]
            return {"P1": g[0], "P2": g[1]}
        return dict(res.after.score)

    def _format_known_for(self, seg: RallySegment) -> bool:
        """Rules are eligible only if known throughout this observation interval."""
        return (
            self.cfg.match_format_known and self._format_known_from is not None and seg.start >= self._format_known_from
        )

    def _outcome(self, seg: RallySegment) -> tuple[str, str, str, float]:
        with trace_frames(seg.start, seg.end), trace_span(
            "rally_outcome", provider=type(self.outcome_inference).__name__, terminal_reason=seg.reason,
        ) as execution:
            result = self._infer_outcome(seg)
            execution.update(outcome=result[0], fault=result[1], reason=result[2], heuristic_support=result[3])
            return result

    def _infer_outcome(self, seg: RallySegment) -> tuple[str, str, str, float]:
        if not self._format_known_for(seg):
            return Outcome.UNKNOWN.value, "unknown", "match_format_unknown", 0.2
        # A camera cut or EOF closes our observation interval, not the rally.
        # Applying landing/extrapolation heuristics to an airborne shuttle
        # invents a winner. OCR and reviewers can still resolve the outcome.
        if seg.reason in ("cut", "flush"):
            return Outcome.UNKNOWN.value, "unknown", "incomplete_rally", 0.2

        index = seg.end - self._buf0
        calib = self._frame_calib[index] if 0 <= index < len(self._frame_calib) else None
        if calib is None or self._proc is None:
            return Outcome.UNKNOWN.value, "unknown", "uncalibrated", 0.2
        # The FSM marks the *start* of the end condition (first stationary / invisible frame);
        # the outcome cascade must also see the shuttle at rest on the floor (CHECK 0), as the
        # legacy pipeline did with its stop-frame end times.
        settle = self.fsm.params.stationary_window if seg.reason == "stationary" else 3
        end = min(self._last_frame, seg.end + settle)
        lo = max(self._buf0, seg.start, end - int(3.5 * self.cfg.fps))
        a, b = lo - self._buf0, end - self._buf0 + 1
        if (
            a < 0
            or b > len(self._geometry_valid)
            or not all(self._geometry_valid[a:b])
            or not self._same_segment(lo, end)
        ):
            return Outcome.UNKNOWN.value, "unknown", "invalid_court_geometry", 0.2
        w = self._window(lo, end)
        observed = w.shuttle.vis & ~w.shuttle.interp & np.isfinite(w.shuttle.conf) & (w.shuttle.conf >= 0.5)
        terminal = np.flatnonzero(observed)[-4:]
        # Disappearance closes an observation interval, not a sporting point.
        # A projected in/out location or extrapolated flight is diagnostic only.
        # Accept geometric scoring only with consecutive observed rest samples;
        # interpolated positions cannot establish that the shuttle landed.
        if (
            len(terminal) < 4
            or not (np.diff(terminal) == 1).all()
            or not (
                np.hypot(np.diff(w.shuttle.x[terminal]), np.diff(w.shuttle.y[terminal])) < 15.0 / self.cfg.fps
            ).all()
        ):
            return Outcome.UNKNOWN.value, "unknown", "terminal_not_observed", 0.2
        result = self.outcome_inference.predict(OutcomeInput(w, observed, end, calib.geometry, self.cfg.fps))
        return result.outcome, result.fault, result.check, result.confidence

    def _shot_at(self, frame: int) -> int:
        i = frame - self._buf0
        return self._shot[i] if 0 <= i < len(self._shot) else 0

    def _presence(self, seg: RallySegment) -> dict[str, list[tuple[float, float]]]:
        a, b = max(0, seg.start - self._buf0), max(0, seg.end - self._buf0 + 1)
        out = {}
        for pid, buf in self._players.items():
            pts = [c for c in buf["court"][a:b] if c is not None]
            if pts:
                out[pid] = pts
        return out

    @staticmethod
    def _source_score_evidence(ref: ScoreTransitionRef | None) -> tuple[Evidence, ...]:
        if ref is None:
            return ()
        return (
            Evidence(
                kind=EvidenceKind.SCORE_OCR,
                frames=ref.before_frames,
                note="Corroborated source board before the observed increment.",
            ),
            Evidence(
                kind=EvidenceKind.SCORE_OCR,
                frames=ref.after_frames,
                note="Corroborated source board after the observed increment; raw evidence may conflict with review.",
            ),
        )

    @classmethod
    def _updated_score_evidence(cls, evidence: tuple[Evidence, ...], payload: dict[str, Any]) -> tuple[Evidence, ...]:
        ref = ScoreTransitionRef.from_public(payload.get("score_transition"))
        if ref is None:
            return evidence
        return tuple(item for item in evidence if item.kind is not EvidenceKind.SCORE_OCR) + cls._source_score_evidence(
            ref
        )

    def _point_events(
        self, res: RallyResult, rally_end: Event, seg: RallySegment, source: str
    ) -> tuple[Event, list[Event]]:
        cfg = self.match_cfg
        f = seg.end
        source_evidence: tuple[Evidence, ...] = ()
        if (
            rally_end.payload.get("winner_source") == "ocr"
            and rally_end.payload.get("score_transition_status") == "claimed"
            and rally_end.payload.get("observed_winner") == res.winner
        ):
            source_evidence = self._source_score_evidence(
                ScoreTransitionRef.from_public(rally_end.payload.get("score_transition"))
            )
        point = self._event(
            "point",
            f,
            f,
            actors=Actors(player_id=res.winner, opponent_id=other(res.winner)),
            payload={
                "winner": res.winner,
                "rally_no": res.after.rally_no,
                "state_before": res.before.to_public(cfg),
                "state_after": res.after.to_public(cfg),
                "flags_before": res.before.flags(cfg),
                "transitions": [t.value for t in res.transitions],
                "game_point_saved": res.game_point_saved,
                "source": source,
                "match_format_known": rally_end.payload.get("match_format_known", True),
                "match_format": rally_end.payload.get("match_format", cfg.discipline),
            },
            confidence=rally_end.confidence,
            evidence=(Evidence(kind=EvidenceKind.EVENT, event_id=rally_end.event_id), *source_evidence),
            model="bwf_rules_v1",
            status=EventStatus.CONFIRMED,
            parent_id=rally_end.event_id,
        )
        out = [point]
        for t in res.transitions:
            if t is Transition.POINT:
                continue
            payload: dict[str, Any] = {"rally_no": res.after.rally_no}
            if t is Transition.GAME_END:
                payload.update(
                    {"game_no": res.before.game_no, "winner": res.winner, "score": list(res.after.completed_games[-1])}
                )
            elif t is Transition.MATCH_END:
                payload.update({"winner": res.winner, "games": [list(g) for g in res.after.completed_games]})
            elif t is Transition.SIDE_SWITCH:
                payload.update({"ends": {k: v.value for k, v in res.after.ends.items()}})
            elif t is Transition.INTERVAL:
                payload.update({"kind": "between_games" if Transition.GAME_END in res.transitions else "mid_game"})
            out.append(
                self._event(
                    t.value,
                    f,
                    f,
                    payload=payload,
                    confidence=point.confidence,
                    model="bwf_rules_v1",
                    status=EventStatus.CONFIRMED,
                    parent_id=point.event_id,
                )
            )
        appended = self._emit(out)
        return appended[0], appended[1:]

    # ================================================================== corrections
    def correct_rally_winner(self, rally_event_id: str, winner: str, provenance: Provenance) -> list[Event]:
        """Human (or OCR) correction of a rally winner: re-fold the match from that rally.

        Naming a winner says the rally was played for a point, so it also marks it official."""
        with self._score_transaction():
            idx = self._rally_index(rally_event_id)
            r = self._rallies[idx]
            if (
                r.rally_end.status is EventStatus.HUMAN_VERIFIED
                and r.observed_winner == winner
                and r.rally_end.payload.get("winner") == winner
                and r.override is True
                and not r.decision_missing
            ):
                return []
            r.observed_winner, r.override, r.decision_missing = winner, True, False
            return self._refold(provenance, human={idx: {"winner_source": "human"}})

    def set_rally_official(self, rally_event_id: str, official: bool, provenance: Provenance) -> list[Event]:
        """Reviewer decision that a rally was (or was not) official play; re-scores what follows."""
        with self._score_transaction():
            idx = self._rally_index(rally_event_id)
            self._rallies[idx].override = official
            self._rallies[idx].decision_missing = False
            return self._refold(provenance, human={idx: {}})

    def set_match_start(self, frame: int | None, provenance: Provenance) -> list[Event]:
        """Reviewer marker: rallies starting at/after ``frame`` are the match, earlier ones are not
        (``None`` removes the marker). Recorded as a human-verified ``match_phase`` event so it
        survives a re-analysis."""
        with self._score_transaction():
            return self._set_match_start(frame, provenance)

    def _set_match_start(self, frame: int | None, provenance: Provenance) -> list[Event]:
        self.phase.match_start_frame = frame
        f = max(frame or 0, 0)
        marker = self._event(
            "match_phase",
            f,
            f,
            payload={"marker": "match_start", "frame": frame, "phase": "match_play", "basis": "human"},
            confidence=1.0,
            model="human",
            status=EventStatus.HUMAN_VERIFIED,
        )
        out = self._emit([marker.model_copy(update={"provenance": provenance})])
        return out + self._refold(provenance)

    def set_reviewed_match_intervals(
        self, intervals: list[tuple[int, int]] | None, provenance: Provenance
    ) -> list[Event]:
        """Set inclusive human-reviewed match windows; None removes this policy."""
        with self._score_transaction():
            return self._set_reviewed_match_intervals(intervals, provenance)

    def _set_reviewed_match_intervals(
        self, intervals: list[tuple[int, int]] | None, provenance: Provenance
    ) -> list[Event]:
        self.phase.set_reviewed_intervals(intervals)
        value = self.phase.reviewed_intervals
        frame = value[0][0] if value else 0
        marker = self._event(
            "match_phase",
            frame,
            frame,
            payload={"marker": "reviewed_intervals", "intervals": value, "basis": "human"},
            confidence=1.0,
            model="human",
            status=EventStatus.HUMAN_VERIFIED,
        )
        out = self._emit([marker.model_copy(update={"provenance": provenance})])
        return out + self._refold(provenance)

    def _rally_index(self, rally_event_id: str) -> int:
        for i, r in enumerate(self._rallies):
            if rally_event_id == r.rally_end.event_id or rally_event_id in self._lineage(r.rally_end):
                return i
        raise KeyError(rally_event_id)

    def _lineage(self, ev: Event) -> set[str]:
        from bai_badminton.analytics.rebuild import lineage_ids

        return set(lineage_ids(self.store, ev))

    def _refold(
        self, provenance: Provenance, human: dict[int, dict[str, Any]] | None = None, *, force: bool = False
    ) -> list[Event]:
        """Re-decide every rally's phase and re-fold the score; re-emit only what changed.

        Rallies before the first change keep their events; from the first change on, points and
        transitions are retracted and regenerated (the score after it may differ)."""
        with self._score_transaction():
            return self._refold_once(provenance, human, force=force)

    def _source_score_sequence_status(
        self,
        ref: ScoreTransitionRef,
        winner: str,
        before: MatchState,
    ) -> str | None:
        """A distinct board run must advance the anchored score, not replay it.

        Canonical source rows are sorted by competitor name, not score slot.
        The uniquely changed row belongs to the already resolved source winner;
        this binds both before-values without assuming a row/player order.
        """
        if winner not in PLAYERS:
            return "score_sequence_conflict"
        changed = [index for index in range(2) if ref.after_rows[index][1] == ref.before_rows[index][1] + 1]
        if len(changed) != 1:
            return "score_sequence_conflict"
        index = changed[0]
        expected = {winner: ref.before_rows[index][1], other(winner): ref.before_rows[1 - index][1]}
        if expected == dict(before.score):
            return None
        # The first official observation may legitimately start mid-game. The
        # existing corroborated seed/refold establishes its base; never use
        # this exception after any point has advanced the current fold.
        if not self._seed_checked and before.rally_no == 0 and self._base_state.rally_no == 0:
            return None
        if all(expected[player] <= before.score[player] for player in PLAYERS):
            return "source_score_regression"
        if all(expected[player] >= before.score[player] for player in PLAYERS):
            return "source_score_gap"
        return "score_sequence_conflict"

    @staticmethod
    def _score_transition_owner(start: int, end: int) -> str:
        return f"rally:{start}:{end}"

    @staticmethod
    def _rally_format_known(rally: _RallyEvents) -> bool:
        # Legacy records predate format inference and retain their original
        # configured policy. A later epoch never confirms an earlier unknown.
        return rally.rally_end.payload.get("match_format_known", True) is True

    def _source_owners_for_refold(self, human: dict[int, dict[str, Any]]) -> dict[str, str | None]:
        """Keep a still-eligible accepted association; otherwise require uniqueness.

        Activity review can resolve a previously ambiguous group. Broadening
        activity eligibility does not move a supported source increment to the
        first chronological candidate.
        """
        groups: dict[str, list[tuple[str, bool]]] = {}
        tracker = MatchPhaseTracker(
            self.cfg.phase,
            match_start_frame=self.phase.match_start_frame,
            reviewed_intervals=self.phase.reviewed_intervals,
        )
        for index, rally in enumerate(self._rallies):
            pay = rally.rally_end.payload
            source = human.get(index, {}).get("winner_source", pay.get("winner_source"))
            if (
                source != "ocr"
                or pay.get("score_transition_policy") != _SCORE_TRANSITION_POLICY
                or rally.observed_winner not in PLAYERS
                or rally.decision_missing
                or not self._rally_format_known(rally)
            ):
                continue
            tracker.params = replace(
                self.cfg.phase,
                allow_heuristic_official=pay.get("phase_policy") == "legacy_heuristic_v1",
            )
            decision = tracker.decide(
                rally.record.start,
                rally.evidence,
                end=rally.record.end,
                override=rally.override,
            )
            if not decision.official:
                continue
            ref = ScoreTransitionRef.from_public(pay.get("score_transition"))
            if ref is None or ref.after_frames[0] < rally.record.start:
                continue
            owner = self._score_transition_owner(rally.record.start, rally.record.end)
            accepted = rally.point is not None and rally.point.status in (
                EventStatus.CONFIRMED,
                EventStatus.CORRECTED,
                EventStatus.HUMAN_VERIFIED,
            )
            groups.setdefault(ref.transition_id, []).append((owner, accepted))
        choices: dict[str, str | None] = {}
        for key, candidates in groups.items():
            prior = [owner for owner, accepted in candidates if accepted]
            choices[key] = prior[0] if len(prior) == 1 else candidates[0][0] if len(candidates) == 1 else None
        return choices

    def _refold_once(
        self, provenance: Provenance, human: dict[int, dict[str, Any]] | None = None, *, force: bool = False
    ) -> list[Event]:
        human = human or {}
        cfg = self.match_cfg
        tracker = MatchPhaseTracker(
            self.cfg.phase,
            match_start_frame=self.phase.match_start_frame,
            reviewed_intervals=self.phase.reviewed_intervals,
        )
        state = self._base_state
        # Rebuild ownership from the accepted chronological fold, never from
        # query order. A now-unofficial rally releases its old source evidence.
        self.ocr.clear_transition_claims()
        source_owners = self._source_owners_for_refold(human)
        new_events: list[Event] = []
        retractions: list[Event] = []
        dirty = force  # e.g. a new base score: every point changes
        for i, r in enumerate(self._rallies):
            phase_before = tracker.phase
            # Historical events without a policy were generated by the legacy formation heuristic.
            # Preserve that policy during refolds so a correction cannot silently reclassify them.
            policy = r.rally_end.payload.get("phase_policy", "legacy_heuristic_v1")
            tracker.params = replace(self.cfg.phase, allow_heuristic_official=policy == "legacy_heuristic_v1")
            d = tracker.decide(
                r.record.start, r.evidence, end=r.record.end, match_finished=state.finished, override=r.override
            )
            pay = r.rally_end.payload
            winner = (
                r.observed_winner if (d.official and not r.decision_missing and self._rally_format_known(r)) else None
            )
            source = human.get(i, {}).get("winner_source", pay.get("winner_source"))
            if source == "ocr" and pay.get("score_reconciliation_expired") is True:
                winner = None
            association = "candidate" if pay.get("score_transition") is not None else "unavailable"
            if source == "ocr" and pay.get("score_reconciliation_expired") is True:
                association = "reconciliation_horizon_expired"
            if (
                winner in PLAYERS
                and source == "ocr"
                and not state.finished
                and pay.get("score_transition_policy") == _SCORE_TRANSITION_POLICY
            ):
                ref = ScoreTransitionRef.from_public(pay.get("score_transition"))
                if ref is None:
                    winner, association = None, "invalid_source_transition"
                elif ref.after_frames[0] < r.record.start:
                    winner, association = None, "source_transition_before_rally"
                elif source_owners.get(ref.transition_id) is None:
                    winner, association = None, "ambiguous_rally_association"
                elif source_owners[ref.transition_id] != self._score_transition_owner(r.record.start, r.record.end):
                    winner, association = None, "claimed_by_another_rally"
                elif (sequence_status := self._source_score_sequence_status(ref, winner, state)) is not None:
                    winner, association = None, sequence_status
                elif self.ocr.claim_transition(ref, self._score_transition_owner(r.record.start, r.record.end)):
                    association = "claimed"
                else:
                    winner, association = None, "claimed_by_another_rally"
            if not self._rally_format_known(r):
                association = "match_format_unknown"
            loser = other(winner) if winner in PLAYERS else None
            rally_no = state.rally_no + 1 if d.official else None
            changed = (
                pay.get("official", True) != d.official
                or pay.get("winner") != winner
                or pay.get("rally_no") != rally_no
                or pay.get("phase_override") != r.override
                or bool(pay.get("score_decision_missing")) != r.decision_missing
                or r.score_evidence_dirty
                or pay.get("observed_winner") != r.observed_winner
                or pay.get("phase_evidence") != r.evidence.to_public()
                or (
                    pay.get("score_transition_policy") == _SCORE_TRANSITION_POLICY
                    and pay.get("score_transition_status") != association
                )
            )
            if changed or i in human:
                dirty = True
                payload = {
                    **pay,
                    **self._phase_payload(d, r.evidence, r.override, policy=policy),
                    **human.get(i, {}),
                    "winner": winner,
                    "loser": loser,
                    "observed_winner": r.observed_winner,
                    "rally_no": rally_no,
                    "score_decision_missing": r.decision_missing,
                }
                if pay.get("score_transition_policy") == _SCORE_TRANSITION_POLICY:
                    payload["score_transition_status"] = association
                kw: dict[str, Any] = {
                    "payload": payload,
                    "provenance": provenance,
                    "evidence": self._updated_score_evidence(r.rally_end.evidence, payload),
                }
                if i in human:
                    kw.update(status=EventStatus.HUMAN_VERIFIED, confidence=1.0)
                elif r.rally_end.status is EventStatus.HUMAN_VERIFIED:
                    kw.update(status=EventStatus.HUMAN_VERIFIED)
                r.rally_end = self._emit([r.rally_end.correct(**kw)])[0]  # stored before its points
                r.score_evidence_dirty = False
                new_events.append(r.rally_end)
                if d.phase is not phase_before:
                    self._emit_phase(d, phase_before, r.record.start, r.rally_end.event_id)
            rec = r.record
            rec.rally_id, rec.official, rec.winner, rec.loser = r.rally_end.event_id, d.official, winner, loser
            rec.rally_no, rec.game_no, rec.flags_before = rally_no or 0, state.game_no, state.flags(cfg)
            if dirty:
                retractions.extend(old.retract(provenance, "re-folded") for old in [r.point, *r.transitions] if old)
                r.point, r.transitions = None, []
            if winner in PLAYERS and not state.finished:
                res = self.score_rules.apply(state, winner, cfg)
                if dirty:
                    seg = RallySegment(rec.start, rec.end, None, "correction")
                    r.point, r.transitions = self._point_events(
                        res, r.rally_end, seg, "human" if i in human else "refold"
                    )
                    new_events.extend([r.point, *r.transitions])
                state = res.after
                rec.score_after = self._score_after(res)
                rec.score_available = r.point is not None
            else:
                rec.score_after = dict(state.score)
                rec.score_available = False
            if dirty:  # overwrite the snapshot of the previous fold at this frame
                seq = r.point.seq if r.point else self.store.last_seq()
                self.store.put_state(
                    StateSnapshot(
                        session_id=self.session_id, frame_idx=rec.end, state=state.to_public(cfg), event_seq=seq
                    )
                )
        self.phase.phase = tracker.phase
        self.state = state
        new_events.extend(self._emit(retractions))
        self._rebuild_analytics()  # analytics are a fold: rebuild from the corrected rally records
        return new_events

    def on_superseded(self, ev: Event) -> None:
        """Keep the rally bookkeeping on the live version when an event is corrected outside the
        engine (e.g. a human verification appended by the plugin)."""
        for r in self._rallies:
            if r.rally_end.event_id == ev.supersedes:
                r.rally_end = ev
                r.record.rally_id = ev.event_id

    # ================================================================== restart / re-analysis
    def restore_from_log(self, last_frame: int) -> int:
        """Re-attach to a finished analysis: rebuild rally bookkeeping, match state and analytics
        from the stored live view, so corrections and calibration work after a restart without
        re-running (and re-emitting) the analysis. Returns the number of rallies restored."""
        from bai_badminton.analytics.rebuild import lineage_ids, rally_records

        self._multi_person_identity_ambiguous = True
        prior_teams = self.store.query(types=["doubles_team_hypothesis"])
        if prior_teams and prior_teams[-1].payload.get("status") == "provisional":
            # Restart does not restore visual continuity; close the old hypothesis on the next frame.
            self._current_team_key = ("restart_requires_reobservation",)
        rallies = self.store.query(types=["rally_end"])
        records = rally_records(self.store)
        point_by_parent = {p.parent_id: p for p in self.store.query(types=["point"])}
        trans_by_parent: dict[str | None, list[Event]] = {}
        for t in self.store.query(types=[t.value for t in Transition if t is not Transition.POINT]):
            trans_by_parent.setdefault(t.parent_id, []).append(t)
        phases = self.store.query(types=["match_phase"])
        for ph in phases:
            if ph.payload.get("base_state"):
                self._base_state = MatchState.model_validate(ph.payload["base_state"])
                if ph.payload.get("server_known") is False:
                    self._base_state = self._base_state.model_copy(update={"server_known": False})
                self._seed_checked = True
            if not ph.payload.get("marker") and ph.payload.get("phase"):
                self.phase.phase = Phase(ph.payload["phase"])
        # Marker positions are video timestamps, not edit order. Later user
        # corrections win even when they move or clear a marker to an earlier frame.
        for ph in sorted(phases, key=lambda e: e.seq if e.seq is not None else -1):
            if ph.payload.get("marker") == "match_start":
                self.phase.match_start_frame = ph.payload.get("frame")
            elif ph.payload.get("marker") == "reviewed_intervals":
                self.phase.set_reviewed_intervals(ph.payload.get("intervals"))
        state = self._base_state
        self.ocr.clear_transition_claims()
        self._rallies = []
        for ev, rec in zip(rallies, records, strict=True):
            pay = ev.payload
            point = next((point_by_parent[i] for i in lineage_ids(self.store, ev) if i in point_by_parent), None)
            accepted = (
                point is not None
                and point.status in (EventStatus.CONFIRMED, EventStatus.CORRECTED, EventStatus.HUMAN_VERIFIED)
                and point.payload.get("winner") in PLAYERS
                and pay.get("match_format_known", True) is True
            )
            if (
                accepted
                and pay.get("winner_source") == "ocr"
                and pay.get("score_transition_policy") == _SCORE_TRANSITION_POLICY
            ):
                ref = ScoreTransitionRef.from_public(pay.get("score_transition"))
                accepted = ref is not None and self.ocr.claim_transition(
                    ref, self._score_transition_owner(rec.start, rec.end)
                )
            missing = not accepted and (
                bool(pay.get("score_decision_missing")) or (rec.official and rec.winner in PLAYERS)
            )
            if rec.official and accepted and not state.finished:
                assert point is not None
                state = self.score_rules.apply(state, point.payload["winner"], self.match_cfg).after
            if missing:
                rec.winner, rec.loser, rec.score_available = None, None, False
            transitions = trans_by_parent.get(point.event_id, []) if point else []
            evidence = RallyEvidence(**pay["phase_evidence"]) if pay.get("phase_evidence") else RallyEvidence()
            # logs from before match-phase gating counted every rally: keep that decision on re-fold
            override = pay.get("phase_override") if "official" in pay else True
            observed = pay.get("observed_winner", pay.get("winner"))
            self._rallies.append(
                _RallyEvents(
                    ev,
                    point,
                    transitions,
                    rec,
                    pay.get("winner"),
                    rec.outcome,
                    evidence,
                    observed,
                    override,
                    decision_missing=missing,
                )
            )
            self._last_rally_end = rec.end
        self.state = state
        self._rebuild_analytics()
        self._last_frame = self._final = last_frame
        if not self._sx:
            # Restored engines have no pre-restart observation buffer.
            self._buf0 = last_frame + 1
        return len(self._rallies)

    def carry_over(self, events: list[Event], provenance: Provenance) -> int:
        """Re-apply human-verified events from an earlier analysis of the same video. Ids change
        on re-analysis, so events are matched by frames: rallies by overlap, other events by the
        nearest same-type event within a few frames. Idempotent; returns how many applied."""
        with self._score_transaction():
            return self._carry_over(events, provenance)

    def _carry_over(self, events: list[Event], provenance: Provenance) -> int:
        applied = 0
        changed_strokes = False
        # Coalesce policy markers by their append sequence before applying them;
        # replaying all historical markers would undo clears and break idempotence.
        latest_markers: dict[str, Event] = {}
        for _, item in sorted(enumerate(events), key=lambda pair: pair[1].seq if pair[1].seq is not None else pair[0]):
            marker = item.payload.get("marker")
            if (
                item.type == "match_phase"
                and item.status is EventStatus.HUMAN_VERIFIED
                and marker in ("match_start", "reviewed_intervals")
            ):
                latest_markers[marker] = item
        for h in sorted(events, key=lambda e: e.frame_start):
            if h.status is not EventStatus.HUMAN_VERIFIED:
                continue
            # A participant episode can change on reanalysis even at the same
            # frame. Identity reviews require fresh evidence and confirmation.
            if h.type in TRACKER_IDENTITY_EVIDENCE_TYPES:
                continue
            if h.type == "match_phase":
                marker = h.payload.get("marker")
                if marker in latest_markers and h.event_id != latest_markers[marker].event_id:
                    continue
                if marker == "match_start" and self.phase.match_start_frame != h.payload.get("frame"):
                    self.set_match_start(h.payload.get("frame"), provenance)
                    applied += 1
                elif h.payload.get("marker") == "reviewed_intervals":
                    intervals = h.payload.get("intervals")
                    normalized = None if intervals is None else tuple(tuple(pair) for pair in intervals)
                    if self.phase.reviewed_intervals != normalized:
                        self.set_reviewed_match_intervals(intervals, provenance)
                        applied += 1
                continue
            if h.type == "rally_end":
                tgt = self._match_rally(h.frame_start, h.frame_end)
                if tgt is None:
                    continue
                w = h.payload.get("winner")
                override = h.payload.get("phase_override")
                if w in ("P1", "P2") and tgt.rally_end.payload.get("winner") != w:
                    self.correct_rally_winner(tgt.rally_end.event_id, w, provenance)
                    applied += 1
                elif override is not None and tgt.override != override:
                    self.set_rally_official(tgt.rally_end.event_id, override, provenance)
                    applied += 1
                elif tgt.rally_end.status is not EventStatus.HUMAN_VERIFIED:
                    corr = tgt.rally_end.correct(
                        payload=tgt.rally_end.payload,
                        status=EventStatus.HUMAN_VERIFIED,
                        provenance=provenance,
                        confidence=1.0,
                    )
                    tgt.rally_end = self._emit([corr])[0]
                    tgt.record.rally_id = tgt.rally_end.event_id
                    applied += 1
                continue
            if h.type in SCORE_REVIEW_EVENT_TYPES:
                # Historical generic reviews may contain hand-edited derived
                # scores. Only the explicit rally/phase decisions above may
                # regenerate points; copying snapshots would bypass the rules.
                continue
            cur = self._nearest(h.type, h.frame_start, tol=3)
            if cur is None:
                continue
            # labels only: ids inside the old payload point at the previous analysis
            labels = {
                k: v
                for k, v in h.payload.items()
                if k != "participant_hypothesis" and not (k.endswith("_id") or k.endswith("_ids"))
            }
            payload = {**cur.payload, **labels}
            if cur.status is EventStatus.HUMAN_VERIFIED and payload == cur.payload:
                continue
            self._emit(
                [cur.correct(payload=payload, status=EventStatus.HUMAN_VERIFIED, provenance=provenance, confidence=1.0)]
            )
            changed_strokes |= h.type == "stroke"
            applied += 1
        if changed_strokes:
            self._rebuild_analytics()
        return applied

    def _match_rally(self, start: int, end: int) -> _RallyEvents | None:
        best, best_ov = None, 0
        for r in self._rallies:
            ov = min(end, r.record.end) - max(start, r.record.start)
            if ov > best_ov:
                best, best_ov = r, ov
        if best is None:
            return None
        shorter = min(end - start, best.record.end - best.record.start) or 1
        return best if best_ov / shorter >= 0.5 else None

    def _nearest(self, type_: str, frame: int, tol: int) -> Event | None:
        cands = [e for e in self.store.query(types=[type_]) if abs(e.frame_start - frame) <= tol]
        return min(cands, key=lambda e: abs(e.frame_start - frame), default=None)

    def _rebuild_analytics(self) -> None:
        from bai_badminton.analytics.rebuild import rally_records

        self.analytics.reset()
        # Embedded shot ids refer to the original ledger revisions. Resolve
        # them before replay so corrections/retractions cannot re-admit a
        # warm-up stroke or retain a superseded player/classification.
        canonical = {r.rally_id: r for r in rally_records(self.store)}
        for rally in self._rallies:
            current = canonical.get(rally.rally_end.event_id)
            if current is not None:
                rally.record.shots = current.shots
                rally.record.score_available = current.score_available
        official = {s.get("event_id") for r in self._rallies if r.record.official for s in r.record.shots}
        for ev in self.store.query(types=["stroke"]):
            if ev.event_id in official:
                self.analytics.on_stroke(ev)
        for r in self._rallies:
            if r.record.official:
                for pid, pts in r.presence.items():
                    self.analytics.on_presence(pid, pts)
            self.analytics.on_rally(r.record)

    # ================================================================== helpers
    def _maybe_checkpoint(self) -> None:
        every = int(self.cfg.checkpoint_every_s * self.cfg.fps)
        if self._final - self._last_checkpoint_frame >= every:
            self.store.put_state(
                StateSnapshot(
                    session_id=self.session_id,
                    frame_idx=max(self._final, 0),
                    kind="checkpoint",
                    state=self.state.to_public(self.match_cfg),
                    event_seq=self.store.last_seq(),
                )
            )
            self._last_checkpoint_frame = self._final

    def _prov(self, model: str) -> Provenance:
        return Provenance(model=model, profile=self.cfg.profile)

    def _event(
        self,
        type_: str,
        frame_start: int,
        frame_end: int,
        *,
        actors: Actors | None = None,
        payload: dict[str, Any] | None = None,
        confidence: float | None = None,
        band: ConfidenceBand | None = None,
        evidence: tuple[Evidence, ...] = (),
        model: str,
        status: EventStatus = EventStatus.PROVISIONAL,
        parent_id: str | None = None,
    ) -> Event:
        return Event(
            session_id=self.session_id,
            type=type_,
            frame_start=frame_start,
            frame_end=frame_end,
            pts_us=self.timeline.frame_to_pts_us(frame_start),
            actors=actors or Actors(),
            payload=payload or {},
            confidence=confidence,
            band=band or self.ont.band(confidence),
            status=status,
            evidence=evidence,
            provenance=self._prov(model),
            parent_id=parent_id,
        )

    def _emit(self, events: list[Event]) -> list[Event]:
        if not events:
            return []
        appended = self.store.append_many(events)
        if self._emit_cb is not None:
            callback = self._emit_cb
            self.store.after_commit(lambda: callback(appended))
        return appended

    # ================================================================== public views
    @property
    def final_frame(self) -> int:
        return self._final

    def public_state(self) -> dict[str, Any]:
        return self.state.to_public(self.match_cfg)
