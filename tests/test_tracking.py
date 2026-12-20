from pathlib import Path
import tempfile
import unittest

from visiontrack.dataset import Box, export_dataset, read_verified
from visiontrack.detection import Detection
from visiontrack.tracking import Tracker, center2, track_dataset


def target(x, y=10, label="red"):
    return Detection(label, Box(x-2, y-2, x+2, y+2), 16)


class TrackingTests(unittest.TestCase):
    def test_direction_and_line_touch(self):
        tracker = Tracker(max_distance=20, line_x=64)
        for frame, x in enumerate((50, 64, 64, 70, 64, 50)):
            row = tracker.step(frame, [target(x)])
            self.assertEqual(row["tracks"][0]["track_id"], 1)
        self.assertEqual(tracker.counts, {"left_to_right": 1, "right_to_left": 1})

    def test_one_to_one_and_class_consistent_assignments(self):
        tracker = Tracker(max_distance=20)
        previous = tracker.step(0, [target(20), target(25, 30)])
        current = tracker.step(1, [target(23, 30), target(24), target(24, label="green")])
        self.assertEqual(len({d["track_id"] for d in current["tracks"]}), 3)
        previous_ids = {d["track_id"]: d["box"][1] for d in previous["tracks"]}
        self.assertEqual({d["track_id"]: d["box"][1] for d in current["tracks"]
                          if d["label"] == "red"}, previous_ids)

    def test_missed_frames_not_counted_and_track_expiry(self):
        tracker = Tracker(max_distance=16, max_missed=1, line_x=64)
        tracker.step(0, [target(60)])
        tracker.step(1, [])
        again = tracker.step(2, [target(70)])
        self.assertEqual(again["tracks"][0]["track_id"], 1)
        self.assertEqual(again["events"], [])
        tracker.step(3, [])
        tracker.step(4, [])
        new = tracker.step(5, [target(70)])
        self.assertEqual(new["tracks"][0]["track_id"], 2)
        self.assertEqual(tracker.counts["left_to_right"], 0)

    def test_deterministic_tie_and_bounds(self):
        a, b = Tracker(), Tracker()
        for i, detections in enumerate(([target(20), target(28)],
                                         [target(24, 9), target(24, 11)])):
            self.assertEqual(a.step(i, detections), b.step(i, reversed(detections)))
        with self.assertRaises(ValueError):
            a.step(3, [])
        with self.assertRaises(ValueError):
            Tracker(max_distance=0)
        with self.assertRaises(ValueError):
            Tracker(line_x=128)

    def test_scene_counts_and_id_consistency(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo"
            export_dataset(root, 2026, 48)
            result = track_dataset(root)
            self.assertEqual(result, track_dataset(root))
            self.assertEqual(result["tracks_created"], 4)
            self.assertEqual(result["counts"], {"left_to_right": 2, "right_to_left": 2})
            _, annotations = read_verified(root)
            identities = {}
            for row, truth in zip(result["frames"], annotations):
                by_box = {(tuple(t["box"]), t["label"]): t["object_id"] for t in truth["objects"]}
                for track in row["tracks"]:
                    ident = by_box[(tuple(track["box"]), track["label"])]
                    identities.setdefault(ident, track["track_id"])
                    self.assertEqual(identities[ident], track["track_id"])
            self.assertEqual(len(set(identities.values())), 4)
            self.assertEqual(sum(len(row["events"]) for row in result["frames"]), 4)
