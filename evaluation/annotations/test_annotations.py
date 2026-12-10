"""Fast invariants for the independent annotation/evaluation code."""

import unittest

import numpy as np
from align import choose_sequence, local_cost, score_constraint
from evaluate import event_match, interval_error, iou_box, mask_from_rle


class Metrics(unittest.TestCase):
    def test_interval_semantics(self):
        self.assertEqual(interval_error(12, [10, 12]), 0)
        self.assertEqual(interval_error(8, [10, 12]), 2)
        self.assertEqual(interval_error(15, [10, 12]), 3)
        with self.assertRaises(ValueError):
            interval_error(2, [5, 1])

    def test_event_one_to_one(self):
        r = event_match([10, 11, 20], [[9, 11], [20, 20]], 0)
        self.assertEqual((r["tp"], r["fp"], r["fn"]), (2, 1, 0))
        self.assertAlmostEqual(r["f1"], 0.8)

    def test_event_empty_and_missed(self):
        self.assertIsNone(event_match([], [], 2)["f1"])
        self.assertEqual(event_match([], [[3, 4]], 2)["fn"], 1)

    def test_iou(self):
        self.assertEqual(iou_box([0, 0, 2, 2], [0, 0, 2, 2]), 1)
        self.assertEqual(iou_box([0, 0, 1, 1], [2, 2, 3, 3]), 0)
        self.assertAlmostEqual(iou_box([0, 0, 2, 2], [1, 0, 3, 2]), 1 / 3)

    def test_masks(self):
        m = mask_from_rle({"raster_shape": [2, 2], "rle": [[0, 1], [3, 1]]}, [1, 1, 3, 3], (4, 4))
        self.assertEqual(int(m.sum()), 2)
        self.assertEqual(m[1, 1], 1)
        self.assertEqual(m[2, 2], 1)
        with self.assertRaises(ValueError):
            mask_from_rle({"raster_shape": [2, 2], "rle": [[3, 2]]}, [0, 0, 2, 2], (2, 2))


class Alignment(unittest.TestCase):
    @staticmethod
    def r(duration=2):
        return {
            "reference_start": 100,
            "reference_end": 100 + duration,
            "relative": np.array([0, duration]),
            "targets": np.array([[[1, 1], [10, 10]], [[1, 1], [10, 10]]], np.float32),
            "game": 1,
            "pre_score": (0, 0),
            "post_score": (1, 0),
        }

    def test_injective_match_and_missing_evidence(self):
        p = np.full((5, 2, 2), np.nan, np.float32)
        p[:, 0] = [1, 1]
        p[:, 1] = [10, 10]
        o = np.ones(5, bool)
        costs = local_cost(p, o, self.r())
        np.testing.assert_array_equal(costs, [0, 0, 0])
        o[0] = False
        self.assertTrue(np.isinf(local_cost(p, o, self.r())[0]))
        p[:, 1] = np.nan
        self.assertGreater(local_cost(p, np.ones(5, bool), self.r())[0], 0)

    def test_sequence_skip_nonoverlap(self):
        a = np.array([0, 20, 10, 20, 8, 20, 20, 20], dtype=float)
        b = np.array([0, 5, 15, 2, 3, 10, 20, 20], dtype=float)
        chosen = choose_sequence([a, b], [self.r(), self.r()], 10, skip_penalty=100)
        self.assertEqual(chosen, [0, 3])
        self.assertEqual(choose_sequence([np.full(8, np.inf)], [self.r()], 10), [None])

    def test_score_conflict(self):
        r = self.r(1)
        s = np.array([[1, 0, 0], [1, 0, 0], [2, 0, 0], [2, 0, 0], [-1, -1, -1]])
        c, pre, _known = score_constraint(np.zeros(4), r, s)
        self.assertEqual(c[0], 0)
        self.assertTrue(np.isinf(c[1]))
        self.assertTrue(np.isinf(c[2]))
        self.assertTrue(np.isinf(c[3]))
        self.assertEqual(pre[0], 2)
        c, _, _ = score_constraint(np.zeros(3), r, np.full((4, 3), -1))
        self.assertTrue(np.all(np.isfinite(c)))


if __name__ == "__main__":
    unittest.main()
