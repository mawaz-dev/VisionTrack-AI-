import importlib.util
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from visiontrack.demo import build_demo, verify_demo

MEDIA = bool(shutil.which("ffmpeg") and shutil.which("ffprobe") and importlib.util.find_spec("PIL"))


class DemoValidationTests(unittest.TestCase):
    def test_frame_bound_and_existing_path(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                build_demo(root/"large", frames=49)
            self.assertFalse((root/"large").exists())
            with self.assertRaises(FileExistsError):
                build_demo(root, frames=12)
            self.assertTrue(root.exists())


@unittest.skipUnless(MEDIA, "Pillow and FFmpeg/FFprobe required for media demo")
class CompleteDemoTests(unittest.TestCase):
    def test_pipeline_integrity_and_media(self):
        with TemporaryDirectory() as tmp:
            bundle = Path(tmp)/"bundle"
            report = build_demo(bundle, frames=12, include_native=False)
            self.assertTrue(report["video_tracking_parity"])
            self.assertEqual(report["summary"]["matched_instances"], 48)
            self.assertEqual(report["summary"]["idf1"], 1)
            self.assertEqual(report["summary"]["zone_occupancy_mae"], 0)
            self.assertNotEqual(report["seed"], report["training_seed"])
            self.assertEqual(report["annotated_media"]["frames"], 12)
            self.assertTrue((bundle/"preview.png").read_bytes().startswith(b"\x89PNG"))
            self.assertEqual(json.loads((bundle/"api-response.json").read_text())["metrics"]["tp"], 48)
            self.assertEqual(verify_demo(bundle), report)
            # Opening the analytics DB read-only or checking the manifest does not change the evidence.
            (bundle/"zones.json").write_text("{}")
            with self.assertRaises(ValueError):
                verify_demo(bundle)


class CommittedDemoMediaTests(unittest.TestCase):
    def test_reviewed_media_hashes(self):
        from hashlib import sha256
        from struct import unpack
        png = Path("docs/media/demo-preview.png").read_bytes()
        mp4 = Path("docs/media/demo-replay.mp4").read_bytes()
        self.assertEqual(unpack(">II", png[16:24]), (640,448))
        self.assertEqual(mp4[4:8], b"ftyp")
        self.assertEqual(sha256(png).hexdigest(), "df1c28b82f67095f1b8dc4af452f8bf009342dce3697dd839c71072041782fb7")
        self.assertEqual(sha256(mp4).hexdigest(), "80e50e5658adca9578ba78799f09357ebbc9eb4dc912330a3c19314d8d12864e")
