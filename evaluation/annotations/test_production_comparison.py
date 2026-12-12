import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from compare_production import compare_person, decode_ocr, matching, project_h, score_events, trace_metrics


class ComparisonTests(unittest.TestCase):
    def test_sampled_rss_is_not_reported_as_a_kernel_high_water_mark(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            samples = root / "resource-samples.jsonl"
            samples.write_text('{"rss_kib":120}\n{"rss_kib":150}\n')
            result = trace_metrics(root)
            self.assertIsNone(result["process_peak_rss_kib_from_sampled_kernel_hwm"])
            self.assertEqual(result["process_max_sampled_rss_kib"], 150)
            samples.write_text('{"rss_kib":120,"kernel_high_water_rss_kib":180}\n{"rss_kib":140}\n')
            result = trace_metrics(root)
            self.assertEqual(result["process_peak_rss_kib_from_sampled_kernel_hwm"], 180)
            self.assertNotIn("process_max_sampled_rss_kib", result)

    def test_interval_matching_one_to_one(self):
        p = [
            {"frame_idx": 3, "family": "drop"},
            {"frame_idx": 4, "family": "unknown"},
            {"frame_idx": 9, "family": "smash"},
        ]
        r = [{"interval": [3, 4], "family": "drop"}, {"interval": [9, 10], "family": "smash"}]
        hits = matching(p, r, 0)
        self.assertEqual(len(hits), 2)
        self.assertEqual(len(set(i for i, j in hits)), 2)
        scores = score_events(p, r, [0], True)["0"]
        self.assertEqual(scores["detection"]["fp"], 1)
        self.assertEqual(scores["detection"]["fn"], 0)

    def test_nonexhaustive_does_not_count_false_positive(self):
        p = [{"frame_idx": 2, "family": "unknown"}, {"frame_idx": 200, "family": "drop"}]
        r = [{"interval": [2, 2], "family": "smash"}]
        result = score_events(p, r, [0], False)["0"]
        self.assertNotIn("precision", result["detection"])
        self.assertEqual(result["detection"]["reference_recall"], 1)
        self.assertEqual(result["class_on_matched_known"]["resolved"], 0)

    def test_name_bound_only(self):
        self.assertEqual(decode_ocr([["INTANON", 7], ["AN S.Y.", 6]]), [6, 7])
        self.assertIsNone(decode_ocr([["P1", 6], ["P2", 7]]))
        self.assertIsNone(decode_ocr([["AN S.Y.", 6], ["AN S.Y.", 7]]))

    def test_projection(self):
        self.assertTrue(np.allclose(project_h(np.eye(3), [[1.0, 2.0]]), [[1.0, 2.0]]))
        self.assertIsNone(project_h(np.zeros((3, 3)), [[1.0, 2.0]]))

    def test_missing_pose_is_missing_not_zero_error(self):
        truth = [
            {
                "name": "A",
                "court_side": "near",
                "bbox_xyxy": [0, 0, 100, 100],
                "visible_pose_joints_xy": {"nose": [2, 2]},
                "racket": {"head_center_xy": None},
            }
        ]
        result = compare_person({"f": 10, "p": []}, truth, np.ones(2))[0]
        self.assertEqual(result["joint_predicted"], 0)
        self.assertIsNone(result["pck10_conditional"])
        self.assertEqual(result["pck10_end_to_end"], 0)


if __name__ == "__main__":
    unittest.main()
