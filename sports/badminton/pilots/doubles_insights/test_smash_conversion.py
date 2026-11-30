from smash_conversion import estimate_smash_conversion


def estimate(*events):
    return estimate_smash_conversion([{"key": "r", "rally_id": 1}], {"r": events})


def stroke(frame, shot="smash", side="P1", outcome=None):
    return dict(id=str(frame), frame=frame, shot_type=shot, legacy_actor_label=side,
                suggested_outcome=outcome)


def test_reply_and_repeated_event_id():
    result = estimate(stroke(140, "push", "P2"), stroke(100), stroke(100))
    assert (result["attempts"], result["conversion"]) == (1, 0.0)
    assert result["events"][0]["next_frame"] == 140
    assert result["events"][0]["outcome"] == "returned"


def test_explicit_terminal_winner_and_incomplete_rally():
    assert estimate(stroke(12, outcome="winner"))["conversion"] == 1
    assert estimate(stroke(12))["conversion"] is None
    assert estimate()["conversion"] is None


def test_conflicts_and_unknown_sides():
    for events in [(stroke(12, outcome="winner"), stroke(22, "push", "P2")),
                   (stroke(12), stroke(22, "drop", None)),
                   (stroke(12), stroke(22, "push", "P1"))]:
        result = estimate(*events)
        assert result["unresolved"] == 1 and result["conversion"] is None


def test_never_use_contact_from_next_rally():
    result = estimate_smash_conversion(
        [{"key": "a", "rally_id": 1}, {"key": "b", "rally_id": 2}],
        {"a": [stroke(100)], "b": [stroke(120, "push", "P2")]})
    assert result["events"][0]["next_frame"] is None
