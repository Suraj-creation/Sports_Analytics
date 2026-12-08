from types import SimpleNamespace
from unittest.mock import MagicMock, call

import pytest

from bai_engine.runtime import runner as runtime


def _runner(monkeypatch, perception):
    r = runtime.SessionRunner.__new__(runtime.SessionRunner)
    r.session_id = "s"
    r.repo = MagicMock()
    r.repo.get.return_value = SimpleNamespace(media=object(), profile="p", source=SimpleNamespace(sha256="x"), meta={})
    r.settings = SimpleNamespace(profiles_dir="unused")
    r.plan = SimpleNamespace(frames_per_segment=120, fps=30)
    r.shared = SimpleNamespace(stop=MagicMock(), playhead=0)
    r.shared.stop.is_set.return_value = False
    r.bus = MagicMock()
    r._transcode_error = None
    sport = MagicMock()
    sport.degraded.return_value = []
    sport.drain_tracks.return_value = []
    r._create_sport = MagicMock(return_value=sport)
    r._sample_keyframes = MagicMock(return_value=[])
    r._perceive = MagicMock(return_value=perception)
    r._drain_commands = MagicMock()
    r._publish_tracks = MagicMock()
    r._progress = MagicMock()
    r._status = MagicMock()
    r._apply_carried = MagicMock()
    monkeypatch.setattr(runtime, "load_profile", lambda *_: SimpleNamespace(name="test", lead_buffer_s=1))
    monkeypatch.setattr(runtime, "SegmentDecoder", lambda *_: object())
    monkeypatch.setattr(runtime, "hls_status", lambda *_: SimpleNamespace(segments=1, ended=True))
    return r, sport


@pytest.mark.parametrize("perception", [SimpleNamespace(start=0, end=76), {"start": 0, "end": 76}])
def test_final_partial_segment_reports_actual_perception_end(monkeypatch, perception):
    r, sport = _runner(monkeypatch, perception)
    r._analyse()
    r._progress.assert_called_once_with(76, 30.0)
    sport.ingest.assert_called_once_with(perception)
    assert r._publish_tracks.call_args_list == [call([], 0, 76), call([], 0, 76)]


@pytest.mark.parametrize("perception", [
    SimpleNamespace(start=1, end=76), {"start": 0, "end": 120}, {"start": 0, "end": -1},
    {"start": False, "end": 76}, {"start": 0},
])
def test_invalid_perception_is_rejected_before_ingest_or_progress(monkeypatch, perception):
    r, sport = _runner(monkeypatch, perception)
    with pytest.raises(ValueError, match="invalid frame bounds"):
        r._analyse()
    sport.ingest.assert_not_called()
    sport.flush.assert_not_called()
    r._progress.assert_not_called()
    r._publish_tracks.assert_not_called()


def test_empty_completed_playlist_cannot_report_analysis_success(monkeypatch):
    r, sport = _runner(monkeypatch, {"start": 0, "end": 76})
    monkeypatch.setattr(runtime, "hls_status", lambda *_: SimpleNamespace(segments=0, ended=True))
    with pytest.raises(runtime.MediaError, match="No canonical frames"):
        r._analyse()
    sport.ingest.assert_not_called()
    sport.flush.assert_not_called()
    r._progress.assert_not_called()


def test_growing_playlist_cannot_bridge_a_short_interior_segment(monkeypatch):
    r, sport = _runner(monkeypatch, {"start": 0, "end": 76})
    states = iter([SimpleNamespace(segments=1, ended=False), SimpleNamespace(segments=2, ended=True)])
    monkeypatch.setattr(runtime, "hls_status", lambda *_: next(states))
    r._perceive.side_effect = [{"start": 0, "end": 76}, {"start": 120, "end": 239}]
    with pytest.raises(ValueError, match="Non-contiguous canonical"):
        r._analyse()
    sport.ingest.assert_called_once_with({"start": 0, "end": 76})
    r._progress.assert_called_once_with(76, 30.0)
    sport.flush.assert_not_called()
