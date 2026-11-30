import numpy as np
import pandas as pd
import pytest

import pandapower as pp


def test_restore_default_base_and_missing_generator_table():
    grid = pp.create_empty_network()
    bus = pp.create_bus(grid, 10., index=6)
    pp.create_ext_grid(grid, bus, vm_pu=0.97)
    pp.create_load(grid, bus, p_mw=3., q_mvar=0.5)
    del grid["sn_mva"]
    del grid["sgen"]
    pp.convert_format(grid)
    assert grid.sn_mva == 1.
    assert grid.sgen.empty
    pp.runpp(grid, numba=False)
    assert grid.res_bus.at[6, "vm_pu"] == pytest.approx(0.97)
    np.testing.assert_allclose(grid.res_ext_grid.loc[0, ["p_mw", "q_mvar"]].values,
                               [3., 0.5], rtol=0, atol=1e-10)


@pytest.mark.parametrize("kind,coefficients", [("voltage", [1.]), ("p", [1., 2., 3., 4.])])
def test_invalid_legacy_polynomial_does_not_partially_convert(kind, coefficients):
    grid = pp.create_empty_network()
    grid.version = "1.6.1"
    grid.sn_kva = 25000.
    del grid["sn_mva"]
    grid.polynomial_cost = pd.DataFrame([("ext_grid", 7, kind, coefficients)],
                                        columns=["element_type", "element", "type", "c"])
    with pytest.raises(ValueError, match="Unsupported legacy polynomial cost for ext_grid 7"):
        pp.convert_format(grid)
    assert grid.sn_kva == 25000. and "sn_mva" not in grid
    assert grid.version == "1.6.1" and grid.poly_cost.empty
    assert grid.polynomial_cost.at[0, "c"] == coefficients


def test_legacy_piecewise_points_survive_failed_conversion():
    grid = pp.create_empty_network()
    grid.version = "1.6.1"
    # Old exports stored absolute costs at each point, including the offset.
    dispatch, costs = [[-100., 0., 100.]], [[3., 5., 9.]]
    grid.piecewise_linear_cost = pd.DataFrame([("gen", 4, "p", dispatch, costs)],
                                              columns=["element_type", "element", "type", "p", "f"])
    with pytest.raises(NotImplementedError, match="piecewise-linear costs"):
        pp.convert_format(grid)
    assert grid.version == "1.6.1" and grid.pwl_cost.empty
    assert grid.piecewise_linear_cost.at[0, "p"] == dispatch
    assert grid.piecewise_linear_cost.at[0, "f"] == costs
