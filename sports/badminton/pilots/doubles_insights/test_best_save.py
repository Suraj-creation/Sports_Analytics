from best_save import estimate_best_save


def test_rally23_candidate_has_insufficient_tracking():
    sequence = [
        (10960, "smash", "P1"),
        (10999, "push", "P2"),
        (11009, "push", "P1"),
    ]
    events = [dict(frame=f, shot_type=k, legacy_actor_label=s,
                   contact_xy=[629.5, 319.5]) for f, k, s in sequence]
    tracks = [dict(rally_key="r", frame=10999, player_id=p, observed=True)
              for p in ("P1", "P2", "P3")]
    result = estimate_best_save("r", events, tracks)
    assert len(result["candidates"]) == 1
    assert result["candidates"][0]["reply_frame"] == 10999
    assert result["candidates"][0]["observed_players"] == 3
    assert result["best"] is None
    assert not estimate_best_save("r", events[:2], tracks)["candidates"]
