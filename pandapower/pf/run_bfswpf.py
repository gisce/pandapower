# -*- coding: utf-8 -*-

# Copyright (c) 2016-2019 by University of Kassel and Fraunhofer Institute for Energy Economics
# and Energy System Technology (IEE), Kassel. All rights reserved.



from time import time  # alternatively use import timeit.default_timer as time

import numpy as np
import scipy as sp
from pandapower.pypower.idx_brch import F_BUS, T_BUS, BR_R, BR_X, BR_B, TAP, BR_STATUS, SHIFT
from pandapower.pypower.idx_bus import BUS_I, BUS_TYPE, GS, BS
from pandapower.pypower.idx_gen import GEN_BUS, QG, QMAX, QMIN, GEN_STATUS, VG
from pandapower.pypower.makeSbus import makeSbus
from scipy.sparse import csr_matrix, csgraph
from scipy.sparse.linalg import splu

from pandapower.auxiliary import ppException
from pandapower.pypower.bustypes import bustypes
from pandapower.pypower.newtonpf import _evaluate_Fx, _check_for_convergence
from pandapower.pypower.pfsoln import pfsoln
from pandapower.pf.run_newton_raphson_pf import _get_Y_bus
from pandapower.pf.runpf_pypower import _import_numba_extensions_if_flag_is_true
from pandapower.pf.ppci_variables import _get_pf_variables_from_ppci


class LoadflowNotConverged(ppException):
    """
    Exception being raised in case loadflow did not converge.
    """
    pass


