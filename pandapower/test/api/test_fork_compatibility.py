# -*- coding: utf-8 -*-
from __future__ import division

import json
import os
from io import StringIO

import numpy as np
import pytest
from six import text_type

import pandapower as pp
import pandapower.networks as nw


@pytest.mark.parametrize("factory,voltage,slack,angle", [
    (nw.simple_four_bus_system, 0.9020003723768255, 0.028255688944687, -150.8130736212867),
    (nw.case14, 1.01, 232.3932723516124, -17.188287570293603),
    (nw.case118, 0.943, 513.907462805029, 10.199830669122612),
])
def test_original_electrical_results(factory, voltage, slack, angle):
    net = factory()
    pp.runpp(net, numba=False)
    assert net.converged
    # Absolute MW residual follows the default power-flow convergence criterion.
    np.testing.assert_allclose(net.res_ext_grid.p_mw.sum(), slack, rtol=1e-10, atol=1e-8)
    np.testing.assert_allclose(net.res_bus.vm_pu.min(), voltage, rtol=0, atol=1e-9)
    pp.rundcpp(net)
    np.testing.assert_allclose(net.res_bus.va_degree.min(), angle, rtol=0, atol=1e-8)


def test_legacy_stream_and_preserved_base():
    net = pp.create_empty_network(name=u"Estació", sn_mva=25)
    net[u'label"'] = u"Tensió"
    data = json.loads(pp.to_json_string(net))
    del data["version"]
    restored = pp.from_json(StringIO(text_type(json.dumps(data))))
    assert restored.name == net.name
    assert restored[u'label"'] == u"Tensió"
    assert restored.sn_mva == 25
    assert pp.convert_format(restored).sn_mva == 25


def test_future_format_is_preserved():
    net = pp.create_empty_network(sn_mva=20)
    net.version = u"99.1"
    pp.convert_format(net)
    assert net.version == u"99.1"
    assert net.sn_mva == 20


def test_unrecognised_json_type_is_rejected():
    from pandapower.io_utils import PPJSONDecoder
    data = {"_module": "unknown_extension", "_class": "Unknown", "_object": []}
    with pytest.raises(ValueError):
        json.loads(json.dumps(data), cls=PPJSONDecoder)


@pytest.mark.parametrize("revision", [None, u"1.6.1", 1.6])
def test_gisce_legacy_units_and_signs(revision):
    path = os.path.join(pp.pp_dir, "test", "test_files", "old_versions", "example_1.6.1.json")
    with open(path) as source:
        data = json.loads(json.load(source)["_object"])
    if revision is None:
        del data["version"]
    else:
        data["version"] = revision
    grid = pp.from_json(StringIO(text_type(json.dumps(data))))
    # The archived file stores 38000 kW demand and -100000 kW at the gas turbine.
    assert grid.load.p_mw.iloc[0] == 38.
    assert grid.gen.p_mw.iloc[0] == 100.
    assert grid.sgen.q_mvar.iloc[0] == 4.
    pp.convert_format(grid)
    assert grid.gen.p_mw.iloc[0] == 100.
    pp.runpp(grid, numba=False, calculate_voltage_angles=True)
    np.testing.assert_allclose(grid.res_ext_grid.p_mw.iloc[0], 120.79201173400765,
                               rtol=1e-7, atol=1e-8)


def test_inline_generator_costs_keep_element_and_units():
    grid = pp.create_empty_network()
    bus = pp.create_bus(grid, 10)
    pp.create_ext_grid(grid, bus, index=7)
    pp.create_gen(grid, bus, p_mw=0.1, index=9)
    pp.create_sgen(grid, bus, p_mw=0.2, index=13)
    for et, active, reactive in (("ext_grid", 0.12, np.nan), ("gen", np.nan, 0.03),
                                 ("sgen", 0.2, -0.04)):
        grid[et]["cost_per_kw"] = active
        grid[et]["cost_per_kvar"] = reactive
    pp.convert_format(grid)
    pp.convert_format(grid)
    costs = grid.poly_cost.set_index("et")
    assert len(costs) == 3
    for et, element, active, reactive in (("ext_grid", 7, 120, 0), ("gen", 9, 0, 30),
                                          ("sgen", 13, 200, -40)):
        assert costs.at[et, "element"] == element
        assert costs.at[et, "cp1_eur_per_mw"] == active
        assert costs.at[et, "cq1_eur_per_mvar"] == reactive


def test_legacy_polynomial_objective_at_fixed_dispatch():
    import pandas as pd
    grid = pp.create_empty_network()
    bus = pp.create_bus(grid, 10)
    pp.create_ext_grid(grid, bus, index=4)
    pp.create_load(grid, bus, p_mw=0.04, q_mvar=0.012)
    grid.version = "1.6.1"
    # v1.6.1 evaluates -poly(P_kW) for external-grid P and +poly(Q_kvar)
    # for Q. A mixed pair must produce one row in the new cost table.
    grid.polynomial_cost = pd.DataFrame([
        ("ext_grid", 4, "p", [[-0.001, -0.05, -3.]]),
        ("ext_grid", 4, "q", [[0.007, 0.02, 4.]])],
        columns=["element_type", "element", "type", "c"])
    pp.convert_format(grid)
    assert len(grid.poly_cost) == 1
    pp.runopp(grid)
    expected = 0.001*40**2 + 0.05*40 + 3. + 0.007*12**2 + 0.02*12 + 4.
    np.testing.assert_allclose(grid.res_cost, expected, rtol=0, atol=1e-7)


@pytest.mark.parametrize("nominal_kva", [None, 25000.])
def test_versionless_shunt_only_export(nominal_kva):
    path = os.path.join(pp.pp_dir, "test", "test_files", "old_versions", "example_1.2.0.json")
    with open(path) as source:
        archived = json.load(source)
    # Some column-oriented exports omit empty tables and version metadata.
    data = {key: archived[key] for key in ("bus", "ext_grid", "shunt")}
    data["ext_grid"]["bus"]["0"] = data["shunt"]["bus"]["0"]
    if nominal_kva is not None:
        data["sn_kva"] = nominal_kva
    restored = pp.from_json(StringIO(text_type(json.dumps(data))))
    assert restored.sn_mva == (1. if nominal_kva is None else 25.)
    assert restored.shunt.at[0, "q_mvar"] == pytest.approx(-0.960)
    pp.runpp(restored, numba=False)
    # The archived capacitor consumes -960 kvar at nominal voltage.
    expected = -0.960 * 1.03**2
    assert restored.res_shunt.at[0, "q_mvar"] == pytest.approx(expected, abs=1e-10)
    assert restored.res_ext_grid.at[0, "q_mvar"] == pytest.approx(expected, abs=1e-10)


@pytest.mark.parametrize("column,exponent", [("const_z_percent", 2), ("const_i_percent", 1)])
def test_partial_zip_schema_preserves_voltage_dependence(column, exponent):
    net = pp.create_empty_network()
    bus = pp.create_bus(net, 20.)
    pp.create_ext_grid(net, bus, vm_pu=0.9)
    pp.create_load(net, bus, p_mw=2., q_mvar=0.4)
    net.load[column] = 60.
    other = "const_z_percent" if exponent == 1 else "const_i_percent"
    del net.load[other]
    pp.convert_format(net)
    assert net.load.at[0, column] == 60.
    assert net.load.at[0, other] == 0.
    pp.runpp(net, numba=False)
    scale = 0.4 + 0.6 * 0.9**exponent
    np.testing.assert_allclose(net.res_load.loc[0, ["p_mw", "q_mvar"]].values,
                               [2. * scale, 0.4 * scale], rtol=0, atol=1e-10)
