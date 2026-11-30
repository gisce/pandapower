import numpy as np
import pytest

import pandapower as pp


@pytest.mark.parametrize("capacity,transfer,local_price", [(20., 20., 30.), (40., 30., 5.)])
def test_dc_line_congestion_and_marginal_demand_cost(capacity, transfer, local_price):
    net = pp.create_empty_network(sn_mva=100.)
    source = pp.create_bus(net, 110., index=3)
    sink = pp.create_bus(net, 110., index=9)
    grid = pp.create_ext_grid(net, source, min_p_mw=0., max_p_mw=80.,
                              min_q_mvar=-100., max_q_mvar=100.)
    gen = pp.create_gen(net, sink, p_mw=1., controllable=True, min_p_mw=0., max_p_mw=80.,
                        min_q_mvar=-100., max_q_mvar=100.)
    line = pp.create_line_from_parameters(net, source, sink, length_km=10., r_ohm_per_km=0.01,
                                          x_ohm_per_km=0.2, c_nf_per_km=0.,
                                          max_i_ka=capacity / (110. * np.sqrt(3.)),
                                          max_loading_percent=100.)
    load = pp.create_load(net, sink, p_mw=30., controllable=False)
    pp.create_poly_cost(net, grid, "ext_grid", cp1_eur_per_mw=5.)
    pp.create_poly_cost(net, gen, "gen", cp1_eur_per_mw=30.)
    pp.rundcopp(net)
    assert net.OPF_converged
    # The cheap source supplies up to the transfer limit. The local unit supplies the rest.
    np.testing.assert_allclose([net.res_ext_grid.p_mw.at[grid], net.res_gen.p_mw.at[gen]],
                               [transfer, 30. - transfer], atol=1e-6, rtol=0)
    np.testing.assert_allclose(net.res_line.loc[line, ["p_from_mw", "p_to_mw"]],
                               [transfer, -transfer], atol=1e-6, rtol=0)
    expected_angle = -np.rad2deg(transfer * 2. / 110.**2)
    assert net.res_bus.va_degree.at[sink] == pytest.approx(expected_angle, abs=1e-8)
    np.testing.assert_allclose(net.res_bus.lam_p.loc[[source, sink]], [5., local_price],
                               atol=1e-6, rtol=0)
    cost = net.res_cost
    assert abs(cost - (5. * transfer + 30. * (30. - transfer))) < 1e-6
    # Both operating points have the same binding constraints. The objective
    # increment is exactly the marginal price times the extra demand.
    net.load.at[load, "p_mw"] += 0.01
    pp.rundcopp(net)
    assert abs(net.res_cost - cost - 0.01 * local_price) < 1e-6
