import json
from pathlib import Path
import tempfile
import unittest

from visiontrack.dataset import (Box, WIDTH, HEIGHT, PALETTE, dataset_bytes, decode_frame,
                                 encode_frame, export_dataset, read_verified, scenes)


class DatasetTests(unittest.TestCase):
    def test_deterministic_bytes_and_seed_variation(self):
        first = dataset_bytes(2026, 12)
        self.assertEqual(first, dataset_bytes(2026, 12))
        self.assertNotEqual(first, dataset_bytes(2027, 12))
        self.assertEqual(len(first), 14)

    def test_box_pixels_match_visible_ground_truth(self):
        for _, pixels, objects in scenes(0, 12):
            self.assertEqual(pixels, decode_frame(encode_frame(pixels)))
            self.assertEqual(len(objects), 4)
            occupied = set()
            for obj in objects:
                box = Box(*obj["box"])
                for y in range(box.y1, box.y2):
                    for x in range(box.x1, box.x2):
                        self.assertNotIn((x, y), occupied)
                        occupied.add((x, y))
                        i = (y * WIDTH + x) * 3
                        self.assertEqual(tuple(pixels[i:i + 3]), PALETTE[obj["label"]])
            for y in range(HEIGHT):
                for x in range(WIDTH):
                    if (x, y) not in occupied:
                        i = (y * WIDTH + x) * 3
                        self.assertNotIn(tuple(pixels[i:i + 3]), PALETTE.values())

    def test_export_replay_and_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "dataset"
            export_dataset(root, 42, 12)
            manifest, rows = read_verified(root)
            self.assertEqual(manifest["seed"], 42)
            self.assertEqual(len(rows), 12)
            with self.assertRaises(FileExistsError):
                export_dataset(root, 42, 12)
            frame = root / "frame-0000.ppm"
            original = frame.read_bytes()
            frame.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
            with self.assertRaises(ValueError):
                read_verified(root)
            frame.write_bytes(original)
            extra = root / "extra.txt"
            extra.write_text("unexpected")
            with self.assertRaises(ValueError):
                read_verified(root)

    def test_manifest_tampering_and_bad_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "dataset"
            export_dataset(root, 1, 12)
            manifest = root / "manifest.json"
            data = json.loads(manifest.read_bytes())
            data["synthetic_only"] = False
            manifest.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                read_verified(root)
        for seed, frames in [(-1, 12), (True, 12), (0, 11), (0, 121)]:
            with self.assertRaises(ValueError):
                dataset_bytes(seed, frames)
        with self.assertRaises(ValueError):
            Box(1, 1, 0, 3)
        with self.assertRaises(ValueError):
            decode_frame(b"P6\n")
