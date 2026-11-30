# GISCE migration ledger

## Acceptance status — 30 November 2026

| Area | Local evidence and remaining work |
|---|---|
| Packaging | At 13e8787a all 18 clean wheel, sdist and local Git installations passed pip check and the installed IEEE 14-bus smoke test across the six interpreters. Two independent builds matched byte-for-byte and passed Twine and SHA-256 checks. |
| Power flow and file exchange | Six interpreters passed the generator, branch, ZIP and short-circuit regressions. JSON and protocol-2 pickle passed 36 writer/reader pairs. At 6bd3d050 the loader also preserved the measured -960 kvar shunt in a versionless partial export and preserved the specified ZIP fraction when only one column was present. Six interpreters passed the 15 import and numerical checks. |
| Full suite and coverage | At 8f019883 CPython 3.14 passed 449 tests without Numba and 450 with Numba, with 7/6 skips and one expected failure in each run. Coverage was 84.90% combined. The earlier six-interpreter run at dda53624 is recorded below. Partial reports from later revisions are retained for resumption. Release requires 90% on each interpreter. |
| Documentation | At 13e8787a Sphinx built 250 HTML pages, checked 2,190 distinct internal targets and found zero broken targets. Eight examples passed in each language. The Catalan and Spanish catalogs each contain reviewed translations for 405 of 3,021 current source messages, including the diagnostic guide and API options. |
| CI and release | Local tox smoke tests passed in the six environments. Offline archive metadata, checksums, changelog preparation and release-tool tests passed. Hosted Actions, Pages and hosted release rehearsal are pending. Publication also depends on the coverage and vulnerability gates. |
| Delivery | The local PR draft and raw qualification artifacts are in build/qualification. Remote publication remains subject to the local-only instruction. |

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

## Earlier qualification at dda53624

Revision dda53624 completed 18 clean installations (wheel, source archive and
Git on six interpreters). In each native environment, the pure-Python engine
passed 403 tests with seven skips and three expected failures. With Numba,
404 passed with six skips and three expected failures. The report includes
both backends. The two skips specific to optional tooling are the graph-tool
integration and the absence of Julia (five tests). A further pure-backend
test requires Numba. A separate run in the pinned Docker image exposed an
exact floating-point equality in the mixed P/Q objective test.

A comparison using the same branch-inclusive configuration on original
develop, including plotting, yielded 77.42% on Python 2.7 (10,595/13,115
statements and 3,192/4,693 branches). With PYPOWER and Numba present, the
baseline had 366 passes, six failures, five skips, six expected failures and
one unexpected pass. The earlier, narrower configuration is recorded below.

The manual now builds with three passing Sphinx examples per language, 250
HTML pages and 2,172 verified internal link targets. Auditing the full pinned
environments reported 23 advisories across eight Python 2 packages, 42 for
Pillow on Python 3.10, and zero known findings on 3.11 through 3.14.
The 90% release threshold, the complete translation of historical API text
and validation on hosted runners remain open.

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

Eight independent finite-difference tests validate the Jacobians of complex
terminal powers and currents and the Hessians of weighted complex power and
squared apparent power. They exercise both dense and sparse PYPOWER paths on a
three-bus model with a complex tap. All eight passed on 2.7, 3.10 and 3.11.
The optional Plotly tests render all three public exporters to standalone HTML
and recover the coordinates, number of branches and voltage colours. All four
Plotly tests passed on each interpreter.

Two consecutive builds from the same revision produced identical wheels and
source archives. Twine accepted both metadata records. The Sphinx builders
compiled the three languages and ran two electrical examples per language.
The internal-link check resolved 2,172 distinct targets across 249 pages.
The GISCE guide, operations chapter and OPF formulation have Catalan and
Spanish catalogs. The historical manual and generated API prose still have
untranslated strings. HTML generation alone does not validate translation
completeness.

The baseline-to-develop diff spans 39 files. Changes after v2.0.1 include the
generator sign conventions, state-estimation initialization, plotting and
graph-tool integration. On the committed qualification build at 610b2741, each
of the two mandatory interpreters and 3.10 installed the wheel, sdist and Git
revision in three separate fresh environments. All nine environments passed
pip check and solved case14 from the installed copy outside the checkout.
The wheel and sdist were built twice and compared byte for byte.

The additional interpreter probes used CPython 3.12.8, 3.13.15 and 3.14.8.
Initial runs stopped after 25 failures per interpreter. Fixes cover pandas
batch insertion, set-based indexers, the numeric dtype of optional electrical
parameters, sparse conjugate transposes, JSON indentation and scalar extraction.
The partial-observability test now verifies that a missing feeder measurement
prevents state estimation and that restoring the neighbouring bus measurements
recovers the reference voltages. Both mandatory interpreters passed it.

A solved network containing a Unicode name, NumPy arrays, pandas indices and
SciPy sparse matrices was written in JSON and protocol-2 pickle on each of six
interpreters. All 36 writer/reader combinations solved the restored network
within 1e-9 pu of the reference minimum. The legacy pandas numeric-index
classes and NumPy 2 reconstruction module needed explicit compatibility handling.


The GridCal five-bus ZIP comparison now reproduces the stored admittance,
voltages, angles and losses with the original tolerances. GridCal stamps the
impedance term into its Y matrix and holds the current phasor fixed. In the
native ZIP model the load current follows the bus voltage angle. Comparing
the same physical model removed the expected failure. A separate experiment
at fused buses exposed an actual power-balance error: demand used the mean
of the ZIP fractions and applied that fraction to static generation as well.
Accumulating the complex demand of the individual loads restores line-terminal
balance. The tests also cover cancelling nominal active power, different
power factors, scaling, an inactive load, a non-unit slack setpoint and reuse
of the previous conversion. Eleven focused checks passed on each interpreter.