def _make_bibc_bcbv(bus, branch, graph):
    """
    performs depth-first-search bus ordering and creates Direct Load Flow (DLF) matrix
    which establishes direct relation between bus current injections and voltage drops from each bus to the root bus

    :param ppc: matpower-type case data
    :return: DLF matrix DLF = BIBC * BCBV where
                    BIBC - Bus Injection to Branch-Current
                    BCBV - Branch-Current to Bus-Voltage
            ppc with bfs ordering
            original bus names bfs ordered (used to convert voltage array back to normal)
    """

    nobus = bus.shape[0]
    nobranch = branch.shape[0]

    # reference bus is assumed as root bus for a radial network
    refs = bus[bus[:, BUS_TYPE] == 3, BUS_I]
    norefs = len(refs)

    G = graph.copy()  # network graph

    # dictionary with impedance values keyed by branch tuple (frombus, tobus)
    # TODO use list or array, not both
    branches_lst = list(zip(branch[:, F_BUS].real.astype(int), branch[:, T_BUS].real.astype(int)))
    branches_arr = branch[:, F_BUS:T_BUS + 1].real.astype(int)
    branches_ind_dict = dict(zip(zip(branches_arr[:, 0], branches_arr[:, 1]), range(0, nobranch)))
    branches_ind_dict.update(dict(zip(zip(branches_arr[:, 1], branches_arr[:, 0]), range(0, nobranch))))

    tap = branch[:, TAP]  # * np.exp(1j * np.pi / 180 * branch[:, SHIFT])
    z_ser = (branch[:, BR_R].real + 1j * branch[:, BR_X].real) * tap  # series impedance
    z_brch_dict = dict(zip(branches_lst, z_ser))

    # initialization of lists for building sparse BIBC and BCBV matrices
    rowi_BIBC = []
    coli_BIBC = []
    data_BIBC = []
    data_BCBV = []

    loop_column = nobus
    buses_ordered_bfs_nets = []
    for ref in refs:
        # ordering buses according to breadth-first-search (bfs)
        buses_ordered_bfs, predecs_bfs = csgraph.breadth_first_order(G, ref, directed=False, return_predecessors=True)
        buses_ordered_bfs_nets.append(buses_ordered_bfs)
        branches_ordered_bfs = list(zip(predecs_bfs[buses_ordered_bfs[1:]], buses_ordered_bfs[1:]))
        G_tree = csgraph.breadth_first_tree(G, ref, directed=False)

        # if multiple networks get subnetwork branches
        if norefs > 1:
            branches_sub_mask = (np.isin(branches_arr[:, 0], buses_ordered_bfs) &
                                 np.isin(branches_arr[:, 1], buses_ordered_bfs))
            branches = np.sort(branches_arr[branches_sub_mask, :], axis=1)
        else:
            branches = np.sort(branches_arr, axis=1)

        # identify loops if graph is not a tree
        branches_loops = []
        if G_tree.nnz < branches.shape[0]:
            G_tree_nnzs = G_tree.nonzero()
            branches_tree = np.sort(np.array([G_tree_nnzs[0], G_tree_nnzs[1]]).T, axis=1)
            branches_loops = (set(zip(branches[:, 0], branches[:, 1])) -
                              set(zip(branches_tree[:, 0], branches_tree[:, 1])))

        # #------ building BIBC and BCBV martrices ------
        # branches in trees
        brchi = 0
        for brch in branches_ordered_bfs:
            tree_down, predecs = csgraph.breadth_first_order(G_tree, brch[1], directed=True, return_predecessors=True)
            if len(tree_down) == 1:  # If at leaf
                pass
            if brch in z_brch_dict:
                z_br = z_brch_dict[brch]
            else:
                z_br = z_brch_dict[brch[::-1]]
            rowi_BIBC += [branches_ind_dict[brch]] * len(tree_down)
            coli_BIBC += list(tree_down)
            data_BCBV += [z_br] * len(tree_down)
            data_BIBC += [1] * len(tree_down)

        # branches from loops
        for brch_loop in sorted(branches_loops):
            path_lens, path_preds = csgraph.shortest_path(G_tree, directed=False,
                                                          indices=brch_loop, return_predecessors=True)
            init, end = brch_loop
            loop = [end]
            while init != end:
                end = path_preds[0, end]
                loop.append(end)

            loop_size = len(loop)
            coli_BIBC += [loop_column] * loop_size
            loop_column += 1
            for i in range(len(loop)):
                brch = (loop[i - 1], loop[i])
                if np.argwhere(buses_ordered_bfs == brch[0]) < np.argwhere(buses_ordered_bfs == brch[1]):
                    brch_direct = 1
                else:
                    brch_direct = -1
                data_BIBC.append(brch_direct)

                if brch in branches_ind_dict:
                    rowi_BIBC.append(branches_ind_dict[brch])
                else:
                    rowi_BIBC.append(branches_ind_dict[brch[::-1]])

                if brch in z_brch_dict:
                    data_BCBV.append(z_brch_dict[brch] * brch_direct)
                else:
                    data_BCBV.append(z_brch_dict[brch[::-1]] * brch_direct)

                brchi += 1

    # construction of the BIBC matrix
    # Compress bus indices after removing each island's reference bus.
    non_reference = np.flatnonzero(bus[:, BUS_TYPE] != 3)
    columns = np.empty(loop_column, dtype=int)
    columns[non_reference] = np.arange(len(non_reference))
    columns[nobus:] = np.arange(len(non_reference), loop_column - norefs)
    indices = (rowi_BIBC, columns[np.asarray(coli_BIBC, dtype=int)])
    shape = (nobranch, loop_column - norefs)
    BIBC = csr_matrix((data_BIBC, indices), shape=shape)
    BCBV = csr_matrix((data_BCBV, indices), shape=shape).transpose()

    if BCBV.shape[0] > len(non_reference):  # if nbrch > len(non_reference) -> network has loops
        DLF_loop = BCBV * BIBC
        # DLF = [A  M.T ]
        #       [M  N   ]
        A = DLF_loop[0:len(non_reference), 0:len(non_reference)]
        M = DLF_loop[len(non_reference):, 0:len(non_reference)]
        N = DLF_loop[len(non_reference):, len(non_reference):].toarray()
        # considering the fact that number of loops is relatively small, N matrix is expected to be small and dense
        # ...in that case dense version is more efficient, i.e. N is transformed to dense and
        # inverted using sp.linalg.inv(N)
        DLF = A - M.T * csr_matrix(sp.linalg.inv(N)) * M  # Kron's Reduction
    else:  # no loops -> radial network
        DLF = BCBV * BIBC

    return DLF, buses_ordered_bfs_nets


def _get_bibc_bcbv(ppci, options, bus, branch, graph):
    recycle = options["recycle"]

    if recycle["bfsw"] and ppci["internal"]["DLF"].size:
        DLF, buses_ordered_bfs_nets = ppci["internal"]['DLF'], \
                                      ppci["internal"]['buses_ord_bfs_nets']
    else:
        ## build matrices
        DLF, buses_ordered_bfs_nets = _make_bibc_bcbv(bus, branch, graph)
        if recycle["bfsw"]:
            ppci["internal"]['DLF'], \
            ppci["internal"]['buses_ord_bfs_nets'] = DLF, buses_ordered_bfs_nets

    return ppci, DLF, buses_ordered_bfs_nets


