"""Exercise public imports, packaged network data and a real solver outside the checkout."""
import os
import sys

import numpy as np
import pandapower as pp
import pandapower.networks as nw

if not os.path.realpath(pp.__file__).startswith(os.path.realpath(sys.prefix) + os.sep):
    raise AssertionError("The import did not come from the installation environment")
net = nw.case14()
pp.runpp(net, numba=False)
assert net.converged
np.testing.assert_allclose(net.res_ext_grid.p_mw.sum(), 232.3932723516124,
                           rtol=1e-10, atol=1e-8)
