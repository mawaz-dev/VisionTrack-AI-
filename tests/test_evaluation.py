from collections import Counter
from pathlib import Path
import tempfile
import unittest

from visiontrack.dataset import export_dataset
from visiontrack.evaluation import evaluate_tracking, global_identity_assignment, score_sequence
from visiontrack.model import fit


def truth(frame, identities=(1,)):
    return {"frame": frame, "objects": [{"object_id": i, "label": "red", "box": [10*i, 10, 10*i+4, 14]}
                                       for i in identities]}


def tracked(frame, entries):
    return {"frame": frame, "tracks": [{"track_id": track, "label": "red",
                                     "box": [10*truth_id, 10, 10*truth_id+4, 14], "area": 16}
                                     for track, truth_id in entries]}


class EvaluationTests(unittest.TestCase):
    def test_global_assignment_not_greedy(self):
        weights = Counter({(1, 1): 5, (1, 2): 4, (2, 1): 4})
        self.assertEqual(global_identity_assignment(weights, [1, 2]), (8, [(1, 2), (2, 1)]))

    def test_perfect_detection_but_identity_switch(self):
        result = score_sequence([truth(0), truth(1)],
                                [tracked(0, [(1, 1)]), tracked(1, [(2, 1)])])
        self.assertEqual(result["tp"], 2)
        self.assertEqual(result["id_switches"], 1)
        self.assertEqual(result["mota"], 0.5)
        self.assertEqual(result["idf1"], 0.5)
        self.assertEqual((result["idtp"], result["idfp"], result["idfn"]), (1, 1, 1))

    def test_gap_fragmentation_and_false_positive(self):
        result = score_sequence([truth(i) for i in range(3)],
                                [tracked(0, [(1, 1), (3, 2)]), tracked(1, []), tracked(2, [(1, 1)])])
        self.assertEqual(result["id_switches"], 0)
        self.assertEqual(result["fragmentations"], 1)
        self.assertEqual((result["tp"], result["fp"], result["fn"]), (2, 1, 1))
        self.assertEqual(result["idf1"], 0.666667)

    def test_invalid_duplicate_id_and_empty_metrics(self):
        with self.assertRaises(ValueError):
            score_sequence([truth(0, (1, 2))], [tracked(0, [(1, 1), (1, 2)])])
        with self.assertRaises(ValueError):
            score_sequence([truth(0)], [tracked(1, [])])
        empty = score_sequence([], [])
        self.assertIsNone(empty["idf1"])
        self.assertIsNone(empty["mota"])

    def test_actual_stress_scenarios(self):
        with tempfile.TemporaryDirectory() as tmp:
            train, held = Path(tmp) / "train", Path(tmp) / "held"
            export_dataset(train, 2026, 12)
            export_dataset(held, 2027, 24)
            model = fit(train)
            with self.assertRaises(ValueError):
                evaluate_tracking(train, model)
            study = evaluate_tracking(held, model)
            self.assertEqual(study["expected_counts"], {"left_to_right": 2, "right_to_left": 2})
            basic = study["studies"]["clean_default"]
            self.assertEqual(basic["metrics"]["idf1"], 1.0)
            self.assertEqual(basic["metrics"]["id_switches"], 0)
            self.assertEqual(basic["observed_counts"], study["expected_counts"])
            strict = study["studies"]["clean_strict_gate"]["metrics"]
            self.assertGreater(strict["id_switches"], 0)
            self.assertLess(strict["idf1"], 1.0)
            self.assertEqual(study["studies"]["dimmed_threshold"]["metrics"]["fn"], 96)
            learned = study["studies"]["dimmed_learned"]
            self.assertEqual(learned["metrics"]["idf1"], 1.0)
            self.assertEqual(learned["observed_counts"], study["expected_counts"])
