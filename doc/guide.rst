Using the GISCE distribution
============================

This fork maintains the balanced network model from pandapower 2.0.1. Its public module is called ``pandapower``. Install the GISCE distribution in a dedicated environment because both distributions provide this module.

Installation
------------

Use CPython 2.7.18 with virtualenv or CPython 3.11 with venv. From the repository root run the matching installation command inside the activated environment.

.. code-block:: console

   python -m pip install -c constraints/py27.txt .
   python -m pip install -c constraints/py311.txt .

Use the extra ``excel`` for spreadsheets, ``plot`` for Matplotlib and ``test`` for the test suite. To install a specific revision from Git, replace the final dot with ``git+https://github.com/gisce/pandapower.git@COMMIT`` and supply the full commit hash.

Modelling a distribution feeder
-------------------------------

The external grid sets the voltage reference. A transformer supplies a low-voltage line with a load and a static generator at its far end. Positive load power denotes consumption and positive generator power denotes injection. Bus voltages are expressed relative to the nominal voltage.

.. testcode::

   import pandapower as pp

   net = pp.create_empty_network()
   hv = pp.create_bus(net, vn_kv=10)
   lv = pp.create_bus(net, vn_kv=0.4)
   end = pp.create_bus(net, vn_kv=0.4)
   pp.create_ext_grid(net, hv)
   pp.create_transformer(net, hv, lv, "0.25 MVA 10/0.4 kV")
   pp.create_line(net, lv, end, 0.1, "NAYY 4x150 SE")
   pp.create_load(net, end, p_mw=0.02, q_mvar=0.004)
   pp.create_sgen(net, end, p_mw=0.005)
   pp.runpp(net, numba=False)
   assert net.converged
   assert 0.9 < net.res_bus.vm_pu.at[end] < 1.0
   assert net.res_ext_grid.p_mw.sum() > 0.015

The difference between the external grid injection and 0.015 MW accounts for network losses. Read line loading from ``res_line.loading_percent`` and transformer loading from ``res_trafo.loading_percent``. Check open switches and islands before interpreting missing voltages.

Choosing a calculation
----------------------

Use :doc:`powerflow` for AC or DC steady-state calculations and :doc:`opf` to optimise dispatch with explicit costs and operating limits. DC load flow estimates active power and voltage angles. Use the AC model to study reactive power and voltage magnitudes.

For fault currents, configure the external grid short-circuit power and impedance ratio and follow :doc:`shortcircuit`. For switching studies, build a graph with :doc:`topology` and identify buses disconnected from a source. Specify transformer taps and line lengths in the units of the :doc:`elements` reference.

If Newton iteration fails, inspect inputs with ``pp.diagnostic(net)``, check the voltage levels and initialisation, and confirm each energised island has a reference. Use the same network and parameters when comparing solver algorithms. See :doc:`networks` for radial and meshed examples.

Saving and maintaining networks
-------------------------------

Use the JSON reader for legacy GISCE files and preserve a copy before conversion. Network format version 2.0.1 uses MW and MVAr. The distribution version is tracked separately. Only load pickle files and legacy object serialisations from trusted producers. See :doc:`file_io` for supported formats.

Development and verification
----------------------------

Run ``tox -e legacy,py311`` from the checkout with Docker and a local Python 3.11 interpreter available. To inspect performance, run ``OPENBLAS_NUM_THREADS=1 python tools/benchmark.py case118`` with the package installed. Compare cold imports separately from solver time. The migration ledger records measured versions and outstanding qualification work.

Build each language using ``sphinx-build -b html -D language=ca doc build/docs/ca``, replacing both language codes for English or Spanish. Extract messages using the gettext builder, then update the PO files under ``doc/locale``. Keep code blocks and cross-reference targets consistent across languages.
