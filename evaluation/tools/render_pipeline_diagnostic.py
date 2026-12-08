"""Source-bound offline visual review of a completed real pipeline run.

Only draw stored observations and the folded event ledger. No neural inference,
interpolation across missing observations, identity assignment, or scoring.
The source panel is preserved at its canonical resolution; an adjacent panel
labels freshness, uncertainty, event revisions and observed scoreboard rows.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from collections.abc import Iterator
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace

import av
import cv2
import msgpack
import numpy as np

from bai_badminton.court import COURT_LINES
from bai_badminton.plugin import BadmintonSession
from bai_engine.config import load_profile
from bai_engine.schema import Event
from bai_engine.schema.events import EventStatus, current_view
from bai_engine.schema.session import Session, SessionStatus
from evaluation.tools.pipeline_repair_completion import decode_source_pts
from evaluation.tools.production_external_reference_report import digest, read, require, write_new
from evaluation.tools.published_clip_benchmark import _read_events, _read_session, _require_checkpointed

# BGR colors represent evidence types, not athlete identities.
FRESH = (70, 221, 105)
CARRIED = (30, 178, 245)
RAW = (40, 230, 245)
TRACKED = (245, 210, 70)
COURT = (220, 145, 70)
UNKNOWN = (180, 180, 180)
REJECTED = (90, 90, 245)
TEXT = (230, 230, 230)
POSE_LINKS = (
    (0, 1),
    (0, 2),
    (1, 3),
    (2, 4),
    (5, 6),
    (5, 7),
    (7, 9),
    (6, 8),
    (8, 10),
    (5, 11),
    (6, 12),
    (11, 12),
    (11, 13),
    (13, 15),
    (12, 14),
    (14, 16),
)  # COCO-17; no other layout guessed
REVIEW_TYPES = {"contact", "stroke", "shuttle_turn", "rally_start", "rally_end", "point", "broadcast_score"}


def _xy(value: object, width: int, height: int) -> tuple[int, int] | None:
    try:
        point = np.asarray(value, dtype=float)
        if point.shape == (2,) and np.isfinite(point).all() and 0 <= point[0] < width and 0 <= point[1] < height:
            return min(width - 1, int(round(point[0]))), min(height - 1, int(round(point[1])))
    except (TypeError, ValueError, OverflowError):
        pass
    return None


def observed_pose(person: dict, frame: int) -> np.ndarray | None:
    """Only exact source-frame joints; render no stale or untyped skeleton."""
    if person.get("pf") != frame or person.get("k") is None:
        return None
    joints = np.asarray(person["k"], dtype=float)
    return joints if joints.shape == (17, 3) else None


def court_segments(
    frame: dict, reference: int | None, calibrations: list[Event], width: int, height: int
) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """Project named ground-plane court lines only with valid matching context."""
    if frame.get("cs") != "VALID" or frame.get("r") or frame.get("l"):
        return []
    applicable = [e for e in calibrations if e.frame_start <= frame["f"] and e.payload.get("cam_ref") == reference]
    if not applicable:
        return []
    event = max(applicable, key=lambda e: (e.frame_start, e.seq or 0))
    pay = event.payload
    try:
        h = np.asarray(pay.get("H"), dtype=float)
        if h.shape != (3, 3):
            return []
        if reference is None:
            # Static calibration remains within its original shot only.
            if frame.get("g") is not None or pay.get("shot_id") != frame.get("sh") or pay.get("mode") != "static":
                return []
        else:
            h = np.asarray(frame.get("g"), dtype=float).reshape(3, 3) @ h
        if not np.isfinite(h).all() or np.linalg.matrix_rank(h) < 3:
            return []
        points = np.array(COURT_LINES, dtype=float).reshape(-1, 2)
        projected = np.c_[points, np.ones(len(points))] @ h.T
        # No horizon extrapolation: each endpoint must yield a finite pixel.
        segments = []
        for first, second in projected.reshape(-1, 2, 3):
            if (
                not np.isfinite([first, second]).all()
                or abs(first[2]) < 1e-9
                or abs(second[2]) < 1e-9
                or np.sign(first[2]) != np.sign(second[2])
            ):
                continue
            a, b = _xy(first[:2] / first[2], width, height), _xy(second[:2] / second[2], width, height)
            if a is not None and b is not None:
                segments.append((a, b))
        return segments
    except (ValueError, TypeError, np.linalg.LinAlgError):
        return []


def observed_shuttle(
    frame: dict, width: int, height: int
) -> tuple[tuple[int, int] | None, tuple[int, int] | None, str]:
    """Separate raw model observation and eligible selected current observation."""
    raw = _xy(frame.get("s"), width, height)
    association = frame.get("sa")
    if not isinstance(association, dict):
        return raw, None, "no association evidence"
    status = str(association.get("association_status", "unknown"))
    selected = None
    if (
        association.get("frame_idx") == frame["f"]
        and association.get("status") == "observed"
        and status in {"tracked", "reacquisition"}
    ):
        selected = _xy(association.get("selected_xy"), width, height)
    return raw, selected, status


class ObservedTrail:
    """Visual trail across adjacent eligible selected observations only."""

    def __init__(self, length: int = 12, *, raw_unassociated: bool = False):
        self.length = length
        self.raw_unassociated = raw_unassociated
        self.points: list[tuple[int, int]] = []
        self.last_frame: int | None = None
        self.context: tuple | None = None

    def update(self, frame: dict, selected: tuple[int, int] | None) -> list[tuple[int, int]]:
        association = frame.get("sa")
        if self.raw_unassociated:
            # Only legacy observations without an association result. Linking
            # adjacent peak locations visually does not assert physical tracking.
            if association is not None:
                selected = None
            has_continuity = association is None
            context = (frame.get("sh"), frame.get("ce"))
        else:
            association = association or {}
            has_continuity = association.get("association_status") == "tracked"
            context = (frame.get("sh"), frame.get("ce"), association.get("epoch"), association.get("hypothesis_id"))
        consecutive = self.last_frame is not None and frame["f"] == self.last_frame + 1
        if (
            selected is None
            or frame.get("r")
            or frame.get("l")
            or frame.get("cs") != "VALID"
            or not consecutive
            or context != self.context
            or not has_continuity
        ):
            self.points = []
        if selected is not None and not frame.get("r") and not frame.get("l") and frame.get("cs") == "VALID":
            self.points = [*self.points, selected][-self.length :]
        self.last_frame = frame["f"]
        self.context = context
        return self.points


def packet_frames(
    paths: list[Path],
    n_frames: int,
    width: int,
    height: int,
    fps: Fraction,
    *,
    expected_profile: dict | None = None,
) -> Iterator[tuple[dict, int | None, list[dict]]]:
    cursor = 0
    for path in paths:
        payload = path.read_bytes()
        packet = msgpack.unpackb(payload, raw=False)
        identity = packet.get("ci")
        require(
            isinstance(identity, dict)
            and identity.get("frame_size") == [width, height]
            and identity.get("fps") == float(fps)
            and identity.get("loaded_models") == packet.get("models")
            and (expected_profile is None or identity.get("profile") == expected_profile),
            f"cache model/coordinate/timebase mismatch: {path}",
        )
        # Production's own strict diagnostic decoder checks observation stamps,
        # current association provenance and schema, never running a model.
        receiver = SimpleNamespace(
            perception=SimpleNamespace(ref_id=packet.get("cr")), _isolation_id=lambda identity=identity: identity
        )
        decoded = BadmintonSession.decode_perception(receiver, payload, diagnostic=True)
        require(
            decoded.start == cursor and decoded.end == cursor + len(decoded.frames) - 1,
            "gapped/overlapping packet extent",
        )
        raw_frames = packet["frames"]
        require(len(raw_frames) == len(decoded.frames), "packet frame count differs")
        readings = defaultdict(list)
        for reading in packet.get("ocr", []):
            readings[reading["f"]].append(reading)
        for raw, validated in zip(raw_frames, decoded.frames, strict=True):
            require(raw["f"] == validated.frame_idx == cursor, "noncanonical packet frame order")
            yield raw, packet.get("cr"), readings[cursor]
            cursor += 1
    require(cursor == n_frames, "incomplete perception coverage")


def _text(img: np.ndarray, value: str, x: int, y: int, color=TEXT, scale: float = 0.5) -> None:
    # OpenCV's Hershey font is ASCII. Unknown does not get silently renamed.
    value = str(value).encode("ascii", "replace").decode("ascii")
    cv2.putText(img, value, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


def _draw_person(img: np.ndarray, person: dict, frame: dict) -> bool:
    h, w = img.shape[:2]
    box = np.asarray(person.get("b"), dtype=float)
    if box.shape != (4,) or not np.isfinite(box).all() or box[2] <= box[0] or box[3] <= box[1]:
        return False
    fresh = bool(frame.get("do") and person.get("dm") is True)
    color = FRESH if fresh else CARRIED
    box = np.clip(box, (0, 0, 0, 0), (w - 1, h - 1, w - 1, h - 1))
    x0, y0, x1, y1 = box.round().astype(int)
    if x1 <= x0 or y1 <= y0:
        return False
    cv2.rectangle(img, (x0, y0), (x1, y1), color, 2 if fresh else 1)
    track_id = person.get("t")
    track = str(track_id) if type(track_id) is int and track_id >= 0 else "?"
    _text(img, f"track {track} {'obs' if fresh else 'carry/unknown'}", x0, max(14, y0 - 4), color)
    pose = observed_pose(person, frame["f"])
    if pose is not None:
        points = [_xy(p[:2], w, h) if np.isfinite(p).all() and p[2] >= 0.3 else None for p in pose]
        # Display threshold only (not a new model/evaluation threshold).
        for a, b in POSE_LINKS:
            if points[a] is not None and points[b] is not None:
                cv2.line(img, points[a], points[b], FRESH, 1, cv2.LINE_AA)
        for p in points:
            if p is not None:
                cv2.circle(img, p, 2, FRESH, -1, cv2.LINE_AA)
    racket = person.get("rk")
    if isinstance(racket, dict) and person.get("rf") == frame["f"]:
        center = _xy(racket.get("center"), w, h)
        axes = np.asarray(racket.get("axes"), dtype=float)
        angle = racket.get("angle")
        if (
            center is not None
            and axes.shape == (2,)
            and np.isfinite(axes).all()
            and isinstance(angle, (float, int))
            and min(axes) > 0
            and max(axes) < max(w, h)
            and np.isfinite(angle)
        ):
            cv2.ellipse(img, center, tuple(max(1, int(a / 2)) for a in axes), angle, 0, 360, COURT, 2)
    return pose is not None


def _chunks(text: object, limit: int = 55) -> list[str]:
    import textwrap

    return textwrap.wrap(str(text), width=limit, break_long_words=True, break_on_hyphens=False) or [""]


class LedgerReview:
    def __init__(self, events: list[Event]):
        self.current = current_view(events)
        self.review = defaultdict(list)
        self.rallies = [e for e in self.current if e.type == "rally_end"]
        self.calibrations = [e for e in self.current if e.type == "calibration"]
        self.scores = [e for e in self.current if e.type == "broadcast_score"]
        self.points = [
            e
            for e in self.current
            if e.type == "point"
            and e.status in {EventStatus.CONFIRMED, EventStatus.CORRECTED, EventStatus.HUMAN_VERIFIED}
        ]
        for e in self.current:
            if e.type in REVIEW_TYPES:
                # Rally interval event lives at end; mark start independently.
                self.review[e.frame_end if e.type == "rally_end" else e.frame_start].append(e)
        self.withdrawn = defaultdict(list)
        for e in events:
            if e.status.value == "retracted" and e.type in REVIEW_TYPES:
                self.withdrawn[e.frame_start].append(e)

    def recent_candidates(self, frame: int, age_limit: int = 18) -> list[Event]:
        """Display context only, never assign a past event to the current frame."""
        for past in range(frame - 1, max(-1, frame - age_limit - 1), -1):
            candidates = [
                event for event in self.review.get(past, ()) if event.type in {"contact", "stroke", "shuttle_turn"}
            ]
            if candidates:
                return candidates
        return []

    def at(self, frame: int) -> tuple[list[Event], list[Event], Event | None, Event | None]:
        return (
            self.review[frame],
            [e for e in self.rallies if e.frame_start <= frame <= e.frame_end],
            max((e for e in self.scores if e.frame_start <= frame), key=lambda e: e.frame_start, default=None),
            max((e for e in self.points if e.frame_start <= frame), key=lambda e: e.frame_start, default=None),
        )


def render_frame(
    image: np.ndarray,
    row: dict,
    reference: int | None,
    ledger: LedgerReview,
    readings: list[dict],
    trail: ObservedTrail,
    raw_trail: ObservedTrail,
    fps: Fraction,
) -> tuple[np.ndarray, Counter]:
    canvas = cv2.copyMakeBorder(image, 0, 0, 0, 520, cv2.BORDER_CONSTANT, value=(26, 26, 26))
    h, w = image.shape[:2]
    image_area = canvas[:, :w]
    index = row["f"]
    counts: Counter = Counter()
    segments = court_segments(row, reference, ledger.calibrations, w, h)
    for a, b in segments:
        cv2.line(image_area, a, b, COURT, 1, cv2.LINE_AA)
    counts["frames_with_court_outline"] += bool(segments)
    for person in row.get("p", []):
        counts["boxes"] += 1
        counts["current_pose_rows"] += _draw_person(image_area, person, row)
    raw, selected, association = observed_shuttle(row, w, h)
    counts["raw_shuttle_frames"] += raw is not None
    counts["selected_shuttle_frames"] += selected is not None
    points = trail.update(row, selected)
    for a, b in pairwise(points):
        cv2.line(image_area, a, b, TRACKED, 1, cv2.LINE_AA)
    for a, b in pairwise(raw_trail.update(row, raw)):
        cv2.line(image_area, a, b, RAW, 1, cv2.LINE_AA)
    if raw is not None:
        cv2.circle(image_area, raw, 5, RAW, 2, cv2.LINE_AA)
    if selected is not None:
        cv2.circle(image_area, selected, 9, TRACKED, 2, cv2.LINE_AA)
    events, rallies, score, point = ledger.at(index)
    lines: list[tuple[str, tuple]] = [
        ("CANONICAL PROXY / OFFLINE FINAL LEDGER", TEXT),
        (f"frame {index} / {float(Fraction(index) / fps):.3f}s", TEXT),
        (f"view {row.get('v', 'unknown')} | scene {row.get('sh', '?')} | epoch {row.get('ce', '?')}", TEXT),
        (f"calibration {row.get('cs', 'unknown')} | replay {bool(row.get('r'))}", TEXT),
        ("court lines = valid stored transform" if segments else "court outline not drawn (unverified context)", COURT),
        ("green box=detector matched; orange=carry/unknown", TEXT),
        ("track IDs are episodes, not named people", TEXT),
        ("green skeleton=current-frame COCO17 joints >=0.3", TEXT),
        ("blue ellipse=current-frame racket estimate (not contact)", TEXT),
        (f"raw shuttle={raw is not None}; selected={selected is not None}", RAW),
        (f"association: {association}", TRACKED),
        ("blue trail=adjacent selected observations", TRACKED),
        ("yellow links=raw peak neighbours (not a track)", RAW),
        ("--- Events at this canonical frame ---", TEXT),
    ]
    for event in events:
        p = event.payload
        actor = event.actors.player_id or "unknown"
        if event.type == "contact":
            point_xy = _xy(p.get("shuttle_xy"), w, h)
            if point_xy is not None:
                cv2.drawMarker(image_area, point_xy, CARRIED, cv2.MARKER_CROSS, 22, 2)
            physical = p.get("physical_evidence") or {}
            impact = p.get("physical_event_status", "see evidence")
            for line in _chunks(f"contact {event.status.value}; physical={impact}"):
                lines.append((line, CARRIED))
            reason = p.get("attribution_reason") or "unknown"
            lines.extend((v, CARRIED) for v in _chunks(f"ledger actor={actor} reason={reason}"))
            hypothesis = p.get("participant_hypothesis")
            if isinstance(hypothesis, dict):
                lines.extend(
                    (v, CARRIED)
                    for v in _chunks(
                        f"track episode={hypothesis.get('track_id')} ({hypothesis.get('status')}); "
                        f"reason={hypothesis.get('reason')}"
                    )
                )
            # The exact reasons, with full evidence, remain in event sqlite.
            if physical:
                summary = physical.get("impact", {}).get("reasons")
                lines.extend((v, CARRIED) for v in _chunks(f"impact reasons: {summary}")[:2])
        elif event.type == "stroke":
            lines.extend(
                (v, TEXT) for v in _chunks(f"stroke={p.get('stroke', 'unknown')}; {event.status.value}; actor={actor}")
            )
            if p.get("classification_abstention_reason"):
                lines.extend((v, UNKNOWN) for v in _chunks(f"abstained: {p['classification_abstention_reason']}"))
        elif event.type == "shuttle_turn":
            lines.extend(
                (v, REJECTED)
                for v in _chunks(f"turn eligible={p.get('contact_eligible', 'unknown')}; {p.get('reason', 'unknown')}")
            )
        elif event.type in {"rally_start", "rally_end"}:
            lines.append((f"{event.type} {event.status.value}; official={p.get('official', 'unknown')}", TEXT))
        elif event.type == "point":
            lines.append((f"point {event.status.value}; actor={actor}", TEXT))
    for event in ledger.withdrawn[index]:
        lines.append((f"{event.type} withdrawn {event.event_id[:8]} (not accepted)", REJECTED))
    if not events and not ledger.withdrawn[index]:
        lines.append(("(no ledger candidate at this frame)", UNKNOWN))
        # Human-readable hold without modifying canonical timing. The exact
        # event frame remains in the event image and source-bound ledger.
        recent = ledger.recent_candidates(index)
        if recent:
            lines.append((f"last candidate @f{recent[0].frame_start} (review only)", UNKNOWN))
            summaries = []
            for past in recent:
                if past.type == "stroke":
                    summaries.append(f"stroke={past.payload.get('stroke', 'unknown')}")
                elif past.type == "contact":
                    summaries.append(f"impact={past.payload.get('physical_event_status', 'unknown')}")
                elif past.type == "shuttle_turn":
                    summaries.append("shuttle turn")
            lines.extend((v, UNKNOWN) for v in _chunks("; ".join(summaries)))

    for rally in rallies[:2]:
        lines.extend(
            (v, TEXT)
            for v in _chunks(
                f"rally {rally.frame_start}-{rally.frame_end}; official={rally.payload.get('official', 'unknown')}; "
                f"winner={rally.payload.get('winner') or 'unknown'}"
            )
        )
    lines.append(("--- OCR readings are NOT awarded points ---", TEXT))
    for raw_read in readings:
        lines.extend((v, UNKNOWN) for v in _chunks(f"raw OCR this frame: {raw_read.get('r')}"))
    if score is None:
        lines.append(("no canonical observed scoreboard yet", UNKNOWN))
    else:
        lines.extend((v, TEXT) for v in _chunks(f"observed board @f{score.frame_start}: {score.payload.get('rows')}"))
        lines.append((f"row mapping: {score.payload.get('player_mapping') or 'unknown'}", TEXT))
    lines.append(
        (
            "confirmed point events: none so far"
            if point is None
            else f"latest confirmed point @f{point.frame_start} ({point.status.value})",
            TEXT,
        )
    )
    # Always keep the panel confined; source event payloads remain available.
    y = 22
    for value, color in lines:
        if y >= h - 10:
            _text(canvas, "More evidence in event ledger receipt.", w + 12, h - 10, UNKNOWN)
            break
        _text(canvas, value, w + 12, y, color)
        y += 18
    return canvas, counts


def render(run: Path, video_manifest: Path, output: Path) -> dict:
    run = run.resolve(strict=True)
    video_manifest = video_manifest.resolve(strict=True)
    output = output.resolve()
    require(not output.exists() and run not in output.parents, "new output outside run required")
    worker_path = run / "manifest.json"
    worker, frozen = read(worker_path), read(video_manifest)
    require(
        worker.get("status") == "complete"
        and worker.get("input_and_models_unchanged") is True
        and worker.get("source_files_unchanged") is True
        and worker.get("role") == frozen.get("role")
        and worker.get("execution") in {"gpu_fresh_inference", "cpu_fresh_inference"}
        and worker.get("video_manifest_sha256") == digest(video_manifest)
        and worker.get("input_sha256") == frozen.get("sha256"),
        "not a matching completed actual inference worker",
    )
    sid = worker["session_id"]
    require(isinstance(sid, str) and sid.isalnum(), "invalid session ID")
    data = run / "data"
    catalog, event_db = data / "sessions.sqlite", data / "sessions" / sid / "events.sqlite"
    _require_checkpointed((catalog, event_db))
    session = Session.model_validate_json(_read_session(data, sid))
    media = session.media
    require(session.status == SessionStatus.ANALYSED and media is not None, "analysis incomplete")
    assert media is not None
    require(
        session.source.sha256 == frozen["sha256"]
        and media.n_frames == frozen["frames"]
        and session.analysed_frames == media.n_frames
        and session.frontier_frame == media.n_frames - 1
        and media.width == frozen["width"]
        and media.height == frozen["height"]
        and media.fps == Fraction(frozen["fps_num"], frozen["fps_den"]),
        "source/frame grid mismatch",
    )
    source = data / "media" / frozen["sha256"] / "source.mp4"
    proxy = source.with_name("proxy.mp4")
    packets = sorted((data / "sessions" / sid / "perception").glob("seg_*.msgpack"))
    profile = run / "profiles" / f"{session.profile}.yaml"
    require(session.profile == frozen["profile"], "session profile mismatch")
    watches = {
        str(p): digest(p) for p in [worker_path, video_manifest, catalog, event_db, source, proxy, profile, *packets]
    }
    require(watches[str(profile)] == worker.get("variant_profile_sha256"), "executed profile hash differs")
    expected_profile = load_profile(session.profile, profile.parent).model_dump(mode="json")
    require(watches[str(source)] == frozen["sha256"], "source hash mismatch")
    source_times, _ = decode_source_pts(source, media.model_dump())
    require(source_times[0] == 0, "non-zero source time origin")
    events = [Event.model_validate_json(body).with_seq(seq) for seq, body in _read_events(event_db)]
    require(all(e.session_id == sid for e in events), "foreign event")
    require(len({e.event_id for e in events}) == len(events), "duplicate event ID")
    ledger = LedgerReview(events)
    output.mkdir(parents=True, exist_ok=False)
    panels = output / "event_frames"
    panels.mkdir()
    frames = packet_frames(
        packets,
        media.n_frames,
        media.width,
        media.height,
        media.fps,
        expected_profile=expected_profile,
    )
    trail, raw_trail, counts = ObservedTrail(), ObservedTrail(raw_unassociated=True), Counter()
    cv2.setNumThreads(1)
    rendered = output / "annotated.mp4"
    with av.open(str(proxy)) as input_container, av.open(str(rendered), "w") as out:
        stream = input_container.streams.video[0]
        stream.codec_context.thread_count = 2
        target = out.add_stream("libx264", rate=media.fps, options={"preset": "ultrafast", "crf": "21"})
        target.width, target.height, target.pix_fmt = media.width + 520, media.height, "yuv420p"
        target.codec_context.thread_count = 2
        for i, (frame, observation) in enumerate(zip(input_container.decode(stream), frames, strict=True)):
            row, reference, readings = observation
            require(
                i == row["f"] and frame.pts is not None and Fraction(frame.pts) * frame.time_base == source_times[i],
                "proxy timestamp mismatch",
            )
            image = frame.to_ndarray(format="bgr24")
            require(tuple(image.shape[:2]) == (media.height, media.width), "proxy dimensions changed")
            result, count = render_frame(image, row, reference, ledger, readings, trail, raw_trail, media.fps)
            counts.update(count)
            video_frame = av.VideoFrame.from_ndarray(result, format="bgr24")
            video_frame.pts = i
            video_frame.time_base = 1 / media.fps
            for packet in target.encode(video_frame):
                out.mux(packet)
            if ledger.review[i] or ledger.withdrawn[i]:
                name = panels / f"frame_{i:06}.png"
                require(cv2.imwrite(str(name), result), "failed to save exact review panel")
                counts["event_frame_images"] += 1
            counts["frames_rendered"] += 1
        for packet in target.encode():
            out.mux(packet)
    # Confirm output covers every canonical frame at exactly the same CFR grid.
    output_times, _ = decode_source_pts(rendered, media.model_dump())
    require(output_times == source_times, "annotated output changed canonical timing")
    _require_checkpointed((catalog, event_db))
    for path, expected in watches.items():
        require(digest(path) == expected, "source artifact changed during rendering")
    results = {
        "schema": "completed-pipeline-visual-diagnostic-v1",
        "scope": "offline final-ledger visual review; no neural execution, no physical accuracy claim",
        "worker_manifest_sha256": watches[str(worker_path)],
        "video_manifest_sha256": watches[str(video_manifest)],
        "input_hashes": watches,
        "render_tool_sha256": digest(__file__),
        "source_shape": [media.width, media.height],
        "source_panel": "same-resolution canonical proxy decoded at source-bound exact PTS",
        "render_shape": [media.width + 520, media.height],
        "frames": media.n_frames,
        "duration_s": float(media.n_frames / media.fps),
        "fps": str(media.fps),
        "full_cfr_timestamps_verified": True,
        "output_sha256": digest(rendered),
        "event_frame_sha256": {p.name: digest(p) for p in sorted(panels.glob("*.png"))},
        "overlay_counts": dict(counts),
        "inputs_unchanged": True,
        "pose_visual_confidence_threshold": 0.3,
        "recent_candidate_display_frames": 18,
        "recent_candidate_scope": "readability only; explicitly labelled original event frame",
        "court_outline": "current VALID matching reference only",
        "trajectory": "adjacent selected observations and separate unassociated raw peak links; never physical proof",
    }
    write_new(output / "receipt.json", results)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--video-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    render(args.run, args.video_manifest, args.output)


if __name__ == "__main__":
    main()
