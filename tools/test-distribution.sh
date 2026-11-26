#!/bin/sh
# Run under the selected interpreter, with built distributions in dist/.
set -eu
root=$(pwd)
minor=$(python -c 'import sys; print("%d%d" % sys.version_info[:2])')
constraints="$root/constraints/py$minor.txt"
work=$(mktemp -d)
unset PYTHONPATH
export MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
for artifact in "$root"/dist/*.whl "$root"/dist/*.tar.gz; do
    envdir="$work/$(basename "$artifact")"
    if [ "$minor" = 27 ]; then
        python -m virtualenv "$envdir"
    else
        python -m venv "$envdir"
    fi
    "$envdir/bin/python" -m pip install -c "$constraints" setuptools wheel
    "$envdir/bin/python" -m pip install --no-build-isolation -c "$constraints" "$artifact"
    "$envdir/bin/python" -m pip check
    (cd "$work" && "$envdir/bin/python" "$root/tools/check_artifact.py")
done
mkdir -p reports
python -m pip install -c "$constraints" '.[test]'
python -m compileall -q pandapower
python -m doctest tools/quickstart.txt
python tools/check_exchange.py write reports
python -m pytest pandapower/test --junitxml=reports/tests.xml --cov=pandapower --cov-report=term --cov-report=xml:reports/coverage.xml --cov-report=html:reports/html --cov-fail-under="${COVERAGE_FLOOR:?}"
cp .coverage reports/coverage-data
