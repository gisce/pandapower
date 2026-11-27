Operation and maintenance
=========================

Where are the inputs and results?
---------------------------------

The public creation functions populate element tables such as ``net.trafo``. The converter builds the bus, branch and generator arrays used by the solver. The result mapper writes voltages and powers back to tables such as ``net.res_bus``, using the original element indices. Run the calculation again after editing a table.

Why is a bus voltage missing?
-----------------------------

Check whether the bus is in service, whether its switches are closed and whether it has a path to an external grid. A successful calculation may leave disconnected buses without results. For a connected network that fails to converge, check the transformer ratio, the impedance units and the reactive power limits.

How do I reproduce a discrepancy?
---------------------------------

Save the network before running the calculation. Record the package revision, Python and dependency versions, solver, MVA base, transformer model, switch states, tolerance and use of Numba. Compare bus results by index and include both the unit and the reference value. Report security issues privately to the maintainers.

Support and releases
--------------------

The GISCE distribution uses the import name ``pandapower``. Keep the upstream distribution in a separate environment. Python 2.7 reached the end of upstream support in 2020. Isolate legacy workers and use trusted input files. Each supported interpreter has its own dependency constraints and test reports.

Run the release workflow manually for a dry run. A release requires a matching version and tag, clean artifact installations, passing tests and at least 90 percent coverage. The changelog records changes to the distribution. The migration ledger records qualification results and known limitations.

Electrical terminology
----------------------

A bus represents an electrical node. The slack bus supplies the power imbalance and fixes the phase reference. A per-unit voltage is the ratio of the measured voltage to the nominal voltage at the bus. Line loading is expressed relative to permissible current. A radial network has a single path between connected nodes, while a meshed network contains a closed path.


Voltage-dependent loads
-----------------------

The ZIP model splits nominal complex power into impedance, current and constant-power shares. The three shares scale with squared voltage magnitude, voltage magnitude and unity, respectively. The current share follows the bus voltage angle and preserves its power factor. To compare with a fixed current phasor, evaluate its complex power at the actual complex bus voltage.
