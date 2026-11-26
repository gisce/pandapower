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
