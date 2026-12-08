"""Tests for a source-bound, one-to-one shot evaluation."""

import pytest

from evaluation.tools.shot_benchmark import evaluate, validate_inputs


def documents():
    common = {"session_id": "S1", "media_sha256": "a" * 64, "timebase": "canonical_media_seconds", "window_s": [0, 10]}
    labels = {
        **common,
        "schema_version": 1,
        "status": "reviewed",
        "split": "held_out",
        "exhaustive": True,
        "review": {"human_verified": True},
        "shots": [
            {"time_s": 1, "family": "smash", "player_id": "P1"},
            {"time_s": 2, "family": "clear", "player_id": "P2"},
            {"time_s": 3, "family": "unknown", "player_id": None},
        ],
    }
    predictions = {
        **common,
        "schema_version": 1,
        "shots": [
            {"time_s": 1.1, "family": "smash", "player_id": "P1", "event_id": "e1"},
            {"time_s": 2.1, "family": "unknown", "player_id": None, "event_id": "e2"},
            {"time_s": 4, "family": "clear", "player_id": "P1", "event_id": "e3"},
        ],
    }
    return labels, predictions


def test_metrics_count_missed_and_spurious_and_unresolved():
    labels, predictions = documents()
    result = evaluate(labels, predictions, tolerance_s=0.2)
    assert result["matched"] == 2
    assert result["false_positives"] == result["false_negatives"] == 1
    assert result["confusion"]["smash"]["smash"] == 1
    assert result["confusion"]["clear"]["unknown"] == 1
    assert result["confusion"]["unknown"]["__missed__"] == 1
    assert result["confusion"]["__spurious__"]["clear"] == 1
    assert result["per_class"]["clear"]["recall"] == 0
    assert result["per_class"]["clear"]["precision"] == 0
    assert result["attribution"]["labelled"] == 2
    assert result["attribution"]["correct"] == 1
    assert result["attribution"]["unresolved"] == 1
    assert result["attribution"]["accuracy_all_labelled"] == 0.5
    assert result["timestamp_mae_s"] == pytest.approx(0.1)
    assert result["accuracy_claim_eligible"] is True
    assert result["detection_f1"] == pytest.approx(2 / 3)
    assert result["timestamp_rmse_s"] == pytest.approx(0.1)
    assert result["timestamp_bias_s"] == pytest.approx(0.1)
    assert result["matched_known_family"]["coverage"] == 0.5
    assert result["matched_known_family"]["accuracy_including_abstentions"] == 0.5
    assert result["matched_known_family"]["accuracy_resolved"] == 1


def test_explicit_doubles_team_agreement_does_not_imply_correct_hitter():
    labels, predictions = documents()
    labels["shots"] = [
        {"time_s": 1, "family": "smash", "player_id": "A", "team_id": "AB"},
        {"time_s": 2, "family": "clear", "player_id": "C", "team_id": "CD"},
        {"time_s": 3, "family": "drop", "player_id": "D", "team_id": "CD"},
        {"time_s": 5, "family": "drive", "player_id": "B", "team_id": None},
    ]
    predictions["shots"] = [
        {"time_s": 1, "family": "smash", "player_id": "B", "team_id": "AB", "event_id": "1"},
        # A scoring-slot/player label alone is not explicit team attribution.
        {"time_s": 2, "family": "clear", "player_id": "P2", "event_id": "2"},
        {"time_s": 5, "family": "drive", "player_id": "B", "team_id": "AB", "event_id": "3"},
        {"time_s": 7, "family": "unknown", "team_id": "AB", "event_id": "4"},
    ]
    result = evaluate(labels, predictions)
    team = result["team_attribution"]
    assert result["metric_eligibility"]["team_attribution"] is True
    assert team["labelled_truth"] == 3 and team["labelled_matched"] == 2
    assert team["correct"] == 1 and team["unresolved"] == 1 and team["missed_labelled_truth"] == 1
    assert team["accuracy_all_labelled_truth"] == pytest.approx(1 / 3)
    assert team["accuracy_resolved_matched"] == 1
    assert result["end_to_end"]["per_team"]["AB"]["precision"] == 0.5
    assert result["end_to_end"]["per_team"]["CD"]["recall"] == 0
    # The exact-class contact was attributed to the teammate, not its hitter.
    assert result["end_to_end"]["joint_contact_family_hitter"]["true_positives"] == 1


