# -*- coding: utf-8 -*-

# Copyright (c) 2016-2019 by University of Kassel and Fraunhofer Institute for Energy Economics
# and Energy System Technology (IEE), Kassel. All rights reserved.


import os
import pickle

import pytest

import pandapower as pp
import pandapower.networks as pn
from pandapower.converter import from_ppc, validate_from_ppc, to_ppc

try:
    import pypower.case24_ieee_rts as c24
    pypower_installed = True
except ImportError:
    pypower_installed = False

try:
    import pplog as logging
except:
    import logging

logger = logging.getLogger(__name__)
max_diff_values1 = {"bus_vm_pu": 1e-6, "bus_va_degree": 1e-5, "branch_p_mw": 1e-3,
                    "branch_q_mvar": 1e-3, "gen_p_mw": 1e-3, "gen_q_mvar": 1e-3}


def get_testgrids(name, filename):
    """
    This function return the ppc (or pp net) which is saved in ppc_testgrids.p to validate the
    from_ppc function via validate_from_ppc.
    """
    folder = os.path.join(pp.pp_dir, 'test', 'converter')
    ppcs = pickle.load(open(os.path.join(folder, filename), "rb"))
    return ppcs[name]


def test_from_ppc():
    ppc = get_testgrids('case2_2', 'ppc_testgrids.p')
    net_by_ppc = from_ppc(ppc)
    net_by_code = pp.from_json(os.path.join(pp.pp_dir, 'test', 'converter', 'case2_2_by_code.json'))
    pp.set_user_pf_options(net_by_code)  # for assertion of nets_equal
    pp.runpp(net_by_ppc, trafo_model="pi")
    pp.runpp(net_by_code, trafo_model="pi")

    assert type(net_by_ppc) == type(net_by_code)
    assert net_by_ppc.converged
    assert len(net_by_ppc.bus) == len(net_by_code.bus)
    assert len(net_by_ppc.trafo) == len(net_by_code.trafo)
    assert len(net_by_ppc.ext_grid) == len(net_by_code.ext_grid)
    assert pp.nets_equal(net_by_ppc, net_by_code, check_only_results=True, tol=1.e-9)


def test_validate_from_ppc():
    ppc = get_testgrids('case2_2', 'ppc_testgrids.p')
    net = pp.from_json(os.path.join(pp.pp_dir, 'test', 'converter', 'case2_2_by_code.json'))
    assert validate_from_ppc(ppc, net, max_diff_values=max_diff_values1)


def test_ppc_testgrids():
    # check ppc_testgrids
    name = ['case2_1', 'case2_2', 'case2_3', 'case2_4', 'case3_1', 'case3_2', 'case6', 'case14',
            'case57']
    for i in name:
        ppc = get_testgrids(i, 'ppc_testgrids.p')
        net = from_ppc(ppc, f_hz=60)
        assert validate_from_ppc(ppc, net, max_diff_values=max_diff_values1)
        logger.debug('%s has been checked successfully.' % i)

@pytest.mark.slow
def test_pypower_cases():
    # check pypower cases
    name = ['case4gs', 'case6ww', 'case24_ieee_rts', 'case30', 'case39',
            'case118', 'case300']
    for i in name:
        ppc = get_testgrids(i, 'pypower_cases.p')
        net = from_ppc(ppc, f_hz=60)
        assert validate_from_ppc(ppc, net, max_diff_values=max_diff_values1)
        logger.debug('%s has been checked successfully.' % i)
    # --- Because there is a pypower power flow failure in generator results in case9 (which is not
    # in matpower) another max_diff_values must be used to receive an successful validation
    max_diff_values2 = {"vm_pu": 1e-6, "va_degree": 1e-5, "p_branch_mw": 1e-3,
                        "q_branch_mvar": 1e-3, "p_gen_mw": 1e3, "q_gen_mvar": 1e3}
    ppc = get_testgrids('case9', 'pypower_cases.p')
    net = from_ppc(ppc, f_hz=60)
    assert validate_from_ppc(ppc, net, max_diff_values=max_diff_values2)
    logger.debug('case9 has been checked successfully.')


def test_case9_conversion():
    net = pn.case9()
    # set max_loading_percent to enable line limit conversion
    net.line["max_loading_percent"] = 100
    ppc = to_ppc(net, mode="opf")
    # correction because voltage limits are set to 1.0 at slack buses
    ppc["bus"][0, 12] = 0.9
    ppc["bus"][0, 11] = 1.1

    net2 = from_ppc(ppc, f_hz=net.f_hz)
    # again add max_loading_percent to enable valid comparison
    net2.line["max_loading_percent"] = 100

    # compare loadflow results
    pp.runpp(net)
    pp.runpp(net2)
    assert pp.nets_equal(net, net2, check_only_results=True, tol=1e-10)

    # compare optimal powerflow results
    pp.runopp(net)
    pp.runopp(net2)
    assert pp.nets_equal(net, net2, check_only_results=True, tol=1e-10)

