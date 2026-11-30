import numpy as np
import pytest

import pandapower as pp
from pandapower.estimation import estimate
from pandapower.estimation.estimator.wls_matrix_ops import WLSAlgebra
from pandapower.estimation.ppc_conversions import (
    _add_measurements_to_ppc, _build_measurement_vectors, _init_ppc)


def measured_feeder(base, parallel=False):
    net = pp.create_empty_network(sn_mva=base)
    source = pp.create_bus(net, 20., index=5)
    sink = pp.create_bus(net, 20., index=9)
    pp.create_ext_grid(net, source)
    # Balanced, line-to-line phasors in kV. The two conductors
    # have different series impedances. Neither has a shunt.
    voltage = np.array([20., 19.6 * np.exp(-0.02j)])
    injection = np.zeros(2, dtype=complex)
    for index, z in enumerate(([1. + 2.j, 2. + 5.j] if parallel else [1. + 2.j])):
        line = pp.create_line_from_parameters(net, source, sink, length_km=1.,
                                              r_ohm_per_km=z.real, x_ohm_per_km=z.imag,
                                              c_nf_per_km=0., max_i_ka=1., index=10 + 2 * index)
        current = (voltage[0] - voltage[1]) / (np.sqrt(3.) * z)
        power = np.sqrt(3.) * voltage * np.conj([current, -current])
        injection += power
        for side, flow in zip(("from", "to"), power):
            pp.create_measurement(net, "p", "line", flow.real, 0.001, line, side)
            pp.create_measurement(net, "q", "line", flow.imag, 0.001, line, side)
            pp.create_measurement(net, "i", "line", abs(current), 0.0001, line, side)
    for bus, v, power in zip([source, sink], voltage, injection):
        pp.create_measurement(net, "v", "bus", abs(v) / 20., 0.0001, bus)
        pp.create_measurement(net, "p", "bus", power.real, 0.001, bus)
        pp.create_measurement(net, "q", "bus", power.imag, 0.001, bus)
    return net, voltage / 20., injection


@pytest.mark.parametrize("base", [1., 25.])
def test_state_estimate_in_physical_units(base):
    net, voltage, injection = measured_feeder(base)
    measurements = net.measurement.copy()
    assert estimate(net, tolerance=1e-9, maximum_iterations=20)
    np.testing.assert_allclose(net.res_bus_est.vm_pu, abs(voltage), atol=1e-8, rtol=0)
    np.testing.assert_allclose(net.res_bus_est.va_degree, np.angle(voltage, deg=True), atol=1e-7, rtol=0)
    np.testing.assert_allclose(net.res_bus_est.p_mw, -injection.real, atol=1e-7, rtol=0)
    np.testing.assert_allclose(net.res_bus_est.q_mvar, -injection.imag, atol=1e-7, rtol=0)
    assert net.measurement.equals(measurements)


def test_parallel_branch_meter_values_and_jacobian():
    net, voltage, _ = measured_feeder(25., parallel=True)
    _, ppci = _init_ppc(net, "flat", "flat", False)
    _add_measurements_to_ppc(net, ppci, None)
    z, indices, sigma = _build_measurement_vectors(ppci)
    expected_units = {"v": 1., "p": 1. / 25., "q": 1. / 25., "i": np.sqrt(3.) * 20. / 25.}
    meters = net.measurement.loc[indices]
    scales = meters.measurement_type.map(expected_units).values
    np.testing.assert_allclose(z, meters.value.values * scales, atol=1e-13, rtol=0)
    np.testing.assert_allclose(sigma, meters.std_dev.values * scales, atol=1e-13, rtol=0)
    algebra = WLSAlgebra(ppci, np.array([0]), np.array([1]))
    state = np.r_[np.angle(voltage[1]), abs(voltage)]
    def observation(x):
        return algebra.create_hx(x[1:], np.r_[0., x[0]])
    np.testing.assert_allclose(observation(state), z, atol=1e-12, rtol=0)
    jacobian = algebra.create_jacobian(abs(voltage), np.angle(voltage))
    # Central differences in radians and pu. The step balances O(h**2)
    # truncation and floating-point cancellation in branch currents.
    step = 1e-6
    differences = [(observation(state + dx) - observation(state - dx)) / (2 * step)
                   for dx in step * np.eye(len(state))]
    np.testing.assert_allclose(jacobian, np.array(differences).T, atol=1e-8, rtol=1e-7)


