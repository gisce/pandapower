"""Build reproducible release archives with the pinned Python 3 build tools."""
import argparse
import gzip
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory


def build(destination, epoch):
    destination.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, SOURCE_DATE_EPOCH=str(epoch))
    with TemporaryDirectory() as tmp:
        subprocess.check_call([sys.executable, "setup.py", "sdist", "--dist-dir", tmp,
                               "bdist_wheel", "--dist-dir", str(destination)], env=env)
        archive, = Path(tmp).glob("*.tar.gz")
        # Setuptools copies checkout mtimes and ownership into the sdist.
        with tarfile.open(archive, "r:gz") as original, (destination / archive.name).open("wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=epoch) as compressed:
                with tarfile.open(fileobj=compressed, mode="w|") as result:
                    for member in sorted(original, key=lambda entry: entry.name):
                        data = original.extractfile(member) if member.isfile() else None
                        member.uid = member.gid = 0
                        member.uname = member.gname = ""
                        member.mtime = epoch
                        member.pax_headers = {}
                        result.addfile(member, data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=Path("dist"))
    args = parser.parse_args()
    epoch = os.environ.get("SOURCE_DATE_EPOCH") or subprocess.check_output(
        ["git", "log", "-1", "--format=%ct"]).strip()
    build(args.outdir.resolve(), int(epoch))
