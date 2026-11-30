"""Numerical checks for the derivatives used by branch limits in AC OPF."""
import numpy as np
import pytest
from scipy.sparse import csr_matrix

from pandapower.pypower.dIbr_dV import dIbr_dV
from pandapower.pypower.dSbr_dV import dSbr_dV
from pandapower.pypower.d2ASbr_dV2 import d2ASbr_dV2
from pandapower.pypower.d2Sbr_dV2 import d2Sbr_dV2


# Two branches with different impedances, including a complex tap on branch 0.
buses = np.array([[0, 1], [1, 2]])
tap = 1.04 * np.exp(0.13j)
y0, y1 = 1 / (.03 + .12j), 1 / (.06 + .15j)
yf = np.array([[y0 / abs(tap)**2, -y0 / tap.conjugate(), 0], [0, y1, -y1]])
yt = np.array([[-y0 / tap, y0, 0], [0, -y1, y1]])
state = np.array([.01, -.035, -.065, 1.03, .98, .95])


def phasors(x):
    return x[3:] * np.exp(1j * x[:3])


def terminal_values(x, current):
    voltage = phasors(x)
    currents = np.array([yf.dot(voltage), yt.dot(voltage)])
    return currents if current else voltage[buses.T] * currents.conj()


@pytest.mark.parametrize("sparse", [False, True])
@pytest.mark.parametrize("current", [False, True])
def test_terminal_jacobian(sparse, current):
    matrix = csr_matrix if sparse else np.asmatrix
    function = dIbr_dV if current else dSbr_dV
    result = function(buses, matrix(yf), matrix(yt), phasors(state))
    np.testing.assert_allclose(result[4:], terminal_values(state, current), atol=1e-12)
    # A centred difference balances O(h^2) truncation and O(eps/h) roundoff.
    h = 1e-5
    for column, delta in enumerate(h * np.eye(len(state))):
        derivative = (terminal_values(state + delta, current) -
                      terminal_values(state - delta, current)) / (2 * h)
        for end in range(2):
            block = result[2 * end + column // 3]
            dense = block.toarray() if sparse else np.asarray(block)
            np.testing.assert_allclose(dense[:, column % 3], derivative[end],
                                       rtol=1e-8, atol=1e-9)


@pytest.mark.parametrize("end", [0, 1])
@pytest.mark.parametrize("squared", [False, True])
def test_terminal_hessian(end, squared):
    voltage = phasors(state)
    weights = np.array([.8, 1.4])
    terminal = csr_matrix((np.ones(2), (np.arange(2), buses[:, end])), shape=(2, 3))
    admittance = csr_matrix((yf, yt)[end])
    if squared:
        jacobian = dSbr_dV(buses, csr_matrix(yf), csr_matrix(yt), voltage)
        blocks = d2ASbr_dV2(jacobian[end * 2], jacobian[end * 2 + 1],
                            jacobian[4 + end], terminal, admittance, voltage, weights)
    else:
        blocks = d2Sbr_dV2(terminal, admittance, voltage, weights)
    hessian = np.vstack([np.hstack([v.toarray() for v in blocks[i:i + 2]]) for i in (0, 2)])

    def weighted_flow(x):
        flow = terminal_values(x, False)[end]
        return weights.dot(abs(flow)**2 if squared else flow)

    # Second differences amplify floating point error by 1/h^2. Check every
    # mixed partial against terminal currents evaluated directly from Ohm's law.
    h = 1e-4
    directions = np.eye(len(state)) * h
    for row, dx in enumerate(directions):
        for col, dy in enumerate(directions):
            expected = (weighted_flow(state + dx + dy) - weighted_flow(state + dx - dy)
                        - weighted_flow(state - dx + dy) + weighted_flow(state - dx - dy)) / (4 * h**2)
            np.testing.assert_allclose(hessian[row, col], expected, rtol=1e-6, atol=2e-6)
