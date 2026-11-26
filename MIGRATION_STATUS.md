# GISCE migration ledger

## Provenance and baseline

The working branch is `py3migration`. Remote `develop` and the unmodified
baseline are `12e68eff41c1bb71436901d96867ce9571102600` (April 2019).
There are 2,905 reachable commits, 62 since upstream tag v2.0.1. The fork's
master points to v2.0.1. Fifteen remote tags span v1.1.1 through v2.0.1.
Two GISCE-authored commits, a9aeb33c and b3a77c88, carry the same missing
version lookup fix on fix_load_json and fix_161_comp_from_json. Neither is
in develop. The latter branch also includes upstream estimator changes.
The two unbalanced_pf branches have separate histories and are preserved
as separate development lines. Their algorithms are outside develop.

The public API creates pandas tables, converts them to internal PYPOWER
arrays, solves via NumPy/SciPy and maps results back to original indices.
Topology uses NetworkX. Numba accelerates selected kernels. Optional
integrations include graph-tool, geographic plotting, Excel, PYPOWER and Julia.
Setuptools used Travis YAML to derive classifiers and duplicated the version.
Travis exercised Python 3.4–3.7. The previous coverage configuration omitted
plotting and measured lines only. Sphinx sources and tutorials are in English.
The suite includes reference load flow, OPF, short circuit, state estimation,
conversion, network, plotting and topology cases. Seven inherited xfail
decorators include unresolved convergence, graph indexing and JSON issues.

## Measurement protocol

Extract the baseline using `git archive 12e68eff` into an empty directory.
Run from that directory with PYTHONPATH pointing to it, OPENBLAS_NUM_THREADS=1
and MPLBACKEND=Agg. Run tools/benchmark.py in separate processes for
simple_four_bus_system, case14 and case118. The JSON records Linux process
peak RSS in KiB, wall times in seconds and AC/DC results. These first samples
are observations, not regression thresholds. Raw results are in benchmarks/.
Run pytest on pandapower/test with --cov=pandapower --cov-branch.
CPython 2.7.18 solved all three cases. CPython 3.11.18 failed before collection
on the removed collections.MutableMapping import. Its baseline coverage and
numerical results are unavailable.

## Work in progress

Reconcile the GISCE JSON fix, check data conversion and solver results,
exercise both full suites, and measure branch-inclusive coverage including
plotting. Packaging, clean installations, benchmarks with JIT, CI, release
validation, documentation in en/ca/es and additional interpreters remain
open until their results are recorded below.
