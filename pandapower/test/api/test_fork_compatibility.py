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
