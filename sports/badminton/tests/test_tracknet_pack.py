"""Byte-exact normalized RGB model input with bounded direct packing."""

import numpy as np
import pytest

from bai_badminton.perception.tracknet import HEIGHT, WIDTH, BackgroundModel, TrackNetV3


def legacy_pack(model, small, shots, spans):
    windows = []
    for indices in spans:
        background = model.bg.get(shots[indices[0]], small[indices[0]])
        stack = np.concatenate([background[None], np.stack([small[i] for i in indices])], axis=0)
        windows.append(np.moveaxis(stack, -1, 1).reshape(model.in_dim, HEIGHT, WIDTH))
    return np.stack(windows).astype(np.float32) / 255.0


@pytest.mark.parametrize("length", [1, 4, 8])
def test_direct_window_pack_exact_bytes_and_background_with_cut_and_tail(length):
    rng = np.random.default_rng(316)
    model = TrackNetV3.__new__(TrackNetV3)
    model.seq_len, model.in_dim = length, (length + 1) * 3
    model.bg = BackgroundModel()
    # Include a shot with a seeded background, a shot with the raw fallback,
    # actual preceding frames, an overlap and repeated within-shot tail padding.
    small = [rng.integers(0, 256, (HEIGHT, WIDTH, 3), dtype=np.uint8) for _ in range(length + 3)]
    small[0] = small[0][:, ::-1]  # exercise noncontiguous RGB view
    shots = [7] * length + [8] * 3
    model.bg.seed(7, [np.full((HEIGHT, WIDTH, 3), (19, 45, 231), np.uint8)])
    spans = [
        list(range(length)),
        [min(length + 1 + j, length + 2) for j in range(length)],
    ]
    if length > 1:
        spans.append([min(length + j, length + 2) for j in range(length)])
    original = [frame.copy() for frame in small]
    expected = legacy_pack(model, small, shots, spans)
    actual = model._pack_windows(small, shots, spans)
    assert actual.dtype == np.float32 and actual.flags.c_contiguous
    assert actual.tobytes() == expected.tobytes()
    for frame, old in zip(small, original, strict=True):
        np.testing.assert_array_equal(frame, old)