def test_unlabelled_team_stays_unavailable_even_when_people_are_labelled():
    labels, predictions = documents()
    result = evaluate(labels, predictions)
    assert result["metric_eligibility"]["team_attribution"] is False
    assert result["team_attribution"]["accuracy_all_labelled_truth"] is None
    assert result["team_attribution"]["accuracy_resolved_matched"] is None
    assert result["end_to_end"]["per_team"] == {}
    predictions["shots"][0]["team_id"] = 1
    with pytest.raises(ValueError, match="team identity"):
        evaluate(labels, predictions)


def test_matching_is_one_to_one_and_optimizes_count_before_distance():
    labels, predictions = documents()
    labels["shots"] = [{"time_s": 1, "family": "smash"}, {"time_s": 1.2, "family": "clear"}]
    predictions["shots"] = [
        {"time_s": 1.1, "family": "smash", "event_id": "a"},
        {"time_s": 1.3, "family": "clear", "event_id": "b"},
    ]
    assert evaluate(labels, predictions, tolerance_s=0.2)["matched"] == 2


@pytest.mark.parametrize(
    "change,error",
    [
        ({"session_id": "S2"}, "session"),
        ({"media_sha256": "b" * 64}, "media"),
        ({"window_s": [0, 9]}, "window"),
    ],
)
def test_prediction_source_binding(change, error):
    labels, predictions = documents()
    predictions.update(change)
    with pytest.raises(ValueError, match=error):
        validate_inputs(labels, predictions)


def test_draft_requires_opt_in_and_never_supports_accuracy_claim():
    labels, predictions = documents()
    labels["status"] = "draft"
    with pytest.raises(ValueError, match="reviewed"):
        evaluate(labels, predictions)
    assert evaluate(labels, predictions, allow_draft=True)["accuracy_claim_eligible"] is False


def test_development_and_unverified_labels_are_not_held_out_evidence():
    labels, predictions = documents()
    labels["split"] = "development"
    assert evaluate(labels, predictions)["accuracy_claim_eligible"] is False
    labels["review"]["human_verified"] = False
    with pytest.raises(ValueError, match="human"):
        evaluate(labels, predictions)


def test_duplicate_prediction_event_and_outside_window_rejected():
    labels, predictions = documents()
    predictions["shots"][1]["event_id"] = "e1"
    with pytest.raises(ValueError, match="duplicate"):
        evaluate(labels, predictions)
    labels, predictions = documents()
    labels["shots"][0]["time_s"] = 11
    with pytest.raises(ValueError, match="window"):
        evaluate(labels, predictions)


