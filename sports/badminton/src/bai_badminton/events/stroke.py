"""Stroke classification at a contact.

The available :class:`RuleStrokeClassifier` (``stroke_rules_v0``) is a
heuristic using the hitter's court zone, the shuttle's post-contact speed and
flight time. Its scores are not calibrated classification probabilities.
The optional pretrained BST-CG-AP adapter lives in ``events/bst.py`` for
explicit singles-only shadow evaluation with verified weights and chronological
observations. This rules component does not load it; a profile label alone does
not establish model execution or classification accuracy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np

from bai_badminton.court import HALF_LEN
from bai_badminton.observations import temporal_segment_bounds
from bai_badminton.ontology import get_ontology


@dataclass
class StrokeContext:
    """Everything a stroke classifier may use about one contact."""

    frame: int
    player_id: str | None
    is_serve: bool | None  # None: initial contact with unresolved serve context
    hitter_court_xy: tuple[float, float] | None  # feet position (m) at contact
    speed_after_px_s: float | None  # initial shuttle speed after contact (image px/s)
    frame_height_px: float
    flight_time_s: float | None  # until the next contact or rally end
    vy_after_px_s: float | None  # image-space vertical velocity after contact (+ = down)
    hitter_side: str | None  # near | far
    contact_above_head: bool | None
    extra: dict[str, object] = field(default_factory=dict)


@dataclass
class StrokePrediction:
    probs: dict[str, float]
    model: str
    abstention_reason: str | None = None

    @property
    def top(self) -> tuple[str, float]:
        k = max(self.probs, key=self.probs.__getitem__)
        return k, self.probs[k]

    @property
    def margin(self) -> float:
        v = sorted(self.probs.values(), reverse=True)
        return v[0] - (v[1] if len(v) > 1 else 0.0)


class StrokeClassifier(Protocol):
    name: str

    def predict(self, ctx: StrokeContext) -> StrokePrediction: ...


def _softmax(scores: dict[str, float], temp: float = 1.0) -> dict[str, float]:
    m = max(scores.values())
    e = {k: math.exp((v - m) / temp) for k, v in scores.items()}
    s = sum(e.values())
    return {k: v / s for k, v in e.items()}


def post_contact_motion(
    x: np.ndarray,
    y: np.ndarray,
    visible: np.ndarray,
    interpolated: np.ndarray,
    contact_idx: int,
    fps: float,
    frame_height_px: float,
    *,
    next_contact_idx: int | None = None,
    break_before: np.ndarray | None = None,
) -> tuple[float | None, float | None]:
    """Estimate image-space speed from observed shuttle positions after a hit.

    At least three real positions are needed to check consistency; interpolated
    points and non-finite coordinates do not count as observations. Use a
    median pairwise slope rather than relying on two endpoints. A large
    residual means that the positions may include a false detection, so the
    estimate is withheld. The residual tolerance is a conservative heuristic,
    not a calibrated prediction confidence or a guarantee of correct tracking.
    When the next contact is known, only observations strictly before it are used;
    the next hit can change shuttle velocity and cannot describe this flight.
    A ``break_before`` marker likewise ends the contact's temporal segment;
    observations on or beyond that boundary belong to another context.
    """
    if not (math.isfinite(fps) and fps > 0 and math.isfinite(frame_height_px) and frame_height_px > 0):
        return None, None
    n = min(len(x), len(y), len(visible), len(interpolated))
    if break_before is not None:
        boundaries = np.asarray(break_before)
        if boundaries.shape != (n,) or boundaries.dtype != np.bool_:
            raise ValueError("break_before must contain one boolean per frame")
    if contact_idx < 0 or contact_idx >= n:
        return None, None
    if next_contact_idx is not None and next_contact_idx <= contact_idx:
        return None, None
    end = min(n, contact_idx + 6, next_contact_idx if next_contact_idx is not None else n)
    if break_before is not None:
        _, segment_hi = temporal_segment_bounds(boundaries, contact_idx)
        end = min(end, segment_hi)
    indices = [
        j
        for j in range(contact_idx + 1, end)
        if visible[j] and not interpolated[j] and math.isfinite(x[j]) and math.isfinite(y[j])
    ]
    if len(indices) < 3:
        return None, None
    points = np.asarray([(x[j], y[j]) for j in indices], dtype=float)
    t = np.asarray(indices, dtype=float) - indices[0]
    slopes = np.asarray([(points[j] - points[i]) / (t[j] - t[i]) for i in range(len(t)) for j in range(i + 1, len(t))])
    slope = np.median(slopes, axis=0)
    intercept = np.median(points - t[:, None] * slope, axis=0)
    residuals = np.linalg.norm(points - (intercept + t[:, None] * slope), axis=1)
    travel = float(np.linalg.norm(slope) * (t[-1] - t[0]))
    tolerance = max(0.01 * frame_height_px, 0.3 * travel)
    if np.max(residuals) > tolerance:
        return None, None
    vx, vy = slope * fps
    return float(np.hypot(vx, vy)), float(vy)


class RuleStrokeClassifier:
    name = "stroke_rules_v0"
    MAX_CONF = 0.7  # never "confirmed" from rules alone

    def predict(self, ctx: StrokeContext) -> StrokePrediction:
        # An absent observation is not a zero-speed flight or a mid-court hit.
        flight_valid = ctx.flight_time_s is not None and math.isfinite(ctx.flight_time_s) and ctx.flight_time_s > 0
        court_valid = ctx.hitter_court_xy is not None and all(math.isfinite(v) for v in ctx.hitter_court_xy)
        speed_valid = (
            ctx.speed_after_px_s is not None
            and math.isfinite(ctx.speed_after_px_s)
            and ctx.speed_after_px_s > 0
            and math.isfinite(ctx.frame_height_px)
            and ctx.frame_height_px > 0
        )
        if not flight_valid or not speed_valid or (not ctx.is_serve and not court_valid):
            return StrokePrediction({"unknown": 0.0}, self.name, "missing_required_evidence")
        if ctx.is_serve is None:
            return StrokePrediction({"unknown": 0.0}, self.name, "unresolved_initial_contact")
        strokes = [s for s in get_ontology().strokes if s != "unknown"]
        scores = dict.fromkeys(strokes, 0.0)
        v = (ctx.speed_after_px_s or 0.0) / max(ctx.frame_height_px, 1.0)  # frame heights per second
        ft = ctx.flight_time_s
        depth = abs(ctx.hitter_court_xy[1]) if ctx.hitter_court_xy else None

        if ctx.is_serve:
            long = ft is not None and ft > 0.9
            scores["long_serve" if long else "short_serve"] += 3.0
            scores["short_serve" if long else "long_serve"] += 1.0
        else:
            fast = v > 1.6
            very_fast = v > 2.6
            long_flight = ft is not None and ft > 1.0
            short_flight = ft is not None and ft < 0.6
            front = depth is not None and depth < 2.6
            rear = depth is not None and depth > HALF_LEN - 1.8
            if front:
                if fast and not long_flight:
                    scores["rush"] += 2.5
                elif long_flight:
                    scores["lift"] += 2.5
                else:
                    scores["net_shot"] += 2.2
                    scores["cross_net"] += 0.8
                    scores["block"] += 0.6
            elif rear:
                if very_fast or (fast and short_flight):
                    scores["smash"] += 2.8
                    if ctx.contact_above_head:
                        scores["smash"] += 0.6
                elif long_flight:
                    scores["clear"] += 2.5
                else:
                    scores["drop"] += 2.2
            else:  # mid court
                if fast:
                    scores["drive"] += 2.0
                    scores["smash"] += 0.8 if ctx.contact_above_head else 0.0
                elif long_flight:
                    scores["lift"] += 1.8
                else:
                    scores["push"] += 1.6
                    scores["block"] += 1.2
        probs = _softmax(scores, temp=0.8)
        # cap confidence: redistribute mass above MAX_CONF uniformly
        top = max(probs, key=probs.__getitem__)
        if probs[top] > self.MAX_CONF:
            excess = probs[top] - self.MAX_CONF
            probs[top] = self.MAX_CONF
            others = [k for k in probs if k != top]
            for k in others:
                probs[k] += excess / len(others)
        return StrokePrediction(probs=probs, model=self.name)


# ---------------------------------------------------------------------- smash / jump smash
@dataclass
class SmashAssessment:
    p_smash: float
    p_jump: float | None
    components: dict[str, float]


def _sig(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def jump_features(
    ankles_y: np.ndarray, hips_y: np.ndarray, heights: np.ndarray, contact_idx: int, *, fps: float = 30.0
) -> dict[str, float] | None:
    """Jump evidence from pose around a contact.

    ``ankles_y``: (n, 2) left/right ankle image y; ``hips_y``: (n,) hip-centre y; ``heights``: (n,)
    body heights (px). At 30 FPS the baseline is [-20, -8) frames and the action
    window is [-6, +6]; the same durations are preserved at other FPS values.
    Image y grows downward, so a lift is ``baseline_y - y``. All three
    action features use the same observed frame of greatest joint ankle lift;
    independent extrema could combine alternating steps or unrelated hip motion
    into a jump that was never observed.
    """
    ankles_y = np.asarray(ankles_y, dtype=float)
    hips_y = np.asarray(hips_y, dtype=float)
    heights = np.asarray(heights, dtype=float)
    n = len(hips_y)
    if ankles_y.shape != (n, 2) or hips_y.shape != (n,) or heights.shape != (n,):
        raise ValueError("jump features require aligned ankle, hip and body-height arrays")
    if type(contact_idx) is not int or not 0 <= contact_idx < n:
        return None
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("jump evidence FPS must be positive and finite")
    baseline_far = max(1, round(20 * fps / 30))
    baseline_near = max(1, round(8 * fps / 30))
    action_half = max(1, round(6 * fps / 30))
    b0, b1 = max(0, contact_idx - baseline_far), max(0, contact_idx - baseline_near)
    w0, w1 = max(0, contact_idx - action_half), min(n, contact_idx + action_half + 1)
    observed = np.isfinite(ankles_y).all(axis=1) & np.isfinite(hips_y) & np.isfinite(heights) & (heights > 1)
    baseline = np.flatnonzero(observed[b0:b1]) + b0
    action = np.flatnonzero(observed[w0:w1]) + w0
    # Window length alone cannot supply a baseline. Require actual complete
    # anatomy in both intervals, using the existing three-sample minimum.
    if len(baseline) < 3 or len(action) < 3:
        return None
    h = float(np.median(heights[np.concatenate((baseline, action))]))
    base = np.median(ankles_y[baseline], axis=0)
    lifts = (base - ankles_y[action]) / h
    # Both ankles are measured in the same pose; choose the earliest frame
    # on an exact tie rather than maximising unrelated anatomical cues.
    witness = int(np.argmax(np.min(lifts, axis=1)))
    lift_l, lift_r = lifts[witness]
    if not (np.isfinite(lift_l) and np.isfinite(lift_r)):
        return None
    hip_base = np.median(hips_y[baseline])
    hip_lift = (hip_base - hips_y[action[witness]]) / h
    return {
        "lift_min": float(min(lift_l, lift_r)),
        "lift_max": float(max(lift_l, lift_r)),
        "hip_lift": float(hip_lift),
    }


def assess_smash(
    p_smash_cls: float,
    speed_after_px_s: float | None,
    frame_height_px: float,
    contact_above_head: bool | None,
    jump: dict[str, float] | None,
) -> SmashAssessment:
    v = (speed_after_px_s or 0.0) / max(frame_height_px, 1.0)
    s_speed = float(np.clip((v - 1.4) / 1.6, 0.0, 1.0))
    s_height = 1.0 if contact_above_head else (0.5 if contact_above_head is None else 0.0)
    p_kin = s_speed * (0.6 + 0.4 * s_height)
    p_smash = float(np.clip(0.6 * p_smash_cls + 0.4 * p_kin, 0.0, 1.0))
    p_jump = None
    comps = {"cls": p_smash_cls, "speed": s_speed, "height": s_height, "kinematic": p_kin}
    if jump is not None:
        s_lift = float(np.clip((jump["lift_min"] - 0.03) / 0.10, 0.0, 1.0))  # both feet left the ground
        s_lift_max = float(np.clip((jump["lift_max"] - 0.05) / 0.12, 0.0, 1.0))
        s_hip = float(np.clip((jump["hip_lift"] - 0.03) / 0.10, 0.0, 1.0))
        # A high single foot or hip alone cannot supply simultaneous lift.
        # Reuse the existing 0.03 body-height lift support boundary; do not
        # introduce a fitted threshold or treat image lift as physical truth.
        p_jump = _sig(-3.0 + (3.5 * s_lift + 1.5 * s_lift_max + 2.0 * s_hip if s_lift > 0 else 0.0))
        comps.update({"lift_min": s_lift, "lift_max": s_lift_max, "hip": s_hip})
    return SmashAssessment(p_smash=p_smash, p_jump=p_jump, components=comps)
