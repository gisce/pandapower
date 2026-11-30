# -*- coding: utf-8 -*-

# Copyright (c) 2016-2019 by University of Kassel and Fraunhofer Institute for Energy Economics
# and Energy System Technology (IEE), Kassel. All rights reserved.


import pytest

import pandapower as pp
import pandapower.networks as pn

@pytest.mark.slow
def test_dickert_lv_networks():
    net_data = [('short', 'cable', 'single', 'good', 1),
                ('short', 'cable', 'single', 'average', 1),
                ('short', 'cable', 'single', 'bad', 2),
                ('short', 'cable', 'multiple', 'good', 2*3),
                ('short', 'cable', 'multiple', 'average', 2*6),
                ('short', 'cable', 'multiple', 'bad', 2*10),
                ('middle', 'cable', 'multiple', 'good', 3*15),
                ('middle', 'cable', 'multiple', 'average', 3*20),
                ('middle', 'cable', 'multiple', 'bad', 3*25),
                ('middle', 'C&OHL', 'multiple', 'good', 3*10),
                ('middle', 'C&OHL', 'multiple', 'average', 3*13),
                ('middle', 'C&OHL', 'multiple', 'bad', 3*16),
                ('long', 'cable', 'multiple', 'good', 3*30),
                ('long', 'cable', 'multiple', 'average', 3*40),
                ('long', 'cable', 'multiple', 'bad', 3*50),
                ('long', 'C&OHL', 'multiple', 'good', 3*20),
                ('long', 'C&OHL', 'multiple', 'average', 3*30),
                ('long', 'C&OHL', 'multiple', 'bad', 3*40)]
    for i in net_data:
        net = pn.create_dickert_lv_network(i[0], i[1], i[2], i[3])
        assert net.bus.shape[0] == i[4] + 2
        pp.runpp(net)
        assert net.converged


if __name__ == '__main__':
    pytest.main(['-x', "test_dickert_lv_networks.py"])


def test_dickert_coincident_demand_and_branch_positions():
    import numpy as np

    net = pn.create_dickert_lv_network("middle", "C&OHL", "multiple", "average")
    # Three feeders with 13 residential connections each. The aggregated
    # apparent demand per feeder is 13*10 kVA times the coincidence factor.
    total_mva = 3 * 13 * .010 * (.1 + .9 / np.sqrt(13))
    np.testing.assert_allclose(net.load.p_mw.sum(), .95 * total_mva, atol=1e-13, rtol=0)
    np.testing.assert_allclose(net.load.q_mvar.sum(), np.sqrt(1 - .95**2) * total_mva,
                               atol=1e-13, rtol=0)
    for label, taps in (("Feeder B1", [(4, 9)]), ("Feeder B2", [(5, 8), (2, 9)])):
        buses = list(net.bus.index[net.bus.zone == label])
        branches = net.line[net.line.from_bus.isin(buses) & net.line.to_bus.isin(buses)]
        lateral = [(buses.index(a), buses.index(b)) for a, b in
                   zip(branches.from_bus, branches.to_bus) if buses.index(b) != buses.index(a) + 1]
        assert sorted(lateral) == sorted(taps)
    pp.runpp(net, numba=False)
    assert net.res_bus.vm_pu.min() == pytest.approx(.960017576096459, abs=1e-9, rel=0)
