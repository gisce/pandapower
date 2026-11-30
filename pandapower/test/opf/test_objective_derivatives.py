import numpy as np
import pytest

from pandapower.pypower.opf_model import opf_model
from pandapower.pypower.opf_costfcn import opf_costfcn


@pytest.mark.parametrize("reactive", [False, True])
def test_single_generator_polynomial(reactive):
    costs = [[2, 0, 0, 3, 2, 3, 4]]
    if reactive:
        costs.append([2, 0, 0, 3, 5, -2, 1])
    model = opf_model(dict(baseMVA=10., gen=np.zeros((1, 21)), gencost=np.array(costs)))
    model.add_vars("Pg", 1)
    model.add_vars("Qg", 1)
    model.build_cost_params()
    # 2 MW and 3 MVAr. Derivatives are with respect to per-unit injections.
    cost, gradient, hessian = opf_costfcn(np.array([0.2, 0.3]), model, return_hessian=True)
    assert cost == (58. if reactive else 18.)
    np.testing.assert_allclose(gradient, [110., 280. if reactive else 0.])
    np.testing.assert_allclose(hessian.toarray(), np.diag([400., 1000. if reactive else 0.]))


@pytest.mark.parametrize("side", ["upper", "lower", "both"])
def test_generator_capability_bounds_and_shadow_prices(side):
    from pandapower.pypower.idx_gen import (
        PC1, PC2, PMAX, QMIN, QMAX, QC1MIN, QC1MAX, QC2MIN, QC2MAX,
        MU_PMIN, MU_PMAX, MU_QMIN, MU_QMAX)
    from pandapower.pypower.makeApq import makeApq
    from pandapower.pypower.update_mupq import update_mupq

    gen = np.zeros((2, 25))
    gen[1, [PC1, PC2, PMAX, QMIN, QMAX]] = [0, 80, 80, -60, 60]
    gen[1, [QC1MIN, QC1MAX]] = [-60, 60]
    upper, lower = side != "lower", side != "upper"
    gen[1, [QC2MIN, QC2MAX]] = [0 if lower else -60, 0 if upper else 60]
    ah, bh, al, bl, data = makeApq(100., gen)
    # At 40 MW the sloped upper and lower limits are respectively +30 and -30 Mvar.
    for matrix, bound, q in ((ah, bh, 30.), (al, bl, -30.)):
        if len(bound):
            operating_point = np.array([0., 0.4, 0., q / 100.])
            np.testing.assert_allclose(matrix.dot(operating_point), bound, atol=1e-14)
            operating_point[3] *= 1.1
            assert matrix.dot(operating_point)[0] > bound[0]

    # Outward unit normals are (0.6, +/-0.8). PYPOWER passes lower minus upper multipliers.
    update_mupq(100., gen, -100.*np.ones(len(bh)), -50.*np.ones(len(bl)), data)
    np.testing.assert_allclose(gen[:, MU_PMAX] - gen[:, MU_PMIN], [0, 0.6*upper + 0.3*lower])
    np.testing.assert_allclose(gen[:, MU_QMAX] - gen[:, MU_QMIN], [0, 0.8*upper - 0.4*lower])


def test_total_cost_for_dispatch_scenarios_and_extrapolation():
    from pandapower.pypower.totcost import totcost

    costs = np.array([[1, 0, 0, 3, -2, 1, 0, 5, 4, 17],
                      [2, 0, 0, 3, 2, -1, 3, 0, 0, 0]], dtype=float)
    dispatch = np.array([[-3, -2, -1, 0, 2, 5], [2, 1, 0, -1, -2, -3]])
    expected = np.array([[-1, 1, 3, 5, 11, 20], [9, 4, 3, 6, 13, 24]])
    np.testing.assert_allclose(totcost(costs, dispatch), expected)
    np.testing.assert_allclose(totcost(costs, dispatch[:, 0]), expected[:, 0])
    costs[0, 6] = costs[0, 4]
    with pytest.raises(ValueError):
        totcost(costs, dispatch)


@pytest.mark.parametrize("maximum,dispatch,price,scarcity", [
    (8., [6., 3.], 7., 0.), (4., [4., 5.], 11., 6.)])
def test_quadratic_dispatch_prices_and_capacity_limit(maximum, dispatch, price, scarcity):
    from scipy.sparse import csr_matrix
    from pandapower.pypower.qps_pips import qps_pips

    # Minimize .5*P1^2 + P2^2 + P1 + P2 with total generation of 9 MW.
    H = csr_matrix(np.diag([1., 2.]))
    c = np.ones(2)
    A = csr_matrix([[1., 1.]])
    load = np.array([9.])
    x, cost, success, output, dual = qps_pips(
        H, c, A, load, load, xmin=np.zeros(2), xmax=np.array([maximum, 10.]),
        x0=np.array([3., 6.]), opt={"comptol": 1e-10})
    assert success
    assert output["iterations"] > 0
    np.testing.assert_allclose(x, dispatch, atol=1e-7, rtol=0)
    assert cost == pytest.approx(.5*dispatch[0]**2 + dispatch[1]**2 + 9., abs=1e-7)
    np.testing.assert_allclose(dual["mu_l"] - dual["mu_u"], [price], atol=1e-6, rtol=0)
    np.testing.assert_allclose(dual["upper"], [scarcity, 0.], atol=1e-6, rtol=0)
