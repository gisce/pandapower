"""Verify the GISCE version and produce offline release notes and checksums."""
import argparse
from email.parser import BytesParser
import hashlib
from pathlib import Path
import re
import runpy
import tarfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
NUMBER = r"(?:0|[1-9][0-9]*)"
STABLE = r"\.".join([NUMBER] * 3)


def release_notes(version):
    lines = (ROOT / "CHANGELOG.rst").read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines[:-1]):
        if line in ("GISCE " + version, "GISCE " + version + " (unreleased)"):
            break
    else:
        raise ValueError("Missing changelog entry for GISCE " + version)
    body = []
    for pos in range(index + 2, len(lines)):
        if pos + 1 < len(lines) and re.fullmatch("-{3,}", lines[pos + 1]):
            break
        body.append(lines[pos])
    notes = "\n".join(body).strip()
    if not notes:
        raise ValueError("Empty release notes for GISCE " + version)
    return "GISCE pandapower " + version + "\n\n" + notes + "\n"


def check_archive(path, version):
    if path.suffix == ".whl":
        with zipfile.ZipFile(path) as archive:
            metadata, = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
            raw = archive.read(metadata)
    else:
        with tarfile.open(path) as archive:
            metadata, = [m for m in archive if m.isfile() and m.name.count("/") == 1
                         and m.name.endswith("/PKG-INFO")]
            raw = archive.extractfile(metadata).read()
    headers = BytesParser().parsebytes(raw, headersonly=True)
    if (headers["Name"].lower().replace("_", "-"), headers["Version"]) != ("gisce-pandapower", version):
        raise ValueError("Distribution metadata mismatch in " + path.name)


def prepare(version, tag=None, artifacts=None):
    pattern = STABLE if tag is not None else STABLE + r"(?:\.dev" + NUMBER + ")?"
    if not re.fullmatch(pattern, version) or (tag is not None and tag != "gisce-v" + version):
        raise ValueError("Invalid GISCE version or tag for " + version)
    notes = release_notes(version)
    if artifacts is not None:
        wheel, = artifacts.glob("*.whl")
        source, = artifacts.glob("*.tar.gz")
        checksums = []
        for path in (wheel, source):
            check_archive(path, version)
            checksums.append(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name)
        (artifacts / "RELEASE_NOTES.md").write_text(notes, encoding="utf-8")
        (artifacts / "SHA256SUMS").write_text("\n".join(checksums) + "\n", encoding="ascii")
    print(notes, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="Require a stable version and an exact gisce-v tag")
    parser.add_argument("--artifacts", type=Path, help="Validate both archives in this directory")
    args = parser.parse_args()
    prepare(runpy.run_path(str(ROOT / "pandapower" / "_version.py"))["__version__"],
            args.tag, args.artifacts)
