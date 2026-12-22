from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import unittest

from scripts.source_release import ROOT, build, verify, write_entry


class SourceReleaseTests(unittest.TestCase):
    def test_reproducible_source_archive(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            first, second = root / "first.zip", root / "second.zip"
            one, two = build(first), build(second)
            self.assertEqual(one, two)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertTrue(verify(first, ROOT)["source_tree_matched"])
            self.assertFalse(verify(first)["source_tree_matched"])
            with self.assertRaises(FileExistsError):
                build(first)

    def test_tamper_and_unsafe_member_rejected(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "first.zip"
            build(source)
            for label, extra in (("tampered", False), ("unsafe", True)):
                changed = root / (label + ".zip")
                with ZipFile(source) as original, ZipFile(changed, "x") as target:
                    for item in original.infolist():
                        data = original.read(item)
                        if not extra and item.filename.endswith("/README.md"):
                            data += b"modified"
                        target.writestr(item, data)
                    if extra:
                        write_entry(target, "../escape", b"invalid")
                with self.assertRaises(ValueError):
                    verify(changed)


if __name__ == "__main__":
    unittest.main()
