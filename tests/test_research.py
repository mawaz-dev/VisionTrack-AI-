from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from visiontrack.research import aggregate, run_study, save_study


class ResearchTests(unittest.TestCase):
    def test_matched_design_and_raw_aggregation(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "study"
            report = save_study(root, (2028, 2027), (60, 100), 12)
            self.assertEqual(json.loads((root / "results.json").read_bytes()), report)
            self.assertIn("Count error", (root / "results.md").read_text())
            self.assertEqual(len(report["rows"]), 8)
            self.assertEqual(len(report["aggregates"]), 4)
            self.assertEqual(report["aggregates"], aggregate(report["rows"]))
            self.assertEqual(set(report["holdout_manifest_sha256"]), {"2027", "2028"})
            for row in report["aggregates"]:
                self.assertEqual(row["sequences"], 2)
                self.assertEqual(row["truth_observations"], 96)
                self.assertEqual(row["tp"] + row["fn"], 96)
                if row["gain_percent"] == 60 and row["detector"] == "threshold":
                    self.assertEqual(row["detection_f1"], 0)
                    self.assertEqual(row["idf1"], 0)
                elif row["gain_percent"] == 100:
                    self.assertEqual(row["detection_f1"], 1)
            with self.assertRaises(ValueError):
                save_study(root, (2027, 2028), (100,), 12)

    def test_invalid_design(self):
        for seeds, gains in (
            ((2026, 2027), (60,)), ((2027, 2027), (60,)),
            ((2027, 2028), (0,)), ((2027, 2028), (60, 60)),
        ):
            with self.assertRaises(ValueError):
                run_study(seeds, gains, 12)


if __name__ == "__main__":
    unittest.main()
