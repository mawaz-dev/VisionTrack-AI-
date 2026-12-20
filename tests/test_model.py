from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from visiontrack.dataset import export_dataset, PALETTE
from visiontrack.model import fit, classifier, validate, write_model, read_model, evaluate_holdout
from visiontrack.tracking import track_dataset


class ModelTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.train = self.root / "train"
        self.test = self.root / "held"
        export_dataset(self.train, 2026, 12)
        export_dataset(self.test, 2027, 12)

    def test_deterministic_training_and_safe_json_replay(self):
        model = fit(self.train)
        self.assertEqual(model, fit(self.train))
        path = self.root / "model.json"
        write_model(self.train, path)
        self.assertEqual(model, read_model(path))
        with self.assertRaises(FileExistsError):
            write_model(self.train, path)
        broken = deepcopy(model)
        broken["model"]["classes"]["red"]["centroid"][0] -= 1
        with self.assertRaises(ValueError):
            validate(broken)
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            read_model(path)

    def test_classifier_uses_learned_parameters_and_rejects_unknown(self):
        predict = classifier(fit(self.train))
        for label, rgb in PALETTE.items():
            self.assertEqual(predict(*rgb), label)
            self.assertEqual(predict(*(c*60//100 for c in rgb)), label)
        self.assertIsNone(predict(31, 31, 31))
        self.assertIsNone(predict(255, 255, 0))

    def test_seed_disjoint_holdout_clean_and_dimmed(self):
        model = fit(self.train)
        with self.assertRaises(ValueError):
            evaluate_holdout(self.train, model)
        report = evaluate_holdout(self.test, model)
        for name in ("clean", "dimmed"):
            metrics = report["studies"][name]["learned"]["overall"]
            self.assertEqual(metrics["tp"], 48)
            self.assertEqual(metrics["fp"], 0)
            self.assertEqual(metrics["fn"], 0)
        self.assertLess(report["studies"]["dimmed"]["threshold"]["overall"]["recall"], 1.0)

    def test_model_tracking_matches_threshold_on_clean_holdout(self):
        a = track_dataset(self.test)
        b = track_dataset(self.test, classifier=classifier(fit(self.train)))
        self.assertEqual(a, b)
