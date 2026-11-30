=======================
Short-Circuit Currents
=======================

This calculation uses an equivalent voltage source at the fault location. The external grid short-circuit power and its resistance-to-reactance ratio define the source impedance. The calculated initial symmetrical current is reported in kA in ``net.res_bus_sc.ikss_ka``.

Use ``fault="3ph"`` for a balanced three-phase fault or ``fault="2ph"`` for a line-to-line fault. Maximum single-phase ground faults use ``fault="1ph"`` and require zero-sequence data. The solver raises ``NotImplementedError`` for minimum single-phase faults. Branch fault-current results are experimental, particularly for transformers.

At a 20 kV bus supplied by a 250 MVA short-circuit source, the three-phase short-circuit current equals the short-circuit power divided by the line-to-line voltage and the square root of three. A passive feeder increases the impedance to a fault at its remote end.

.. testcode::

   import math
   import pandapower as pp
   from pandapower.shortcircuit import calc_sc

   net = pp.create_empty_network()
   source = pp.create_bus(net, vn_kv=20.)
   end = pp.create_bus(net, vn_kv=20.)
   pp.create_ext_grid(net, source, s_sc_max_mva=250., rx_max=0.1)
   pp.create_line_from_parameters(net, source, end, length_km=1.,
                                  r_ohm_per_km=0.2, x_ohm_per_km=0.1,
                                  c_nf_per_km=0., max_i_ka=0.3)
   calc_sc(net, fault="3ph", case="max")
   currents = net.res_bus_sc.ikss_ka
   assert abs(currents.at[source] - 250. / (math.sqrt(3.) * 20.)) < 1e-8
   assert 0. < currents.at[end] < currents.at[source]

.. seealso::

   `IEC 60909-0:2016 <https://webstore.iec.ch/publication/24100>`_

.. toctree:: 
    :maxdepth: 1
    
    ikss
    ip
    ith
