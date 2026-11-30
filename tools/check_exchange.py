import os
import sys
import numpy as np
import pandapower as pp
import pandapower.networks as nw

mode, folder = sys.argv[1:]
for ext in ("json", "p"):
    path = os.path.join(folder, "grid." + ext)
    if mode == "write":
        grid = nw.simple_four_bus_system()
        grid.line_geodata.at[0, "coords"] = [(1., 2.), [3., 4.]]
        grid.name = u"Estaci\u00f3"
        pp.runpp(grid, numba=False)
        (pp.to_json if ext == "json" else pp.to_pickle)(grid, path)
    else:
        grid = (pp.from_json if ext == "json" else pp.from_pickle)(path)
        assert grid.line_geodata.at[0, "coords"] == [(1., 2.), [3., 4.]]
        assert grid.name == u"Estaci\u00f3"
        pp.runpp(grid, numba=False)
        np.testing.assert_allclose(grid.res_bus.vm_pu.min(), .9020003723768255, atol=1e-9, rtol=0)
