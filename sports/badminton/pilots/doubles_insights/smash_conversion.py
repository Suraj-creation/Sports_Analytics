"""Estimate direct smash winners from the original, unreviewed stroke stream."""


def estimate_smash_conversion(rallies, drafts):
    attempts = []
    for rally in rallies:
        events = sorted(drafts.get(rally["key"], []), key=lambda e: e["frame"])
        seen = set()
        unique = []
        for event in events:
            identity = event.get("id") or (event["frame"], event.get("shot_type"))
            if identity not in seen:
                unique.append(event)
                seen.add(identity)
        for index, event in enumerate(unique):
            if event.get("shot_type") != "smash":
                continue
            following = unique[index + 1] if index + 1 < len(unique) else None
            explicit = event.get("suggested_outcome")
            side = event.get("legacy_actor_label")
            other = following.get("legacy_actor_label") if following else None
            # These legacy actor labels identify court sides, not doubles players.
            opposing_reply = (following is not None and following["frame"] > event["frame"]
                              and {side, other} == {"P1", "P2"})
            outcome, reason = "unresolved", "Insufficient outcome evidence"
            if following and explicit in {"winner", "error", "forced_error"}:
                reason = "Terminal outcome conflicts with a later stroke"
            elif opposing_reply:
                outcome, reason = "returned", "Next stroke is on the opposing side"
            elif explicit in {"winner", "error", "continued"}:
                outcome = {"winner": "direct_winner", "error": "error", "continued": "returned"}[explicit]
                reason = "Explicit stroke outcome from the detector"
            attempts.append({"rally_key": rally["key"], "rally_id": rally["rally_id"],
                             "frame": event["frame"], "outcome": outcome, "reason": reason,
                             "next_frame": following["frame"] if following else None})
    total = len(attempts)
    winners = sum(a["outcome"] == "direct_winner" for a in attempts)
    unresolved = sum(a["outcome"] == "unresolved" for a in attempts)
    return {"attempts": total, "direct_winners": winners, "unresolved": unresolved,
            "conversion": winners / total if total and not unresolved else None,
            "events": attempts}
