"""Regression tests for release staging. No third-party packages required."""
import shutil
import tempfile
import unittest
from pathlib import Path

from check_credits import ROOT, check


class AttributionTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.desktop = Path(directory.name)
        for name in ("LICENSE", "NOTICE", "CREDITS.md", "core/CREDITS.md"):
            target = self.desktop / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        shutil.copytree(ROOT / "core/catalog", self.desktop / "core/catalog")
        self.notices = self.desktop / "third_party"
        shutil.copytree(ROOT / "third_party/qt", self.notices / "qt")
        for file in ("INDEX.txt", "Python-LICENSE.txt"):
            (self.notices / file).write_text("test fixture")
        self.assertEqual(check(self.desktop), [])

    def test_stale_credit(self):
        (self.desktop / "core/CREDITS.md").write_text("old")
        self.assertTrue(any("CREDITS.md" in m for m in check(self.desktop)))

    def test_changed_license(self):
        (self.notices / "qt/LGPL-3.0-only.txt").write_text("changed")
        self.assertTrue(any("LGPL" in m for m in check(self.desktop)))

    def test_missing_firmware_license(self):
        folder = self.desktop / "_internal/firmware"
        folder.mkdir(parents=True)
        (folder / "test.bin").write_bytes(b"x")
        self.assertTrue(any("LICENCE.rtlwifi" in m for m in check(self.desktop)))


if __name__ == "__main__":
    unittest.main()
