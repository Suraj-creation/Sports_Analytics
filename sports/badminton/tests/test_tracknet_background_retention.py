"""Camera-shot background history stays bounded without changing live-shot input."""

from collections import deque

import numpy as np
import pytest

from bai_badminton.perception.tracknet import HEIGHT, WIDTH, BackgroundModel, TrackNetV3, _median_background


def detector():
    model = TrackNetV3.__new__(TrackNetV3)
    model.seq_len, model.in_dim, model.batch, model.threshold = 8, 27, 2, 0.5
    model.bg = BackgroundModel(every=1, capacity=4, refresh=1)
    observed = []

    def forward(inputs):
        observed.extend(float(tensor[0, 0, 0]) * 255 for tensor in inputs)
        return np.zeros((len(inputs), 8, HEIGHT, WIDTH), np.float32)

    model._forward = forward
    return model, observed


def frame(value):
    return np.full((36, 64, 3), value, np.uint8)


@pytest.mark.parametrize("first_shot, count", [(0, 12), (10**12, 64)])
def test_completed_camera_shots_do_not_accumulate_background_images(first_shot, count) -> None:
    model, _ = detector()
    for offset in range(count):
        shot = first_shot + 17 * offset
        model.detect([frame(offset + 10)], shots=[shot])
        for history in (model.bg._samples, model.bg._median, model.bg._since, model.bg._count):
            assert set(history) <= {shot}, "Background state retained an unreachable completed camera shot"


def test_live_shot_history_and_cut_chunk_backgrounds_are_preserved() -> None:
    model, observed = detector()
    model.detect([frame(10), frame(20)], shots=[7, 7])
    assert observed[-1] == pytest.approx(15)
    model.detect([frame(30), frame(40)], shots=[7, 7])
    assert observed[-1] == pytest.approx(25)
    # Both shot backgrounds are needed until all windows in this call finish.
    model.detect([frame(50), frame(200)], shots=[7, 8])
    assert observed[-2:] == pytest.approx([35, 200])
    model.detect([frame(210)], shots=[8])
    assert observed[-1] == pytest.approx(205)


def test_first_shot_keeps_its_seeded_background() -> None:
    model, observed = detector()
    model.bg.seed(0, [np.full((HEIGHT, WIDTH, 3), 90, np.uint8)] * 3)
    model.detect([frame(10)], shots=[0])
    assert observed == pytest.approx([90])


@pytest.mark.parametrize("count", [1, 2, 3, 20, 119, 120])
def test_tiled_uint8_median_is_byte_identical_to_original_and_keeps_samples(count) -> None:
    rng = np.random.default_rng(915)
    # Include odd height to cover a partial last tile and known 0/255 extrema.
    samples = deque(
        rng.integers(0, 256, (35, 51, 3), dtype=np.uint8) for _ in range(count)
    )
    samples[0][0, 0] = [0, 255, 254]
    if count > 1:
        samples[1][0, 0] = [255, 254, 255]
    before = [image.copy() for image in samples]
    expected = np.median(np.stack(samples), axis=0).astype(np.uint8)
    result = _median_background(samples)
    np.testing.assert_array_equal(result, expected)
    assert result.dtype == np.uint8
    for image, original in zip(samples, before, strict=True):
        np.testing.assert_array_equal(image, original)
        assert not np.shares_memory(result, image)


def test_background_refresh_allocates_only_one_spatial_tile(monkeypatch) -> None:
    samples = deque(np.full((HEIGHT, WIDTH, 3), value, np.uint8) for value in range(20))
    original_stack = np.stack
    shapes = []

    def stack(images):
        assert len({image.shape for image in images}) == 1
        shapes.append(images[0].shape)
        return original_stack(images)

    monkeypatch.setattr(np, "stack", stack)
    result = _median_background(samples)
    assert np.all(result == 9)  # floor of 9.5, not rounded
    assert shapes and sum(shape[0] for shape in shapes) == HEIGHT
    assert all(shape[0] <= 16 and shape[1:] == (WIDTH, 3) for shape in shapes)


@pytest.mark.parametrize(
    "samples",
    [
        [],
        [np.empty((3, 4, 3), np.float32)],
        [np.empty((3, 4), np.uint8)],
        [np.empty((0, 4, 3), np.uint8)],
        [np.empty((3, 4, 3), np.uint8), np.empty((4, 4, 3), np.uint8)],
    ],
)
def test_invalid_background_storage_fails_explicitly(samples) -> None:
    with pytest.raises(ValueError, match="background median"):
        _median_background(deque(samples))


def test_refresh_seed_eviction_and_cut_match_original_median_schedule() -> None:
    model = BackgroundModel(every=2, capacity=4, refresh=3)
    # Maintain the former behavior as an independent reference. Seeding
    # intentionally leaves the observation sampling counters unchanged.
    samples = deque([frame(7), frame(18), frame(29)], maxlen=4)
    model.seed(0, list(samples))
    expected = np.median(np.stack(samples), axis=0).astype(np.uint8)
    np.testing.assert_array_equal(model.get(0, frame(0)), expected)
    since = 0
    for index, value in enumerate(range(30, 54)):
        image = frame(value)
        model.observe(0, image)
        if index % 2 == 0:
            samples.append(image)
            since += 1
            if since >= 3:
                expected = np.median(np.stack(samples), axis=0).astype(np.uint8)
                since = 0
        np.testing.assert_array_equal(model.get(0, image), expected)
        assert model._since[0] == since
        assert model._count[0] == index + 1
    model.observe(1, frame(200))
    model.retain({1})
    np.testing.assert_array_equal(model.get(1, frame(0)), frame(200))
    assert all(set(history) == {1} for history in (model._samples, model._median, model._since, model._count))
