#!/bin/sh
# Run Python 2 tests on the working tree, including uncommitted source changes.
set -eu
reports=$1
shift
cache="$reports/../pip-cache"
mkdir -p "$reports" "$cache"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e PIP_CACHE_DIR=/cache \
    -e COVERAGE_FILE=/reports/.coverage -e MPLBACKEND=Agg -e OPENBLAS_NUM_THREADS=1 -e PYTHONHASHSEED=0 \
    -v "$PWD:/src:ro" -v "$reports:/reports" -v "$cache:/cache" \
    python:2.7.18-buster@sha256:d8fac68ebdc45b8d66d53f1ed6c1532da81109a8f5532a6ca0c951ed31107d70 \
    sh -ec '
        mkdir /tmp/project
        cd /tmp/project
        cp -R /src/pandapower /src/constraints /src/setup.py /src/setup.cfg /src/README.rst \
            /src/LICENSE /src/AUTHORS /src/MANIFEST.in /src/.coveragerc .
        python -m virtualenv --no-download /tmp/tests
        export PATH=/tmp/tests/bin:$PATH
        python -m pip install -c constraints/py27.txt pip setuptools wheel
        python -m pip install -c constraints/py27.txt ".[test]"
        python -m doctest /src/tools/quickstart.txt
        python -m pytest pandapower/test --cov --cov-report=term \
            --cov-report=html:/reports/html --cov-report=xml:/reports/coverage.xml "$@"
    ' sh "$@"
