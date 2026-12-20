"""Verify the reviewed preview is the exact generated PNG."""
from hashlib import sha256
from pathlib import Path
from struct import unpack
import unittest


class MediaTests(unittest.TestCase):
    def test_reviewed_tracking_preview(self):
        data = Path("docs/media/tracking-preview.png").read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(unpack(">II", data[16:24]), (1100, 860))
        self.assertEqual(sha256(data).hexdigest(), "68f820edf60bcc1a925eefb6af9df2020b30c084ebd5fd6c60158e173e8c8d96")
