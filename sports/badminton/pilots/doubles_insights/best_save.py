"""Rank smash-return candidates within a rally using observed image-space poses."""
from math import dist, isfinite


def _joint(points, index):
    if len(points) <= index or not points[index] or len(points[index]) < 3:
        return None
    x, y, score = points[index][:3]
    return (x, y) if score >= 0.5 and isfinite(x) and isfinite(y) else None


def _difficulty(tracks, contact):
    if len(contact or []) != 2 or not all(isfinite(x) for x in contact):
        return None, "Missing contact location"
    if {t.get("player_id") for t in tracks} != {"P1", "P2", "P3", "P4"} or len(tracks) != 4:
        return None, "Four distinct observed players required at the reply"
    choices = []
    for track in tracks:
        points = track.get("keypoints") or []
        box = track.get("bbox") or []
        height = box[3] - box[1] if len(box) == 4 else 0
        if not isfinite(height) or height <= 0:
            return None, "Unusable player box"
        wrists = [(joint, i) for i in (9, 10) if (joint := _joint(points, i))]
        if not wrists:
            return None, "A player has no visible wrist"
        wrist, i = min(wrists, key=lambda item: dist(item[0], contact))
        choices.append((dist(wrist, contact) / height, wrist, i, points, height))
    choices.sort(key=lambda c: c[0])
    gap, wrist, i, points, height = choices[0]
    if gap > 0.40 or choices[1][0] - gap < 0.12:
        return None, "Defending wrist ambiguous or too far from contact"
    shoulder, hip = _joint(points, i - 4), _joint(points, i + 2)
    if shoulder is None or hip is None:
        return None, "Missing shoulder or hip"
    # Normalized pixel distances are posture cues, not probabilities or 3-D measurements.
    reach = abs(wrist[0] - shoulder[0]) / height
    low = (wrist[1] - hip[1]) / height
    score = max(reach / 0.35, low / 0.15)
    return {"lateral_reach": round(reach, 3), "wrist_below_hip": round(low, 3),
            "ranking_score": score, "difficult": score >= 1}, "Observed wrist posture"


def estimate_best_save(rally_key, strokes, track_rows):
    """Use ordered source strokes with legacy court-side labels, never human annotations."""
    unique = {}
    for e in strokes:
        unique.setdefault(e.get("id") or (e["frame"], e.get("shot_type")), e)
    ordered = sorted(unique.values(), key=lambda e: e["frame"])
    candidates = []
    for attack, reply, following in zip(ordered, ordered[1:], ordered[2:]):
        if attack.get("shot_type") != "smash":
            continue
        a, b, c = (e.get("legacy_actor_label") for e in (attack, reply, following))
        if {a, b} != {"P1", "P2"} or c != a:
            continue
        if not attack["frame"] < reply["frame"] < following["frame"]:
            continue
        if any(e.get("suggested_outcome") in {"error", "winner", "forced_error"} for e in (attack, reply)):
            continue
        observed = [t for t in track_rows if t.get("rally_key") == rally_key
                    and t.get("frame") == reply["frame"] and t.get("observed") is True]
        posture, reason = _difficulty(observed, reply.get("contact_xy"))
        candidates.append({"attack_frame": attack["frame"], "reply_frame": reply["frame"],
                           "continuation_frame": following["frame"], "observed_players": len(observed),
                           "posture": posture, "reason": reason})
    ranked = [e for e in candidates if e["posture"] and e["posture"]["difficult"]]
    return {"scope": "smash returns with a subsequent opposing stroke in this rally",
            "candidates": candidates, "best": max(ranked, key=lambda e: e["posture"]["ranking_score"], default=None)}


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Estimate saves from one rally pilot export and its tracking data.")
    parser.add_argument("pilot", type=Path)
    parser.add_argument("tracks", type=Path)
    parser.add_argument("rally_key", help="Tracking data key for this rally")
    args = parser.parse_args()
    pilot = json.loads(args.pilot.read_text(encoding="utf-8-sig"))
    rows = json.loads(args.tracks.read_text(encoding="utf-8-sig"))["rows"]
    strokes = [dict(e, frame=e["source_frame"], shot_type=e["predicted_type"],
                    legacy_actor_label=e["legacy_side_label"]) for e in pilot["events"]]
    print(json.dumps(estimate_best_save(args.rally_key, strokes, rows), indent=2))
