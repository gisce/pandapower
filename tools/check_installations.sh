#!/bin/sh
# Validate both archives and an immutable Git checkout outside the source tree.
set -eu
root=$(pwd)
python=$("${PYTHON:-python}" -c 'import sys; print(sys.executable)' | tail -n 1)
minor=$("$python" -c 'import sys; print("%d%d" % sys.version_info[:2])' | tail -n 1)
constraints="$root/constraints/py$minor.txt"
artifacts=${1:-"$root/dist"}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
unset PYTHONPATH
export MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1
for source in "$artifacts"/*.whl "$artifacts"/*.tar.gz "git+file://$root@$(git rev-parse HEAD)"; do
    envdir="$work/$(basename "$source")"
    if [ -n "${VIRTUALENV:-}" ]; then
        "$VIRTUALENV" --no-download -p "$python" "$envdir"
    elif [ "$minor" = 27 ]; then
        "$python" -m virtualenv "$envdir"
    else
        "$python" -m venv "$envdir"
    fi
    actual=$("$envdir/bin/python" -c 'import sys; print("%d%d" % sys.version_info[:2])' | tail -n 1)
    test "$actual" = "$minor"
    "$envdir/bin/python" -m pip install -c "$constraints" pip setuptools wheel
    "$envdir/bin/python" -m pip install --no-build-isolation -c "$constraints" "$source"
    "$envdir/bin/python" -m pip check
    (cd "$work" && "$envdir/bin/python" "$root/tools/check_artifact.py")
done