On dda53624 the aggregate coverage for both backends was 82.78% on 2.7,
82.69% on 3.10 and 3.11, and 82.70% on 3.12–3.14. CI now enforces 82.6%.
The release gate continues to require 90% separately on each interpreter.
Local checks in clean environments exposed two workflow issues. The Docker
image ships virtualenv 20.0.18, whose plugin entry points conflicted with a
user-site upgrade. CI now upgrades its tools inside an isolated environment.
The clean-install script now passes an absolute Python executable to
virtualenv and checks the version inside each created environment.

The 1.6.1 OPF code and the 1.1.1 inline cost builder use different
conventions. Inline costs and paired polynomial P/Q rows are converted
separately, preserving the historical solver objective in EUR. Fourteen
focused IO and OPF checks passed on each interpreter. Candidate preparation
checks package name and version inside both archives, selects the matching
changelog entry and generates checksums. A local test checks repeat runs,
mismatched tags, incomplete changelogs and the wrong distribution name.

For Iwamoto Newton power flow, an all-PV network reduces the cubic step
equation to a linear equation. The original solver unconditionally indexed
the third root and raised IndexError. The updated solver evaluates the
positive stationary points of the squared mismatch. The lossless two-bus
angle and reactive power match the analytic transfer equations, and the
meshed IEEE 14-bus reference passed on all six interpreters.

The three documentation builds now enable strict Sphinx cross-reference
checking. All three languages passed the feeder, topology, JSON exchange,
short-circuit and OPF examples. The generated site contains 250 HTML pages
and 2,175 distinct internal link targets, with zero broken targets. The AC
power flow API parameters, initialisation and solver choices have reviewed
Catalan and Spanish messages. The older manual still requires translation.

Local tox 4.67.16 discovered all five Python 3 interpreters and ran selected
GISCE unit, phase-shifter and ZIP regressions alongside the working tree in
the pinned Python 2.7.18 Docker image. All six environments passed, including
the installed-package quickstart. The Python 2 job copies the sources into
the container and keeps its coverage reports and pip cache on the host.

The PYPOWER validator previously accepted the documented tolerance aliases
without comparing their quantities and relaxed the angle bound on solver
retries. Both names now check both branch ends and retain the caller's limits.
Reverse-oriented transformers preserve the sign of their phase shift and
the status of disconnected parallel units. A 0.95 LV tap with an 11-degree
shift reproduced independent PYPOWER results of 0.9237945543 pu, 23.69967530
degrees and 102.66403676 MW at the HV terminal. MATPOWER polynomial cost
rows now combine active and reactive coefficients for the right generator.
Eleven converter tests passed per interpreter, including an OPF checked
against its explicit quadratic objective.

JSON now records the positions of tuples within pandas object columns.
A list of coordinate pairs keeps its tuple/list distinction after decoding,
including nested tuples, dictionaries, and non-consecutive table indices.
Historical JSON without the optional metadata follows the original decoding
path. Seven JSON tests per interpreter passed, including the former expected
failure and equality of all geodata in the Oberrhein network.

## Short-circuit qualification

The original motor test evaluated two comparisons without assertions.
The historical implementation returned 0.763970 kA at the motor terminal.
It scaled a rating already in MVA by another factor of 0.001. A second
failure replaced existing source admittances at a common electrical bus.
The corrected case reproduces both stored reference values, 14.724523289 kA
and 6.1263193169 kA (original relative tolerance 1e-4). On a common 400 V
bus, an independent parallel-impedance calculation agrees at 1e-9 relative
tolerance on 1 and 25 MVA bases. The documented locked-rotor model is
expressed here with the motor rating in MVA.
[Upstream motor model](https://pandapower.readthedocs.io/en/latest/shortcircuit/voltage_source.html#asynchronous-motor)

A transformer with a 100/20 kV winding ratio on a 110/20 kV network exposed
use of the sending-end admittance at both ends and use of the HV current base
for the LV thermal result. Both terminal currents now respect the winding
ratio. The 60 Hz thermal calculation uses the network frequency, and tests
integrate the squared DC component independently, including zero and nearly
zero source resistance. The full short-circuit suite passed 40 tests on each
of the six local interpreters. The single-phase model supports maximum
initial bus current. Requests for single-phase peak, thermal or branch
results now give an explicit error before changing the network.

## Distribution networks and dependency boundaries

On a medium-length Dickert mixed cable/overhead network, the old Python 2
division rules changed both feeder topology and simultaneous demand. Three
feeders of 13 customers each previously drew 0.062700 MW on Python 2 and
0.129532390216 MW on Python 3. The calculation now uses the square-root
coincidence law and rounds up section counts on either interpreter. All six
environments reproduced the analytic demand and a minimum of 0.9600175761 pu.

The GS, FD-XB and FD-BX methods now have exercised failure, recovery and
warm-start paths against stored six-bus PYPOWER results. Dispatch tests
independently check the marginal energy price and the multiplier of a binding
capacity limit. All five cases passed on each interpreter.

The installed-package quickstart and three JSON round-trip tests exercised
the lower six boundary. Version 1.14.0 passed on 2.7, 3.10 and 3.11; its
six.moves import failed on 3.12 through 3.14. Version 1.16.0 passed there
and is now the declared minimum on those interpreters. Version 1.17.0 is
pinned in the qualified environments.