def test_winding_current_uses_its_terminal_voltage_and_active_branch_row():
    from pandapower.estimation.idx_brch import IM_FROM, IM_FROM_IDX, IM_TO, IM_TO_IDX
    from pandapower.pypower.idx_brch import F_BUS, T_BUS, branch_cols

    net = pp.create_empty_network(sn_mva=50.)
    hv, mv, lv = [pp.create_bus(net, kv, index=i) for i, kv in [(12, 110.), (30, 20.), (8, 10.)]]
    pp.create_ext_grid(net, hv)
    # Place disabled branches before active ones to change every internal row offset.
    for active in [False, True]:
        line = pp.create_line_from_parameters(net, mv, lv, 1., 0.2, 0.3, 0., 1., in_service=active)
        trafo = pp.create_transformer(net, hv, mv, "25 MVA 110/20 kV", in_service=active)
        trafo3w = pp.create_transformer3w(net, hv, mv, lv, "63/25/38 MVA 110/20/10 kV", in_service=active)
        if not active:
            pp.create_measurement(net, "i", "trafo3w", 9., 0.1, trafo3w, "hv")
    expected = {}
    for et, element, ends in [("line", line, (("from", mv), ("to", lv))),
                              ("trafo", trafo, (("hv", hv), ("lv", mv))),
                              ("trafo3w", trafo3w, (("hv", hv), ("mv", mv), ("lv", lv)))]:
        for side, bus in ends:
            value = 0.02 * (len(expected) + 1)
            index = pp.create_measurement(net, "i", et, value, 0.0005, element, side)
            expected[index] = (bus, value)
    _, ppci = _init_ppc(net, "flat", "flat", False)
    _add_measurements_to_ppc(net, ppci, None)
    seen = set()
    for row in ppci["branch"]:
        for terminal, column, idx in [(F_BUS, IM_FROM, IM_FROM_IDX), (T_BUS, IM_TO, IM_TO_IDX)]:
            if np.isnan(row[branch_cols + idx]):
                continue
            index = int(row[branch_cols + idx].real)
            bus, value = expected[index]
            seen.add(index)
            assert int(row[terminal].real) == net._pd2ppc_lookups["bus"][bus]
            assert row[branch_cols + column].real == pytest.approx(value * np.sqrt(3.) * net.bus.vn_kv.at[bus] / 50.)
    assert seen == set(expected)


def test_legacy_current_meter_converts_amperes_once():
    net = pp.create_empty_network()
    a, b = pp.create_bus(net, 20.), pp.create_bus(net, 20.)
    line = pp.create_line_from_parameters(net, a, b, 1., 0.2, 0.3, 0., 1.)
    i = pp.create_measurement(net, "i", "line", 240., 4., line, side="to")
    net.version = "1.6.1"
    pp.convert_format(net)
    pp.convert_format(net)
    assert net.measurement.at[i, "value"] == pytest.approx(0.240)
    assert net.measurement.at[i, "std_dev"] == pytest.approx(0.004)


@pytest.mark.parametrize("deviation", [0., -0.01, np.inf])
def test_invalid_measurement_uncertainty(deviation):
    net, _, _ = measured_feeder(1.)
    pp.runpp(net, numba=False)
    results = net.res_bus.copy()
    net.measurement.at[0, "std_dev"] = deviation
    with pytest.raises(ValueError, match="finite and positive"):
        estimate(net)
    assert net.res_bus.equals(results)
    assert "res_bus_power_flow" not in net


def test_observability_count_uses_each_islands_angle_reference():
    net = pp.create_empty_network()
    for i, magnitude in [(1, 1.01), (6, 0.98)]:
        pp.create_bus(net, 20., index=i)
        pp.create_ext_grid(net, i)
        pp.create_measurement(net, "v", "bus", magnitude, 0.001, i)
    assert estimate(net, tolerance=1e-10)
    np.testing.assert_allclose(net.res_bus_est.vm_pu.values, [1.01, 0.98], rtol=0, atol=1e-10)


