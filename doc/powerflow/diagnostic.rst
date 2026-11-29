Diagnosing power-flow failures
==============================

Call :func:`pandapower.diagnostic` when a network fails to converge or when reviewing imported element tables. It runs independent checks and returns findings keyed by check name. Some checks run a power flow and update result tables. Use a copy if you need to keep the results of an earlier operating point.

Inspect the findings
--------------------

In this example a 20 kV bus supplies a load but the model lacks an external grid. The dictionary identifies the missing reference. Adding the known supply at that bus makes this one-bus model solvable.

.. testcode::

   import pandapower as pp

   grid = pp.create_empty_network()
   bus = pp.create_bus(grid, 20.)
   pp.create_load(grid, bus, p_mw=0.2, q_mvar=0.05)
   findings = pp.diagnostic(grid, report_style=None)
   assert findings["no_ext_grid"] is True
   pp.create_ext_grid(grid, bus)
   pp.runpp(grid, numba=False)
   assert abs(grid.res_ext_grid.p_mw.at[0] - 0.2) < 1e-10

Use the element indices in a finding to look up the original rows. With a detailed or compact report, also inspect the log for checks that raised an exception. A missing dictionary key alone cannot distinguish a successful check from one that raised an exception.

.. image:: /pics/diagnostic/diag_results_dict.png
   :width: 42em
   :alt: Example diagnostic result dictionary
   :align: center

Check the model
---------------

Start with bus references, in-service islands and the switch configuration. Check the nominal voltages on lines and transformer windings, voltage controllers sharing a bus, and the signs of load and generator powers. Compare element parameters with their standard types and inspect branches with very small resistance or reactance.

If the power flow fails, the overload check retries with load or generation scaling set to 0.001 by default (0.1% of the specified power). A separate check retries with all switches closed. A successful retry helps locate the cause. Confirm the real switching state and operating powers before changing the model.

Report options
--------------

Use ``report_style="detailed"`` for element-level explanations, ``"compact"`` for a summary, or ``None`` to collect findings without printing a report. With ``warnings_only=True``, the report focuses on checks that found a problem.

.. image:: /pics/diagnostic/diag_detailed_report.png
   :width: 42em
   :alt: Detailed and compact diagnostic reports
   :align: center

.. image:: /pics/diagnostic/diag_warnings_only.png
   :width: 42em
   :alt: Diagnostic output with warning filtering enabled and disabled
   :align: center

.. autofunction:: pandapower.diagnostic