@pytest.mark.skipif(pypower_installed==False, reason="needs pypower installation")
def test_case24():
    net = from_ppc(c24.case24_ieee_rts())
    pp.runopp(net)
    assert net.OPF_converged

if __name__ == '__main__':
    pytest.main([__file__, "-xs"])


@pytest.mark.parametrize("field", ["p_branch_mw", "branch_p_mw"])
def test_validation_detects_changed_flow_at_receiving_end(field):
    case = get_testgrids("case2_2", "ppc_testgrids.p")
    grid = from_ppc(case)
    pp.runpp(grid, calculate_voltage_angles=True, trafo_model="pi")
    limits = {field: 1e-3}
    assert validate_from_ppc(case, grid, run=False, max_diff_values=limits)
    case["branch"][0, 15] += 0.01
    assert not validate_from_ppc(case, grid, run=False, max_diff_values=limits)
    assert limits == {field: 1e-3}


def test_empty_or_unknown_tolerances_cannot_validate_a_network():
    from pandapower.converter.pypower.from_ppc import _validate_diff_res
    for limits in ({}, {"typo": 1e-4}, {"vm_pu": -1}):
        with pytest.raises(ValueError):
            _validate_diff_res({}, limits)


def test_single_generator_costs_preserve_active_and_reactive_objective():
    import numpy as np
    case = get_testgrids("case2_2", "ppc_testgrids.p")
    case["gen"] = case["gen"][0].copy()
    # The stored load flow requires 102.66 MW and 58.65 Mvar from the slack.
    # Give the generator enough capacity to make this an OPF-feasible input.
    case["gen"][[3, 8]] = [100., 150.]
    case["gencost"] = np.array([[2, 0, 0, 1, 7, 0, 0], [2, 0, 0, 3, 0.02, 3, 5]])
    grid = from_ppc(case)
    assert case["gen"].ndim == 1
    assert len(grid.poly_cost) == 1
    pp.runopp(grid, calculate_voltage_angles=True)
    q = grid.res_ext_grid.q_mvar.iloc[0]
    assert grid.res_cost == pytest.approx(7 + 0.02*q*q + 3*q + 5, abs=1e-6, rel=0)
    case["gencost"] = case["gencost"][0]
    assert from_ppc(case).poly_cost.cp0_eur.tolist() == [7]
    assert case["gencost"].ndim == 1


def test_reversed_phase_shifter_and_disconnected_parallel_transformer():
    import numpy as np
    case = get_testgrids("case2_2", "ppc_testgrids.p")
    branch = case["branch"][0]
    branch[[0, 1]] = branch[[1, 0]]
    branch[8:10] = [0.95, 11]
    # Independent PYPOWER runpf, case2_2 with a tap at the LV sending end.
    case["bus"][1, 7:9] = [0.9237945542818459, 23.699675302549387]
    branch[13:17] = [-100., -50., 102.6640367566996, 58.64608344690072]
    case["gen"][0, 1:3] = branch[15:17]
    case["branch"] = np.vstack([branch, branch])
    case["branch"][1, 10] = 0
    case["branch"][1, 13:17] = 0
    grid = from_ppc(case)
    assert grid.trafo.in_service.tolist() == [True, False]
    assert validate_from_ppc(case, grid, run=[False, True])
    assert grid.res_trafo.p_lv_mw.iloc[0] == pytest.approx(-100., abs=1e-6)
    assert grid.res_trafo.p_lv_mw.iloc[1] == 0


@pytest.mark.parametrize("algorithm", ["fdxb", "fdbx", "gs"])
def test_iterative_ac_methods_recover_reference_after_iteration_limit(algorithm):
    case = get_testgrids("case6ww", "pypower_cases.p")
    grid = from_ppc(case, f_hz=60)
    options = dict(algorithm=algorithm, calculate_voltage_angles=True, trafo_model="pi",
                   tolerance_mva=1e-10, numba=False)
    with pytest.raises(pp.LoadflowNotConverged):
        pp.runpp(grid, init="flat", max_iteration=1, **options)
    assert not grid.converged
    pp.runpp(grid, init="flat", max_iteration=400, **options)
    assert validate_from_ppc(case, grid, run=False)
    assert grid._ppc["iterations"] > 1
    pp.runpp(grid, init="results", max_iteration=1, **options)
    assert grid._ppc["iterations"] == 0
    assert validate_from_ppc(case, grid, run=False)