def test_multiple_zero_injection_buses_on_nonunit_base():
    net = pp.create_empty_network(sn_mva=25.)
    buses = [pp.create_bus(net, 20.) for _ in range(4)]
    pp.create_ext_grid(net, buses[0])
    for a, b in zip(buses, buses[1:]):
        pp.create_line_from_parameters(net, a, b, 1., 0.1, 0.3, 0., 1.)
    pp.create_load(net, buses[-1], p_mw=1., q_mvar=0.4)
    pp.runpp(net, numba=False)
    for bus in buses:
        pp.create_measurement(net, "v", "bus", net.res_bus.at[bus, "vm_pu"], 0.0001, bus)
    for bus in (buses[0], buses[-1]):
        for kind, field in [("p", "p_mw"), ("q", "q_mvar")]:
            pp.create_measurement(net, kind, "bus", -net.res_bus.at[bus, field], 0.001, bus)
    assert estimate(net, algorithm="wls_with_zero_constraint", zero_injection=buses[1:3],
                    maximum_iterations=20, tolerance=1e-10)
    np.testing.assert_allclose(net.res_bus_est.vm_pu, net.res_bus.vm_pu, atol=1e-8, rtol=0)
    np.testing.assert_allclose(net.res_bus_est.p_mw, net.res_bus.p_mw, atol=1e-7, rtol=0)
    np.testing.assert_allclose(net.res_bus_est.q_mvar, net.res_bus.q_mvar, atol=1e-7, rtol=0)


@pytest.mark.parametrize("metered", [1, 2, 3])
def test_fused_bus_injection_balance(metered):
    net = pp.create_empty_network(sn_mva=10.)
    source, a, b, c = [pp.create_bus(net, 20.) for _ in range(4)]
    pp.create_ext_grid(net, source)
    line = pp.create_line_from_parameters(net, source, a, 1., 0.2, 0.3, 0., 1.)
    for bus, demand in [(a, 0.2), (b, 0.3), (c, 0.5)]:
        pp.create_load(net, bus, demand, demand / 2.)
    pp.create_switch(net, a, b, "b")
    pp.create_switch(net, b, c, "b")
    pp.runpp(net, numba=False)
    pp.create_measurement(net, "v", "bus", 1., 0.0001, source)
    for kind, field in [("p", "p_to_mw"), ("q", "q_to_mvar")]:
        pp.create_measurement(net, kind, "line", net.res_line.at[line, field], 0.0001, line, "to")
    # Independent meters on a measure the same injection. Their inverse-variance
    # mean is -0.2 MW. Summing those two readings would double-count the demand.
    pp.create_measurement(net, "p", "bus", -0.196, 0.001, a)
    pp.create_measurement(net, "p", "bus", -0.216, 0.002, a, check_existing=False)
    if metered >= 2:
        pp.create_measurement(net, "p", "bus", -0.3, 0.003, b)
    if metered == 3:
        pp.create_measurement(net, "p", "bus", -0.49, 0.004, c)
    assert estimate(net, tolerance=1e-9, maximum_iterations=20)
    results = net.res_bus_est.p_mw.loc[[a, b, c]].values
    total = -net.res_line_est.p_to_mw.at[line]
    assert abs(total - 1.) < 1e-4
    if metered == 1:
        np.testing.assert_allclose(results[:1], [0.2], atol=1e-8, rtol=0)
        assert np.isnan(results[1:]).all()
    elif metered == 2:
        np.testing.assert_allclose(results, [0.2, 0.3, total - 0.5], atol=1e-8, rtol=0)
    else:
        variances = np.array([1. / (1. / 0.001**2 + 1. / 0.002**2), 0.003**2, 0.004**2])
        expected = np.array([0.2, 0.3, 0.49]) + (total - 0.99) * variances / variances.sum()
        np.testing.assert_allclose(results, expected, atol=1e-8, rtol=0)
        assert abs(results.sum() - total) < 1e-8
    assert np.isnan(net.res_bus_est.q_mvar.loc[[a, b, c]]).all()


def test_bad_aggregate_residual_does_not_remove_an_arbitrary_device():
    from pandapower.estimation import remove_bad_data
    net, _, injection = measured_feeder(25.)
    # Two biased independent readings of the same injection conflict with all
    # the terminal meters. Their combined residual cannot identify a single device.
    source = 5
    value = injection[0].real + 0.4
    pp.create_measurement(net, "p", "bus", value, 0.02, source)
    pp.create_measurement(net, "p", "bus", value, 0.02, source, check_existing=False)
    original = net.measurement.copy()
    assert not remove_bad_data(net, tolerance=1e-8)
    assert net.measurement.equals(original)


def test_chi_squared_requires_redundant_observations():
    from pandapower.estimation import chi2_analysis
    net = pp.create_empty_network()
    bus = pp.create_bus(net, 20.)
    pp.create_ext_grid(net, bus)
    pp.create_measurement(net, "v", "bus", 1.01, 0.001, bus)
    with pytest.raises(ValueError, match="redundant measurements"):
        chi2_analysis(net)
