"""FFmpeg integration plus strict local input tests."""
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from visiontrack.dataset import export_dataset, read_verified, decode_frame
from visiontrack.tracking import track_dataset
from visiontrack.video import encode_video, decode_video, track_video, video_path, invoke


class VideoTests(unittest.TestCase):
    def test_input_rejects_symlinks_unsupported_and_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("absent.mkv", "empty.mkv", "fake.txt"):
                path = root / name
                if name == "empty.mkv":
                    path.touch()
                if name == "fake.txt":
                    path.write_bytes(b"video")
                with self.assertRaises(ValueError):
                    video_path(path)
            target = root / "target.mkv"
            target.write_bytes(b"data")
            link = root / "link.mkv"
            link.symlink_to(target)
            with self.assertRaises(ValueError):
                video_path(link)

    def test_invalid_decoded_length_and_frame_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mock.mkv"
            path.write_bytes(b"media")
            with patch("visiontrack.video.probe", return_value={"codec": "ffv1"}):
                with patch("visiontrack.video.invoke", return_value=b"x"):
                    with self.assertRaises(ValueError):
                        decode_video(path)
                with patch("visiontrack.video.invoke", return_value=b"\0" * (121*128*80*3)):
                    with self.assertRaises(ValueError):
                        decode_video(path)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools absent")
    def test_lossless_roundtrip_and_track_parity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dataset = root / "dataset"
            export_dataset(dataset, 2026, 12)
            clip = root / "replay.mkv"
            first = encode_video(dataset, clip)
            metadata, frames = decode_video(clip)
            self.assertEqual(metadata, first)
            _, rows = read_verified(dataset)
            self.assertEqual(frames, tuple(decode_frame((dataset / item["file"]).read_bytes()) for item in rows))
            observed, expected = track_video(clip), track_dataset(dataset)
            self.assertEqual(observed["frames"], expected["frames"])
            self.assertEqual(observed["counts"], expected["counts"])
            with self.assertRaises(FileExistsError):
                encode_video(dataset, clip)
            bad = root / "bad.mkv"
            bad.write_bytes(b"arbitrary non-video")
            with self.assertRaises(ValueError):
                decode_video(bad)
