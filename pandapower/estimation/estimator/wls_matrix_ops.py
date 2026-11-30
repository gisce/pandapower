# -*- coding: utf-8 -*-
# Copyright (c) 2016-2019 by University of Kassel and Fraunhofer Institute for Energy Economics
# and Energy System Technology (IEE), Kassel. All rights reserved.

import numpy as np
from scipy.sparse import csr_matrix, diags, eye, hstack, vstack

from pandapower.estimation.idx_bus import P, Q, VM
from pandapower.estimation.idx_brch import IM_FROM, IM_TO, P_FROM, P_TO, Q_FROM, Q_TO
from pandapower.pypower.idx_brch import F_BUS, T_BUS, branch_cols
from pandapower.pypower.idx_bus import bus_cols
from pandapower.pypower.dIbr_dV import dIbr_dV
from pandapower.pypower.dSbr_dV import dSbr_dV
from pandapower.pypower.dSbus_dV import dSbus_dV
try:
    from pandapower.pf.makeYbus import makeYbus
except ImportError:
    from pandapower.pypower.makeYbus import makeYbus


class WLSAlgebra(object):
    def __init__(self, ppc, slack_buses, non_slack_buses):
        self.ppc = ppc
        self.slack_buses = slack_buses
        self.non_slack_buses = non_slack_buses
        self.create_y()
        bus = ppc["bus"][:, bus_cols:]
        branch = ppc["branch"][:, branch_cols:]
        self.measured = [np.flatnonzero(~np.isnan(column)) for column in
                         (bus[:, P], branch[:, P_FROM], branch[:, P_TO],
                          bus[:, Q], branch[:, Q_FROM], branch[:, Q_TO],
                          bus[:, VM], branch[:, IM_FROM], branch[:, IM_TO])]

    def create_y(self):
        branch = self.ppc["branch"]
        self.fb = branch[:, F_BUS].real.astype(int)
        self.tb = branch[:, T_BUS].real.astype(int)
        self.Y_bus, self.Yf, self.Yt = makeYbus(self.ppc["baseMVA"], self.ppc["bus"], branch)
        self.ppc["internal"].update(Yf=self.Yf, Yt=self.Yt, Y_bus=self.Y_bus)

    def get_y(self):
        return self.Y_bus.real.toarray(), self.Y_bus.imag.toarray()

    def create_hx(self, v, delta):
        voltage = v * np.exp(1j * delta)
        bus = voltage * np.conj(self.Y_bus.dot(voltage))
        current_f, current_t = self.Yf.dot(voltage), self.Yt.dot(voltage)
        power_f = voltage[self.fb] * np.conj(current_f)
        power_t = voltage[self.tb] * np.conj(current_t)
        readings = (bus.real, power_f.real, power_t.real, bus.imag, power_f.imag,
                    power_t.imag, v, abs(current_f), abs(current_t))
        return np.concatenate([values[indices] for values, indices in zip(readings, self.measured)])

    def _state_columns(self, angle, magnitude):
        return hstack((angle.tocsr()[:, self.non_slack_buses], magnitude), format="csr")

    def _bus_jacobian(self, voltage):
        magnitude, angle = dSbus_dV(self.Y_bus, voltage)
        return self._state_columns(angle, magnitude)

    def _current_jacobian(self, current, angle, magnitude):
        # d|I| = Re(conj(I) dI) / |I|. At a zero-current flat start, the
        # symmetric derivative is zero and the other measurements determine the step.
        direction = np.zeros_like(current)
        nonzero = abs(current) > 0.
        direction[nonzero] = np.conj(current[nonzero]) / abs(current[nonzero])
        return (diags(direction) * self._state_columns(angle, magnitude)).real.tocsr()

    def create_jacobian(self, v, delta):
        voltage = v * np.exp(1j * delta)
        bus = self._bus_jacobian(voltage)
        vm = self._state_columns(csr_matrix((len(v), len(v))), eye(len(v), format="csr"))
        branch = self.ppc["branch"]
        empty = csr_matrix((len(branch), bus.shape[1]))
        pf = pt = current_f = current_t = empty
        if any(len(self.measured[i]) for i in (1, 2, 4, 5)):
            fa, fm, ta, tm, _, _ = dSbr_dV(branch, self.Yf, self.Yt, voltage)
            pf, pt = self._state_columns(fa, fm), self._state_columns(ta, tm)
        if len(self.measured[7]) or len(self.measured[8]):
            fa, fm, ta, tm, i_f, i_t = dIbr_dV(branch, self.Yf, self.Yt, voltage)
            current_f = self._current_jacobian(i_f, fa, fm)
            current_t = self._current_jacobian(i_t, ta, tm)
        rows = (bus.real, pf.real, pt.real, bus.imag, pf.imag, pt.imag, vm, current_f, current_t)
        return vstack([matrix[indices] for matrix, indices in zip(rows, self.measured)]).toarray()


class WLSAlgebraZeroInjectionConstraints(WLSAlgebra):
    def create_hx_cx(self, v, delta, p_zero_inj, q_zero_inj):
        voltage = v * np.exp(1j * delta)
        bus = voltage * np.conj(self.Y_bus.dot(voltage))
        return self.create_hx(v, delta), np.r_[bus.real[p_zero_inj], bus.imag[q_zero_inj]]

    def create_jacobian(self, v, delta, p_zero_inj, q_zero_inj):
        measured = super(WLSAlgebraZeroInjectionConstraints, self).create_jacobian(v, delta)
        bus = self._bus_jacobian(v * np.exp(1j * delta))
        return measured, vstack((bus.real[p_zero_inj], bus.imag[q_zero_inj])).toarray()