def _makeYsh_bfsw(bus, branch, baseMVA):
    # compute shunt admittance
    # if Psh is the real power consumed by the shunt at V = 1.0 p.u. and Qsh is the reactive power injected by
    # the shunt at V = 1.0 p.u. then Psh - j Qsh = V * conj(Ysh * V) = conj(Ysh) = Gs - j Bs,
    # vector of shunt admittances
    nobus = bus.shape[0]

    Ysh = (bus[:, GS] + 1j * bus[:, BS]) / baseMVA

    # Line charging susceptance BR_B is also added as shunt admittance:
    # summation of charging susceptances per each bus
    stat = branch[:, BR_STATUS]  ## ones at in-service branches
    Ys = stat / (branch[:, BR_R] + 1j * branch[:, BR_X])
    ysh = (- branch[:, BR_B].imag + 1j * (branch[:, BR_B].real)) / 2
    tap = branch[:, TAP]  # * np.exp(1j * np.pi / 180 * branch[:, SHIFT])

    ysh_f = Ys * (1 - tap) / (tap * np.conj(tap)) + ysh / (tap * np.conj(tap))
    ysh_t = Ys * (tap - 1) / tap + ysh

    Gch = (np.bincount(branch[:, F_BUS].real.astype(int), weights=ysh_f.real, minlength=nobus) +
           np.bincount(branch[:, T_BUS].real.astype(int), weights=ysh_t.real, minlength=nobus))
    Bch = (np.bincount(branch[:, F_BUS].real.astype(int), weights=ysh_f.imag, minlength=nobus) +
           np.bincount(branch[:, T_BUS].real.astype(int), weights=ysh_t.imag, minlength=nobus))

    Ysh += Gch + 1j * Bch

    return Ysh


def _bfswpf(sweep, V_ref, pv_reactance, Ysh, bus, gen, baseMVA, Ybus, Sbus, V0, pv, pq,
            options, zip_power=None, **kwargs):
    """
    distribution power flow solution according to [1]
    The sweep maps current injections at non-reference buses to voltage
    changes relative to the open-circuit voltage V_ref. The PV control uses
    the driving-point reactance at each voltage-controlled bus.
    """
    enforce_q_lims = options["enforce_q_lims"]
    tolerance_pu = options["tolerance_mva"] / baseMVA
    max_it = options["max_iteration"]
    voltage_depend_loads = options["voltage_depend_loads"]
    verbose = kwargs["VERBOSE"]
    tol_mva_inner = kwargs.get("tolerance_mva_pv", 1.e-2)
    max_iter_pv = kwargs.get("max_iter_pv", 100)

    mask_root = ~ (bus[:, BUS_TYPE] == 3)  # mask for eliminating root bus

    # detect generators on PV buses which have status ON
    gen_pv = np.isin(gen[:, GEN_BUS], pv) & (gen[:, GEN_STATUS] > 0)

    Iinj = np.conj(Sbus / V0) - Ysh * V0   # Initial current injections

    V = V0.copy()

    n_iter = 0
    converged = 0
    if verbose:
        print(' -- AC Power Flow (Backward/Forward sweep)\n')

    while not converged and n_iter < max_it:
        n_iter_inner = 0
        n_iter += 1

        deltaV = sweep(Iinj[mask_root])
        V[mask_root] = V_ref[mask_root] + deltaV

        # ##
        # inner loop for considering PV buses
        # TODO improve PV buses inner loop
        inner_loop_converged = False
        while not inner_loop_converged and len(pv) > 0:

            pv_buses = gen[gen_pv, GEN_BUS].astype(int)
            Vmis = gen[gen_pv, VG] ** 2 - np.abs(V[pv_buses]) ** 2
            dQ = baseMVA * Vmis / (2 * pv_reactance[pv_buses])

            gen[gen_pv, QG] += dQ

            # avoid calling makeSbus, update only Sbus for pv nodes
            Sbus = (makeSbus(baseMVA, bus, gen, vm=abs(V), zip_power=zip_power)
                    if voltage_depend_loads else
                    makeSbus(baseMVA, bus, gen))
            Iinj = np.conj(Sbus / V) - Ysh * V
            deltaV = sweep(Iinj[mask_root])
            # Damping avoids oscillations when a PV bus supplies loop currents.
            V[mask_root] = (V_ref[mask_root] + deltaV + V[mask_root]) / 2

            if n_iter_inner > max_iter_pv:
                raise LoadflowNotConverged(" FBSW Power Flow did not converge - inner iterations for PV nodes "
                                           "reached maximum value of {0}!".format(max_iter_pv))

            n_iter_inner += 1

            if np.all(np.abs(dQ) < tol_mva_inner):  # inner loop termination criterion
                inner_loop_converged = True

        # testing termination criterion -
        if voltage_depend_loads:
            Sbus = makeSbus(baseMVA, bus, gen, vm=abs(V), zip_power=zip_power)
        F = _evaluate_Fx(Ybus, V, Sbus, pv, pq)
        # check tolerance
        converged = _check_for_convergence(F, tolerance_pu)

        if converged and enforce_q_lims:
            limited = gen_pv & ((gen[:, QG] < gen[:, QMIN]) | (gen[:, QG] > gen[:, QMAX]))
            if limited.any():
                gen[limited, QG] = np.clip(gen[limited, QG], gen[limited, QMIN], gen[limited, QMAX])
                bus[gen[limited, GEN_BUS].astype(int), BUS_TYPE] = 1
                _, pv, pq = bustypes(bus, gen)
                gen_pv = np.isin(gen[:, GEN_BUS], pv) & (gen[:, GEN_STATUS] > 0)
                Sbus = makeSbus(baseMVA, bus, gen, vm=abs(V) if voltage_depend_loads else None,
                                zip_power=zip_power)
                converged = False

        if converged and verbose:
            print("\nFwd-back sweep power flow converged in "
                  "{0} iterations.\n".format(n_iter))

        # updating injected currents
        Iinj = np.conj(Sbus / V) - Ysh * V

    return V, converged