def test_reads_current_session_event_ledger_and_validates_source(tmp_path):
    import sqlite3

    from bai_engine.schema.events import Actors, Event, EventStatus, Provenance
    from bai_engine.schema.session import MediaInfo, Session, Source, SourceKind
    from evaluation.tools.shot_benchmark import predictions_from_session

    labels, _ = documents()
    session = Session(
        session_id="S1",
        title="Test",
        source=Source(kind=SourceKind.UPLOAD, uri="source.mp4", sha256="a" * 64),
        media=MediaInfo(fps_num=30, fps_den=1, n_frames=300, width=1280, height=720, duration_us=10000000),
    )
    with sqlite3.connect(tmp_path / "sessions.sqlite") as conn:
        conn.execute("CREATE TABLE sessions (session_id TEXT, body TEXT)")
        conn.execute("INSERT INTO sessions VALUES (?, ?)", ("S1", session.model_dump_json()))
    session_dir = tmp_path / "sessions" / "S1"
    session_dir.mkdir(parents=True)
    event = Event(
        session_id="S1",
        type="stroke",
        frame_start=30,
        frame_end=30,
        pts_us=1000000,
        actors=Actors(player_id="P1"),
        payload={"stroke": "smash"},
        status=EventStatus.CONFIRMED,
        provenance=Provenance(model="test"),
    )
    correction = event.correct(payload={"stroke": "clear"})
    provisional = Event(
        session_id="S1",
        type="stroke",
        frame_start=60,
        frame_end=60,
        pts_us=2000000,
        status=EventStatus.PROVISIONAL,
        provenance=Provenance(model="test"),
    )
    with sqlite3.connect(session_dir / "events.sqlite") as conn:
        conn.execute("CREATE TABLE events (seq INTEGER, body TEXT)")
        conn.executemany(
            "INSERT INTO events VALUES (?, ?)",
            [(i, e.model_dump_json()) for i, e in enumerate([event, correction, provisional], 1)],
        )
    result = predictions_from_session(tmp_path, "S1", labels)
    assert len(result["shots"]) == 1
    assert result["shots"][0]["family"] == "clear"
    assert result["shots"][0]["event_id"] == correction.event_id
    assert len(result["event_log_sha256"]) == 64
    labels["media_sha256"] = "b" * 64
    with pytest.raises(ValueError, match="binding"):
        predictions_from_session(tmp_path, "S1", labels)


