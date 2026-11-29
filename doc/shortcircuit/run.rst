====================================
Running a Short-Circuit Calculation
====================================

The short circuit calculation is carried out with the calc_sc function:

.. autofunction:: pandapower.shortcircuit.calc_sc


This minimum-current example models the external grids as the only sources. Their specified fault level is 100 MVA at 110 kV. Converter fault contributions are disabled. The line resistance uses a final conductor temperature of 80 °C.

.. testcode::

    import numpy as np
    import pandapower.shortcircuit as sc
    import pandapower.networks as nw

    net = nw.mv_oberrhein()
    net.ext_grid["s_sc_min_mva"] = 100
    net.ext_grid["rx_min"] = 0.1

    net.sgen["current_source"] = False
    net.line["endtemp_degree"] = 80
    sc.calc_sc(net, case="min")
    expected_ka = 100. / (np.sqrt(3.) * 110.)
    np.testing.assert_allclose(net.res_bus_sc.ikss_ka.loc[net.ext_grid.bus], expected_ka, rtol=1e-9)
    assert (net.res_bus_sc.ikss_ka > 0).all()

Single-phase calculations in this fork provide maximum initial bus currents. Minimum single-phase current, single-phase branch currents, peak current and thermal current require a different calculation. Requesting those combinations raises an explicit error.
