from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from visiontrack.dataset import Box, export_dataset
from visiontrack.zones import Zone, analyze_zones, observations, parse_zones, summarize_zone, validate_zones


class ZoneTests(unittest.TestCase):
    def setUp(self):
        self.zone = Zone("test", Box(10, 0, 20, 80))

    def frame(self, x, track_id=1):
        return {} if x is None else {track_id: ("red", Box(x, 0, x+2, 2))}

    def test_half_open_boundary(self):
        self.assertTrue(self.zone.contains(Box(9, 0, 11, 2)))  # center exactly 10
        self.assertFalse(self.zone.contains(Box(19, 0, 21, 2)))  # center exactly 20
        self.assertFalse(self.zone.contains(Box(8, 0, 11, 2)))  # center 9.5

    def test_complete_visit_counts(self):
        result = summarize_zone([self.frame(x) for x in (0, 10, 12, 20)], self.zone)
        self.assertEqual([e["type"] for e in result["events"]], ["entry", "exit"])
        self.assertEqual([e["frame"] for e in result["events"]], [1, 3])
        self.assertEqual(result["summary"]["complete_visits"], 1)
        self.assertEqual(result["summary"]["object_frames"], 2)
        self.assertAlmostEqual(result["visits"][0]["observed_seconds"], 2/12, places=6)

    def test_missing_and_censored_not_inferred(self):
        result = summarize_zone([self.frame(x) for x in (10, None, 10, 20, 10)], self.zone)
        self.assertEqual([e["type"] for e in result["events"]], ["exit", "entry"])
        self.assertEqual([v["end_reason"] for v in result["visits"]], ["missing", "exit", "sequence_end"])
        self.assertEqual(result["summary"]["complete_visits"], 0)
        self.assertIsNone(result["summary"]["mean_complete_visit_seconds"])

    def test_validation(self):
        with self.assertRaises(ValueError):
            validate_zones([self.zone, self.zone])
        with self.assertRaises(ValueError):
            parse_zones([["bad", "20", "0", "10", "80"]])
        with self.assertRaises(ValueError):
            Zone("bad name", self.zone.box)
        obj = {"track_id": 1, "label": "red", "box": [0,0,2,2]}
        with self.assertRaises(ValueError):
            observations([{"frame": 0, "tracks": [obj, obj]}])
        with self.assertRaises(ValueError):
            observations([{"frame": 1, "tracks": []}])

    def test_synthetic_occupancy_vs_identity_continuity(self):
        with TemporaryDirectory() as tmp:
            data = Path(tmp) / "scene"
            export_dataset(data, 2026, 24)
            zones = (self.zone, Zone("full", Box(0, 0, 128, 80)), Zone("center", Box(40,0,88,80)))
            clean = analyze_zones(data, zones)
            strict = analyze_zones(data, zones, max_distance=1)
            for zone in clean["zones"].values():
                self.assertEqual(zone["evaluation"]["occupancy_mae"], 0)
                self.assertEqual(zone["evaluation"]["absolute_errors"], dict.fromkeys(
                    ("entries","exits","complete_visits","object_frames"), 0))
            self.assertEqual(clean["zones"]["full"]["observed"]["summary"]["object_frames"], 96)
            self.assertEqual(strict["zones"]["center"]["evaluation"]["occupancy_mae"], 0)
            self.assertGreater(strict["zones"]["center"]["evaluation"]["absolute_errors"]["entries"], 0)