def test_fractional_media_fps_predictions_can_be_evaluated(tmp_path):
    import json
    import sqlite3
    import subprocess
    import sys

    from bai_engine.schema.events import Event, EventStatus, Provenance
    from bai_engine.schema.session import MediaInfo, Session, Source, SourceKind
    from evaluation.tools.shot_benchmark import predictions_from_session

    labels, _ = documents()
    session = Session(
        session_id="S1",
        title="Test",
        source=Source(kind=SourceKind.UPLOAD, uri="source.mp4", sha256="a" * 64),
        media=MediaInfo(fps_num=30000, fps_den=1001, n_frames=300, width=1280, height=720, duration_us=10010000),
    )
    with sqlite3.connect(tmp_path / "sessions.sqlite") as conn:
        conn.execute("CREATE TABLE sessions (session_id TEXT, body TEXT)")
        conn.execute("INSERT INTO sessions VALUES (?, ?)", ("S1", session.model_dump_json()))
    session_dir = tmp_path / "sessions" / "S1"
    session_dir.mkdir(parents=True)
    event = Event(
        session_id="S1",
        type="stroke",
        frame_start=30,
        frame_end=30,
        pts_us=1001000,
        payload={"stroke": "smash"},
        status=EventStatus.CONFIRMED,
        provenance=Provenance(model="test"),
    )
    with sqlite3.connect(session_dir / "events.sqlite") as conn:
        conn.execute("CREATE TABLE events (seq INTEGER, body TEXT)")
        conn.execute("INSERT INTO events VALUES (?, ?)", (1, event.model_dump_json()))
    predictions = predictions_from_session(tmp_path, "S1", labels)
    result = evaluate(labels, predictions)
    assert result["matched"] == 1
    assert result["matches"][0]["prediction_time_s"] == pytest.approx(1.001)
    annotations = tmp_path / "labels.json"
    annotations.write_text(json.dumps(labels))
    cli = subprocess.run(
        [
            sys.executable,
            "evaluation/tools/shot_benchmark.py",
            "--session",
            "S1",
            "--annotations",
            str(annotations),
            "--data-dir",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(cli.stdout)["matched"] == 1


@pytest.mark.parametrize("review", [None, "reviewed", []])
def test_review_metadata_must_be_a_mapping(review):
    labels, predictions = documents()
    labels["review"] = review
    with pytest.raises(ValueError, match="human"):
        evaluate(labels, predictions)


def test_unknown_only_is_no_evidence_of_known_family_classification():
    labels, predictions = documents()
    labels["shots"] = [{"time_s": 1, "family": "unknown"}]
    predictions["shots"] = [{"time_s": 1, "family": "unknown", "event_id": "e1"}]
    result = evaluate(labels, predictions)
    assert result["known_family"]["truth_support"] == 0
    assert result["known_family"]["macro_f1"] is None
    assert result["known_family"]["support_weighted_f1"] is None
    assert result["known_family"]["coverage_all_truth"] is None
    assert result["metric_eligibility"]["known_family_classification"] is False


def test_support_weighted_family_f1_counts_misses_and_abstentions():
    labels, predictions = documents()
    labels["shots"] = [
        {"time_s": 1, "family": "smash"},
        {"time_s": 2, "family": "smash"},
        {"time_s": 3, "family": "smash"},
        {"time_s": 4, "family": "clear"},
        {"time_s": 5, "family": "unknown"},
    ]
    predictions["shots"] = [
        {"time_s": 1, "family": "smash", "event_id": "1"},
        {"time_s": 2, "family": "unknown", "event_id": "2"},
        {"time_s": 4, "family": "drive", "event_id": "3"},
        {"time_s": 5, "family": "clear", "event_id": "4"},
    ]
    result = evaluate(labels, predictions)["known_family"]
    assert result["truth_support"] == 4
    assert result["coverage_all_truth"] == 0.5
    # Smash F1=.5, clear and predicted-only drive F1=0. Unknown-truth match excluded.
    assert result["macro_f1"] == pytest.approx(0.5 / 3)
    assert result["support_weighted_f1"] == pytest.approx(3 * 0.5 / 4)


def test_unrecognized_family_is_rejected_instead_of_silently_scored():
    labels, predictions = documents()
    predictions["shots"][0]["family"] = "smsh"
    with pytest.raises(ValueError, match="family"):
        evaluate(labels, predictions)


def test_joint_hitter_precision_penalizes_spurious_assigned_shots():
    labels, predictions = documents()
    labels["shots"] = [{"time_s": 1, "family": "smash", "player_id": "P1"}]
    predictions["shots"] = [
        {"time_s": 1, "family": "smash", "player_id": "P1", "event_id": "right"},
        {"time_s": 2, "family": "smash", "player_id": "P1", "event_id": "extra"},
    ]
    result = evaluate(labels, predictions)
    assert result["end_to_end"]["per_person"]["P1"]["precision"] == 0.5
    assert result["end_to_end"]["per_person"]["P1"]["recall"] == 1
    assert result["end_to_end"]["joint_contact_family_hitter"]["precision"] == 0.5


def test_wrong_family_and_hitter_cannot_count_as_joint_success():
    labels, predictions = documents()
    labels["shots"] = [{"time_s": 1, "family": "smash", "player_id": "P1"}]
    predictions["shots"] = [{"time_s": 1, "family": "clear", "player_id": "P2", "event_id": "bad"}]
    result = evaluate(labels, predictions)["end_to_end"]
    assert result["per_person"]["P1"]["false_negatives"] == 1
    assert result["per_person"]["P2"]["false_positives"] == 1
    assert result["joint_contact_family_hitter"]["f1"] == 0


def test_joint_metric_reconciles_all_major_error_types():
    labels, predictions = documents()
    labels["shots"] = [{"time_s": t, "family": "smash", "player_id": "P1"} for t in range(1, 6)]
    predictions["shots"] = [
        {"time_s": 1, "family": "smash", "player_id": "P1", "event_id": "correct"},
        {"time_s": 2, "family": "clear", "player_id": "P1", "event_id": "wrong_family"},
        {"time_s": 3, "family": "smash", "player_id": "P2", "event_id": "wrong_hitter"},
        {"time_s": 4, "family": "smash", "player_id": None, "event_id": "unresolved"},
        {"time_s": 6, "family": "smash", "player_id": "P1", "event_id": "spurious"},
    ]
    result = evaluate(labels, predictions)["end_to_end"]["joint_contact_family_hitter"]
    assert (result["true_positives"], result["false_positives"], result["false_negatives"]) == (1, 4, 4)
    assert result["precision"] == result["recall"] == result["f1"] == 0.2
