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

## Implementation checkpoints

Both interpreters passed the five new GISCE and AC/DC regressions. Loading a
network used to reset an explicit sn_mva to 1. The converter now preserves
the MVA base, handles absent version metadata, and renames legacy units using
a snapshot of dictionary items. Stored schema and GISCE distribution versions
are independent. Local sdist and py2.py3 wheel builds passed Twine checks.
The Python 3 suite exposed failures in switched-bus estimation cleanup and
single-phase fault currents. Five focused estimator and short-circuit tests
passed after correcting index alignment and complex-array access.

The original Python 2 full suite had 364 passes, six failures, seven skips,
six expected failures and one unexpected pass. The latter exercised the
NetworkX fallback despite its graph-tool test name. The updated matrix also
exercises Python 3.10.9. Initial full runs passed 375 tests per interpreter.
Both mandatory interpreters separately passed 12 PYPOWER/Numba and regression
checks. The original run measured 10,234/11,693 statements and 3,145/4,140
branches with plotting omitted. Modern reports include plotting.

The independent IEC 60909 example and legacy version fixtures now run on
both stacks. Additional fixes cover sparse matrices in Python 3-to-2 pickle
exchange, reactive PWL cost indexing, polynomial cost and Hessian evaluation
for generator row zero, voltage-angle detection at line endpoints and BFSW
reference-bus indexing across islands. Numerical acceptance tolerances are
unchanged. The reactive PWL test uses a tighter interior-point stopping
criterion to resolve the cost minimum at its kink.

The 395-test verification run exposed one discrepancy in all three environments.
Closing the switches of example_simple and adding a line around a phase-shifting
transformer produced 1.025282 pu with BFSW where Newton-Raphson gave 0.856676 pu.
BFSW had removed the shift during iteration and rotated a downstream subtree
after convergence. That ignores the circulating current in a closed loop. The
solver now factors the reduced complex admittance for shifted networks and
uses the resulting open-circuit voltage and current-to-voltage map during the
sweep. For networks without phase shift it retains the original DLF matrix.
PV correction uses the network MVA base. Reactive limits are applied after PV
convergence to avoid classifying a generator by a transient iterate. Seven
focused tests passed on all three interpreters, including a closed-form
parallel-transformer check on 1 MVA and 10 MVA bases.
