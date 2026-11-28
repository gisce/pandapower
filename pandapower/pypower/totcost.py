# Copyright (c) 1996-2015 PSERC. All rights reserved.
# Use of this source code is governed by a BSD-style
# license that can be found in the LICENSE file.

"""Computes total cost for generators at given output level.
"""

from numpy import asarray, diff, searchsorted, zeros
from numpy import flatnonzero as find

from pandapower.pypower.polycost import polycost
from pandapower.pypower.idx_cost import PW_LINEAR, POLYNOMIAL, COST, NCOST, MODEL


def totcost(gencost, Pg):
    """Computes total cost for generators at given output level.

    Computes total cost for generators given a matrix in gencost format and
    a column vector or matrix of generation levels. The return value has the
    same dimensions as PG. Each row of C{gencost} is used to evaluate the
    cost at the points specified in the corresponding row of C{Pg}.

    @author: Ray Zimmerman (PSERC Cornell)
    @author: Carlos E. Murillo-Sanchez (PSERC Cornell & Universidad
    Autonoma de Manizales)
    """
    Pg = asarray(Pg)
    if Pg.ndim not in (1, 2) or Pg.shape[0] != len(gencost):
        raise ValueError("Expected one row of generation levels per cost curve")
    totalcost = zeros(Pg.shape)
    ipol = find(gencost[:, MODEL] == POLYNOMIAL)
    if len(ipol):
        if Pg.ndim == 1:
            totalcost[ipol] = polycost(gencost[ipol], Pg[ipol])
        else:
            for col in range(Pg.shape[1]):
                totalcost[ipol, col] = polycost(gencost[ipol], Pg[ipol, col])

    for i in find(gencost[:, MODEL] == PW_LINEAR):
        n = int(gencost[i, NCOST])
        if n < 2 or n != gencost[i, NCOST] or COST + 2*n > gencost.shape[1]:
            raise ValueError("A piecewise linear cost needs at least two complete points")
        power = gencost[i, COST:COST + 2*n:2]
        cost = gencost[i, COST + 1:COST + 2*n:2]
        widths = diff(power)
        if (widths <= 0).any():
            raise ValueError("Cost breakpoints must have strictly increasing power levels")
        # The first and last segments also define extrapolation outside the breakpoints.
        segment = searchsorted(power[1:-1], Pg[i], side="right")
        totalcost[i] = cost[segment] + (Pg[i] - power[segment]) * (diff(cost) / widths)[segment]
    return totalcost
