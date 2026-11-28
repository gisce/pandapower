# -*- coding: utf-8 -*-

# Copyright (c) 2016-2019 by University of Kassel and Fraunhofer Institute for Energy Economics
# and Energy System Technology (IEE), Kassel. All rights reserved.


import numpy as np
import pytest

import pandapower as pp
import pandapower.shortcircuit as sc

@pytest.fixture
def motor_net():
    net = pp.create_empty_network()
    b1 = pp.create_bus(net, vn_kv=0.4)
    b2 = pp.create_bus(net, vn_kv=0.4)
    pp.create_ext_grid(net, b1, s_sc_max_mva=10., rx_max=0.1)
    pp.create_line_from_parameters(net, from_bus=b1, to_bus=b2, length_km=1., r_ohm_per_km=0.3211,
                                   x_ohm_per_km=0.06911504, c_nf_per_km=0, max_i_ka=1)
    pp.create_sgen(net, b2, p_mw=0.11, sn_mva=0.5, type="motor", k=7, rx=0.6, current_source=False)
    return net

def test_motor(motor_net):
    net = motor_net
    sc.calc_sc(net)
    assert np.isclose(net.res_bus_sc.ikss_ka.at[0], 14.724523289, rtol=1e-4)
    assert np.isclose(net.res_bus_sc.ikss_ka.at[1], 6.1263193169, rtol=1e-4)
    #TODO: ip, ith, Ib, Ik with motors

if __name__ == '__main__':
    pytest.main([__file__])


@pytest.mark.parametrize("base", [1., 25.])
def test_motor_and_grid_parallel_at_fused_bus(base):
    net = pp.create_empty_network(sn_mva=base)
    grid_bus = pp.create_bus(net, vn_kv=0.4, index=3)
    motor_bus = pp.create_bus(net, vn_kv=0.4, index=8)
    pp.create_switch(net, grid_bus, motor_bus, et="b")
    pp.create_ext_grid(net, grid_bus, s_sc_max_mva=10., rx_max=.1)
    pp.create_sgen(net, motor_bus, p_mw=.11, sn_mva=.5, type="motor", k=7, rx=.6)
    pp.create_sgen(net, motor_bus, p_mw=.1, sn_mva=5., type="motor", k=7, rx=.6,
                   in_service=False)
    sc.calc_sc(net)
    # Independent Thevenin impedances in ohms on the same 400 V bus.
    z_grid = 1.1 * .4**2 / 10. * (.1 + 1j) / np.hypot(.1, 1.)
    z_motor = .4**2 / (.5 * 7) * (.6 + 1j) / np.hypot(.6, 1.)
    expected = 1.1 * .4 / np.sqrt(3) * abs(1 / z_grid + 1 / z_motor)
    np.testing.assert_allclose(net.res_bus_sc.ikss_ka.values, [expected, expected], rtol=1e-9)


def test_transformer_terminal_currents_follow_the_winding_ratio():
    from pandapower.shortcircuit.idx_brch import ITH_T, ITH_F
    net = pp.create_empty_network(f_hz=60.)
    hv = pp.create_bus(net, 110.)
    lv = pp.create_bus(net, 20.)
    pp.create_ext_grid(net, hv, s_sc_max_mva=1000., rx_max=.1)
    pp.create_transformer_from_parameters(net, hv, lv, sn_mva=40, vn_hv_kv=100, vn_lv_kv=20,
                                          vk_percent=12, vkr_percent=.5, i0_percent=0, pfe_kw=0)
    sc.calc_sc(net, ip=True, ith=True, branch_results=True)
    winding_ratio = 100. / 20.
    lv_fault = net.res_bus_sc.ikss_ka.at[lv]
    np.testing.assert_allclose(net.res_trafo_sc.ikss_lv_ka, [lv_fault], rtol=1e-9)
    np.testing.assert_allclose(net.res_trafo_sc.ikss_hv_ka, [lv_fault / winding_ratio], rtol=1e-9)
    terminal = net._ppc["branch"][0]
    np.testing.assert_allclose(terminal[ITH_F] * winding_ratio, terminal[ITH_T], rtol=1e-9)
    kappa = net.res_bus_sc.ip_ka.at[lv] / (np.sqrt(2) * lv_fault)
    decay = np.log(kappa - 1)
    thermal = lv_fault * np.sqrt(1 + np.expm1(4 * 60 * decay) / (2 * 60 * decay))
    np.testing.assert_allclose(net.res_bus_sc.ith_ka.at[lv], thermal, rtol=1e-9)


@pytest.mark.parametrize("rx", [0., .0001, .1])
def test_thermal_current_integrates_dc_decay(rx):
    from scipy.integrate import quad
    net = pp.create_empty_network()
    bus = pp.create_bus(net, 20.)
    pp.create_ext_grid(net, bus, s_sc_max_mva=100., rx_max=rx)
    sc.calc_sc(net, ip=True, ith=True, tk_s=.25)
    ik = net.res_bus_sc.ikss_ka.at[bus]
    kappa = 1.02 + .98 * np.exp(-3 * rx)
    # Mean square of the normalized DC current over the fault duration.
    m = quad(lambda t: 2 * (kappa - 1)**(4 * net.f_hz * t), 0, .25)[0] / .25
    assert net.res_bus_sc.ith_ka.at[bus] == pytest.approx(ik * np.sqrt(1 + m), rel=1e-10)


@pytest.mark.parametrize("options,error", [
    ({"ith": True, "tk_s": 0}, ValueError),
    ({"ith": True, "tk_s": np.nan}, ValueError),
    ({"fault": "1ph", "ip": True}, NotImplementedError),
    ({"fault": "1ph", "ith": True}, NotImplementedError),
    ({"fault": "1ph", "branch_results": True}, NotImplementedError)])
def test_unsupported_fault_results_report_the_reason(motor_net, options, error):
    with pytest.raises(error):
        sc.calc_sc(motor_net, **options)


@pytest.mark.parametrize("size", [12, 512])
def test_impedance_inversion_preserves_nonuniform_shunts(size):
    from scipy.sparse import diags
    from pandapower.shortcircuit.impedance import _calc_zbus
    admittance = np.linspace(.5, 2, size) * (1 - 3j)
    case = {"internal": {"Ybus": diags(admittance, format="csc")}}
    _calc_zbus(case)
    np.testing.assert_allclose(case["internal"]["Zbus"], np.diag(1 / admittance), atol=1e-14)
