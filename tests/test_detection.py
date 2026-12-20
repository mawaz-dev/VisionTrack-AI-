from fractions import Fraction
from pathlib import Path
import tempfile
import unittest

from visiontrack.dataset import Box, WIDTH, HEIGHT, PALETTE, export_dataset, scenes
from visiontrack.detection import Detection, detect, evaluate, iou, match, metrics


class DetectionTests(unittest.TestCase):
    def test_exact_boxes_from_pixels_only(self):
        for _, pixels, truth in scenes(2026, 12):
            detections = detect(pixels)
            self.assertEqual(sorted((d.label, d.box.as_list()) for d in detections),
                             sorted((t["label"], t["box"]) for t in truth))
            self.assertTrue(all(d.area == (d.box.x2 - d.box.x1) * (d.box.y2 - d.box.y1) for d in detections))

    def test_components_and_diagonal_connectivity(self):
        pixels = bytearray(WIDTH * HEIGHT * 3)
        for x, y in [(0, 0), (1, 0), (2, 1), (8, 8)]:
            offset = (y * WIDTH + x) * 3
            pixels[offset:offset+3] = bytes(PALETTE["red"])
        result = detect(pixels, min_area=2)
        self.assertEqual(result, [Detection("red", Box(0, 0, 2, 1), 2)])
        self.assertEqual(len(detect(pixels, min_area=1)), 3)
        self.assertFalse(detect(bytes(WIDTH * HEIGHT * 3)))

    def test_one_to_one_class_and_iou(self):
        a, b = Box(0, 0, 4, 4), Box(2, 0, 6, 4)
        self.assertEqual(iou(a, b), Fraction(1, 3))
        truth = [{"object_id": 1, "label": "red", "box": a.as_list()}]
        detections = [Detection("red", a, 16), Detection("red", a, 16), Detection("blue", a, 16)]
        matches = match(detections, truth)
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0][2], 1)
        self.assertIsNone(metrics(0, 0, 0, [])["f1"])
        self.assertEqual(metrics(0, 1, 1, [])["f1"], 0.0)

    def test_maximum_cardinality_matching(self):
        # First detection can match both truths; second only matches first.
        a, b = Box(0, 0, 8, 8), Box(4, 0, 12, 8)
        flexible = Box(2, 0, 10, 8)
        ds = [Detection("red", flexible, 64), Detection("red", a, 64)]
        truth = [{"object_id": i, "label": "red", "box": box.as_list()} for i, box in enumerate((a, b))]
        self.assertEqual(len(match(ds, truth)), 2)

    def test_replay_metrics_and_failure_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "d"
            export_dataset(root, 42, 12)
            report = evaluate(root)
            self.assertEqual(report["overall"], {"tp": 48, "fp": 0, "fn": 0,
                             "precision": 1.0, "recall": 1.0, "f1": 1.0, "mean_matched_iou": 1.0})
            self.assertEqual(report, evaluate(root))
            missed = evaluate(root, min_area=WIDTH*HEIGHT)
            self.assertEqual(missed["overall"]["fn"], 48)
            self.assertIsNone(missed["overall"]["precision"])
            with self.assertRaises(ValueError):
                evaluate(root, min_area=0)
