.. _conventions:

Unit System and Conventions
===========================

Parameter names
---------------

A suffix identifies the unit of a quantity. The prefixes ``min_`` and ``max_`` denote its lower and upper bounds. Use the same conventions when adding a parameter.

.. csv-table::
   :file: nameing1.csv
   :delim: ;
   :widths: 30, 30

.. csv-table::
   :file: nameing2.csv
   :delim: ;
   :widths: 30, 30

Balanced three-phase quantities
-------------------------------

Voltages are line-to-line RMS values. Currents are RMS line currents. Active power in MW, reactive power in Mvar and apparent power in MVA are totals for all three phases. Their magnitudes satisfy :math:`|S| = \sqrt{3}\,V_{LL}\,|I|`. Transformer iron losses are entered in kW as ``pfe_kw``.

Per-unit values
---------------

Each bus uses its nominal line-to-line voltage ``net.bus.vn_kv`` as its voltage base. For a 20 kV bus, 0.98 pu corresponds to 19.6 kV. The system apparent power base ``net.sn_mva`` defaults to 1 MVA. Specify the original base when importing per-unit impedances.

Power signs
-----------

For ``gen``, ``sgen`` and ``ext_grid``, positive P and Q indicate injection into the network. For ``load``, ``shunt``, ``ward``, ``xward``, ``storage`` and the net demand in ``res_bus``, positive P and Q indicate absorption. For example, charging storage consumes active power.

At each line or transformer terminal, a positive value denotes power entering the branch. Adding the active powers at both terminals gives the branch losses. In this single-bus example the external grid supplies the difference between a load and a static generator.

.. testcode::

   import pandapower as pp

   net = pp.create_empty_network()
   bus = pp.create_bus(net, 20.)
   pp.create_ext_grid(net, bus)
   pp.create_load(net, bus, p_mw=0.7, q_mvar=0.2)
   pp.create_sgen(net, bus, p_mw=0.25, q_mvar=0.05)
   pp.runpp(net, numba=False)
   assert abs(net.res_ext_grid.p_mw.iloc[0] - 0.45) < 1e-10
   assert abs(net.res_ext_grid.q_mvar.iloc[0] - 0.15) < 1e-10

Frequency
---------

The network defaults to 50 Hz. Line charging susceptance depends on frequency and capacitance. Series reactance is supplied in ohms per kilometre. Choose reactances appropriate to the modelled frequency. Frequency also enters the short-circuit peak factor :math:`\kappa`.
