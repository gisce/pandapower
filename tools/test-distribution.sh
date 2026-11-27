#!/bin/sh
# Run under the selected interpreter, with built distributions in dist/.
set -eu
root=$(pwd)
minor=$(python -c 'import sys; print("%d%d" % sys.version_info[:2])' | tail -n 1)
constraints="$root/constraints/py$minor.txt"
sh tools/check_installations.sh
unset PYTHONPATH
export MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
mkdir -p reports
python -m pip install -c "$constraints" '.[test]'
python -m compileall -q pandapower
python -m doctest tools/quickstart.txt
python tools/check_exchange.py write reports
python -m pytest pandapower/test --junitxml=reports/tests.xml --cov=pandapower --cov-report=term --cov-report=xml:reports/coverage.xml --cov-report=html:reports/html --cov-fail-under="${COVERAGE_FLOOR:?}"
cp .coverage reports/coverage-data
python -m pip install -c "$constraints" '.[acceleration]'
python -m pytest -q pandapower/test/api/test_diagnostic.py::test_numba_comparison \
    pandapower/test/converter/test_from_ppc.py::test_case24 --junitxml=reports/accelerated.xml