def _run_bfswpf(ppci, options, **kwargs):
    """
    SPARSE version of distribution power flow solution according to [1]
    :References:
    [1] Jen-Hao Teng, "A Direct Approach for Distribution System Load Flow Solutions",
    IEEE Transactions on Power Delivery, vol. 18, no. 3, pp. 882-887, July 2003.

    :param ppci: matpower-style case data
    :param options: pf options
    :return: results (pypower style), success (flag about PF convergence)
    """
    time_start = time()  # starting pf calculation timing

    baseMVA, bus, gen, branch, ref, pv, pq, _, gbus, V0, ref_gens = _get_pf_variables_from_ppci(ppci)

    _, makeYbus = _import_numba_extensions_if_flag_is_true(options["numba"])

    nobus = bus.shape[0]
    nobranch = branch.shape[0]

    # generate Sbus
    zip_power = ppci["internal"].get("zip_power")
    Sbus = makeSbus(baseMVA, bus, gen, vm=abs(V0) if zip_power is not None else None,
                    zip_power=zip_power)
    # generate results for original bus ordering
    # Ybus, Yf, Yt = makeYbus(baseMVA, bus, branch)
    ppci, Ybus, Yf, Yt = _get_Y_bus(ppci, options, makeYbus, baseMVA, bus, branch)

    non_ref = np.flatnonzero(bus[:, BUS_TYPE] != 3)
    V_ref = V0.copy()
    pv_reactance = np.zeros(nobus)
    pv_rows = np.searchsorted(non_ref, pv)

    if np.any(branch[:, SHIFT]):
        # A loop with a nonzero net phase shift carries a circulating current
        # even at no load. Include complex taps in the linear network solve.
        reduced = Ybus[non_ref, :][:, non_ref].tocsc()
        sweep = splu(reduced).solve
        V_ref[non_ref] = sweep(-Ybus[non_ref, :][:, ref].dot(V0[ref]))
        V0 = V_ref.copy()
        Ysh = 0  # The full admittance matrix already includes shunts.
        unit = np.zeros(len(non_ref), dtype=complex)
        for pv_bus, row in zip(pv, pv_rows):
            unit[row] = 1
            pv_reactance[pv_bus] = sweep(unit)[row].imag
            unit[row] = 0
    else:
        bus_from = branch[:, F_BUS].real.astype(int)
        bus_to = branch[:, T_BUS].real.astype(int)
        graph = csr_matrix((np.ones(nobranch), (bus_from, bus_to)),
                           shape=(nobus, nobus))
        ppci, DLF, islands = _get_bibc_bcbv(ppci, options, bus, branch, graph)
        sweep = DLF.dot
        pv_reactance[pv] = DLF.diagonal()[pv_rows].imag
        Ysh = _makeYsh_bfsw(bus, branch, baseMVA)
        for ref_bus, island in zip(ref, islands):
            V_ref[island] = V0[ref_bus]

    V_final, success = _bfswpf(sweep, V_ref, pv_reactance, Ysh, bus, gen,
                               baseMVA, Ybus, Sbus, V0, pv, pq, options,
                               zip_power=zip_power, **kwargs)

    # #----- output results to ppc ------
    ppci["et"] = time() - time_start  # pf time end

    bus, gen, branch = pfsoln(baseMVA, bus, gen, branch, Ybus, Yf, Yt, V_final, ref, ref_gens,
                              zip_power=zip_power)
    # bus, gen, branch = pfsoln_bfsw(baseMVA, bus, gen, branch, V_final, ref, pv, pq, BIBC, ysh_f,ysh_t,Iinj, Sbus)

    ppci["success"] = success

    ppci["bus"], ppci["gen"], ppci["branch"] = bus, gen, branch

    return ppci, success
