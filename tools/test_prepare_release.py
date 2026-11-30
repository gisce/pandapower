"""Exercise the local release gates without creating a Git ref or publishing."""
import hashlib
from io import BytesIO
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

import prepare_release


class ReleasePreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        root = patch.object(prepare_release, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        (self.root / "CHANGELOG.rst").write_text(
            "GISCE 2.1.0\n-----------\n\n- Current changes.\n\nPrior\n-----\n\n- Older changes.\n")
        self.wheel = self.root / "gisce_pandapower-2.1.0-py2.py3-none-any.whl"
        self.sdist = self.root / "gisce_pandapower-2.1.0.tar.gz"
        self.metadata = b"Metadata-Version: 2.1\nName: gisce-pandapower\nVersion: 2.1.0\n"
        with zipfile.ZipFile(self.wheel, "w") as wheel:
            wheel.writestr("gisce_pandapower-2.1.0.dist-info/METADATA", self.metadata)
        with tarfile.open(self.sdist, "w:gz") as source:
            entry = tarfile.TarInfo("gisce_pandapower-2.1.0/PKG-INFO")
            entry.size = len(self.metadata)
            source.addfile(entry, BytesIO(self.metadata))

    def test_matching_tag_artifacts_and_repeat(self):
        for run in range(2):
            prepare_release.prepare("2.1.0", "gisce-v2.1.0", self.root)
            checksums = (self.root / "SHA256SUMS").read_text().splitlines()
            self.assertEqual(checksums, [hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name
                                        for path in (self.wheel, self.sdist)])
            self.assertEqual((self.root / "RELEASE_NOTES.md").read_text(),
                             "GISCE pandapower 2.1.0\n\n- Current changes.\n")

    def test_mismatched_tag_dev_version_and_missing_notes(self):
        for version, tag in [("2.1.0", "gisce-v2.2.0"), ("2.1.0.dev0", "gisce-v2.1.0.dev0"),
                             ("2.1.1", None), ("02.1.0", None)]:
            with self.assertRaises(ValueError):
                prepare_release.prepare(version, tag)

    def test_different_distribution_is_rejected(self):
        with zipfile.ZipFile(self.wheel, "w") as wheel:
            wheel.writestr("other.dist-info/METADATA",
                           self.metadata.replace(b"gisce-pandapower", b"pandapower"))
        with self.assertRaises(ValueError):
            prepare_release.prepare("2.1.0", artifacts=self.root)
        self.assertFalse((self.root / "SHA256SUMS").exists())


if __name__ == "__main__":
    unittest.main()
