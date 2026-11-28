# -*- coding: utf-8 -*-

# Copyright (c) 2016-2019 by University of Kassel and Fraunhofer Institute for Energy Economics
# and Energy System Technology (IEE), Kassel. All rights reserved.


from collections import defaultdict, deque
from math import pi
from numpy import sign, nan, zeros, array, atleast_2d, sqrt, where, isfinite
from pandas import Series, DataFrame
from pandapower.pypower.idx_gen import GEN_BUS, PMIN, PMAX, QMIN, QMAX, GEN_STATUS
from pandapower.pypower.idx_cost import COST, MODEL, NCOST, POLYNOMIAL, PW_LINEAR
from pandapower.pypower.idx_bus import BUS_I, BASE_KV
import pandapower as pp

try:
    import pplog as logging
except ImportError:
    import logging
logger = logging.getLogger(__name__)

try:
    from pypower import ppoption, runpf, runopf, rundcpf, rundcopf
    ppopt = ppoption.ppoption(VERBOSE=0, OUT_ALL=0)
    pypower_import = True
except ImportError:
    pypower_import = False

ppc_elms = ["bus", "branch", "gen"]


def _polynomial_coefficients(row):
    if row[MODEL] == PW_LINEAR:
        raise NotImplementedError("Conversion of piecewise linear PYPOWER costs is unsupported")
    if row[MODEL] != POLYNOMIAL:
        raise ValueError("Unknown PYPOWER generator cost model %s" % row[MODEL])
    count = int(row[NCOST])
    if count != row[NCOST] or count < 1 or COST + count > len(row):
        raise ValueError("Invalid number of polynomial cost coefficients")
    if count > 3:
        raise NotImplementedError("Generator costs above quadratic degree are unsupported")
    coefficients = zeros(3)
    coefficients[:count] = row[COST:COST + count][::-1]
    return coefficients


def _gen_bus_info(ppc, idx_gen):
    bus_name = int(ppc["gen"][idx_gen, GEN_BUS])
    # assumption: there is only one bus with this bus_name:
    idx_bus = int(where(ppc["bus"][:, BUS_I] == bus_name)[0][0])
    current_bus_type = int(ppc["bus"][idx_bus, 1])

    same_bus_gen_idx = where(ppc["gen"][:, GEN_BUS] == ppc["gen"][idx_gen, GEN_BUS])[0].astype(int)
    same_bus_in_service_gen_idx = same_bus_gen_idx[where(ppc["gen"][same_bus_gen_idx, GEN_STATUS] > 0)]
    first_same_bus_in_service_gen_idx = same_bus_in_service_gen_idx[0] if len(
        same_bus_in_service_gen_idx) else None
    last_same_bus_in_service_gen_idx = same_bus_in_service_gen_idx[-1] if len(
        same_bus_in_service_gen_idx) else None

    return current_bus_type, idx_bus, same_bus_gen_idx, first_same_bus_in_service_gen_idx, \
        last_same_bus_in_service_gen_idx


def _is_line(from_kv, to_kv, branch):
    return from_kv == to_kv and branch[8] in (0, 1) and branch[9] == 0


def from_ppc(ppc, f_hz=50, validate_conversion=False, **kwargs):
    """
    This function converts pypower case files to pandapower net structure.

    INPUT:

        **ppc** : The pypower case file.

    OPTIONAL:

        **f_hz** (float, 50) - The frequency of the network.

        **validate_conversion** (bool, False) - If True, validate_from_ppc is run after conversion.
            For running the validation, the ppc must already contain the pypower
            powerflow results or pypower must be importable.

        ****kwargs** keyword arguments for validate_from_ppc if validate_conversion is True

    OUTPUT:

        **net** : pandapower net.

    EXAMPLE:

        import pandapower.converter as pc

        from pypower import case4gs

        ppc_net = case4gs.case4gs()

        net = pc.from_ppc(ppc_net, f_hz=60)

    """
    # --- catch common failures
    if Series(ppc['bus'][:, BASE_KV] <= 0).any():
        logger.info('There are false baseKV given in the pypower case file.')

    # --- general_parameters
    baseMVA = ppc['baseMVA']  # MVA
    omega = pi * f_hz  # 1/s
    MAX_VAL = 99999.

    net = pp.create_empty_network(f_hz=f_hz, sn_mva=baseMVA)

    # --- bus data -> create buses, sgen, load, shunt
    for i in range(len(ppc['bus'])):
        # create buses
        pp.create_bus(net, name=int(ppc['bus'][i, 0]), vn_kv=ppc['bus'][i, 9], type="b",
                      zone=ppc['bus'][i, 6], in_service=bool(ppc['bus'][i, 1] != 4),
                      max_vm_pu=ppc['bus'][i, 11], min_vm_pu=ppc['bus'][i, 12])
        # create sgen, load
        if ppc['bus'][i, 2] > 0:
            pp.create_load(net, i, p_mw=ppc['bus'][i, 2], q_mvar=ppc['bus'][i, 3],
                           controllable=False)
        elif ppc['bus'][i, 2] < 0:
            pp.create_sgen(net, i, p_mw=-ppc['bus'][i, 2], q_mvar=-ppc['bus'][i, 3],
                           type="", controllable=False)
        elif ppc['bus'][i, 3] != 0:
            pp.create_load(net, i, p_mw=ppc['bus'][i, 2], q_mvar=ppc['bus'][i, 3],
                           controllable=False)
        # create shunt
        if ppc['bus'][i, 4] != 0 or ppc['bus'][i, 5] != 0:
            pp.create_shunt(net, i, p_mw=ppc['bus'][i, 4],
                            q_mvar=-ppc['bus'][i, 5])
    # unused data of ppc: Vm, Va (partwise: in ext_grid), zone

    # --- gen data -> create ext_grid, gen, sgen
    ppc = dict(ppc, gen=atleast_2d(ppc["gen"]))
    gen_lookup = DataFrame(index=range(len(ppc["gen"])), columns=["element", "element_type"])
    for i in range(len(ppc['gen'][:, 0])):
        current_bus_type, current_bus_idx, same_bus_gen_idx, first_same_bus_in_service_gen_idx, \
            last_same_bus_in_service_gen_idx = _gen_bus_info(ppc, i)
        # create ext_grid
        if current_bus_type == 3:
            if i == first_same_bus_in_service_gen_idx:
                gen_lookup.at[i, "element"] = pp.create_ext_grid(
                    net, bus=current_bus_idx, vm_pu=ppc['gen'][last_same_bus_in_service_gen_idx, 5],
                    va_degree=ppc['bus'][current_bus_idx, 8], in_service=bool(ppc['gen'][i, 7] > 0),
                    max_p_mw=ppc['gen'][i, PMAX], min_p_mw=ppc['gen'][i, PMIN],
                    max_q_mvar=ppc['gen'][i, QMAX], min_q_mvar=ppc['gen'][i, QMIN])
                gen_lookup.at[i, "element_type"] = 'ext_grid'
                if ppc['gen'][i, 4] > ppc['gen'][i, 3]:
                    logger.info('min_q_mvar of gen %d must be less than max_q_mvar but is not.' % i)
                if -ppc['gen'][i, 9] < -ppc['gen'][i, 8]:
                    logger.info('max_p_mw of gen %d must be less than min_p_mw but is not.' % i)
            else:
                current_bus_type = 1
        # create gen
        elif current_bus_type == 2:
            if i == first_same_bus_in_service_gen_idx:
                gen_lookup.at[i, "element"] = pp.create_gen(
                    net, bus=current_bus_idx, vm_pu=ppc['gen'][last_same_bus_in_service_gen_idx, 5],
                    p_mw=ppc['gen'][i, 1],
                    in_service=bool(ppc['gen'][i, 7] > 0), controllable=True,
                    max_p_mw=ppc['gen'][i, PMAX], min_p_mw=ppc['gen'][i, PMIN],
                    max_q_mvar=ppc['gen'][i, QMAX], min_q_mvar=ppc['gen'][i, QMIN])
                gen_lookup.at[i, "element_type"] = 'gen'
                if ppc['gen'][i, 1] < 0:
                    logger.info('p_mw of gen %d must be less than zero but is not.' % i)
                if ppc['gen'][i, 4] > ppc['gen'][i, 3]:
                    logger.info('min_q_mvar of gen %d must be less than max_q_mvar but is not.' % i)
                if -ppc['gen'][i, 9] < -ppc['gen'][i, 8]:
                    logger.info('max_p_mw of gen %d must be less than min_p_mw but is not.' % i)
            else:
                current_bus_type = 1
        # create sgen
        if current_bus_type == 1:
            gen_lookup.at[i, "element"] = pp.create_sgen(
                net, bus=current_bus_idx, p_mw=ppc['gen'][i, 1],
                q_mvar=ppc['gen'][i, 2], type="", in_service=bool(ppc['gen'][i, 7] > 0),
                max_p_mw=ppc['gen'][i, PMAX], min_p_mw=ppc['gen'][i, PMIN],
                max_q_mvar=ppc['gen'][i, QMAX], min_q_mvar=ppc['gen'][i, QMIN],
                controllable=True)
            gen_lookup.at[i, "element_type"] = 'sgen'
            if ppc['gen'][i, 1] < 0:
                logger.info('p_mw of sgen %d must be less than zero but is not.' % i)
            if ppc['gen'][i, 4] > ppc['gen'][i, 3]:
                logger.info('min_q_mvar of gen %d must be less than max_q_mvar but is not.' % i)
            if -ppc['gen'][i, 9] < -ppc['gen'][i, 8]:
                logger.info('max_p_mw of gen %d must be less than min_p_mw but is not.' % i)
    # unused data of ppc: Vg (partwise: in ext_grid and gen), mBase, Pc1, Pc2, Qc1min, Qc1max,
    # Qc2min, Qc2max, ramp_agc, ramp_10, ramp_30,ramp_q, apf

    # --- branch data -> create line, trafo
    for i in range(len(ppc['branch'])):
        from_bus = pp.get_element_index(net, 'bus', name=int(ppc['branch'][i, 0]))
        to_bus = pp.get_element_index(net, 'bus', name=int(ppc['branch'][i, 1]))

        from_vn_kv = ppc['bus'][from_bus, 9]
        to_vn_kv = ppc['bus'][to_bus, 9]
        if _is_line(from_vn_kv, to_vn_kv, ppc["branch"][i]):
            Zni = ppc['bus'][to_bus, 9]**2/baseMVA  # ohm
            max_i_ka = ppc['branch'][i, 5]/ppc['bus'][to_bus, 9]/sqrt(3)
            if max_i_ka == 0.0:
                max_i_ka = MAX_VAL
                logger.debug("ppc branch rateA is zero -> Using MAX_VAL instead to calculate " +
                             "maximum branch flow")
            pp.create_line_from_parameters(
                net, from_bus=from_bus, to_bus=to_bus, length_km=1,
                r_ohm_per_km=ppc['branch'][i, 2]*Zni, x_ohm_per_km=ppc['branch'][i, 3]*Zni,
                c_nf_per_km=ppc['branch'][i, 4]/Zni/omega*1e9/2,
                max_i_ka=max_i_ka, type='ol', max_loading_percent=100,
                in_service=bool(ppc['branch'][i, 10]))

        else:  # create transformer
            if from_vn_kv >= to_vn_kv:
                hv_bus = from_bus
                vn_hv_kv = from_vn_kv
                lv_bus = to_bus
                vn_lv_kv = to_vn_kv
                tap_side = 'hv'
            else:
                hv_bus = to_bus
                vn_hv_kv = to_vn_kv
                lv_bus = from_bus
                vn_lv_kv = from_vn_kv
                tap_side = 'lv'
                if from_vn_kv == to_vn_kv:
                    logger.warning('The pypower branch %d (from_bus, to_bus)=(%d, %d) is considered'
                                   ' as a transformer because of a ratio != 0 | 1 but it connects '
                                   'the same voltage level', i, ppc['branch'][i, 0],
                                   ppc['branch'][i, 1])
            rk = ppc['branch'][i, 2]
            xk = ppc['branch'][i, 3]
            zk = (rk ** 2 + xk ** 2) ** 0.5
            sn = ppc['branch'][i, 5]
            if sn == 0.0:
                sn = MAX_VAL
                logger.debug("ppc branch rateA is zero -> Using MAX_VAL instead to calculate " +
                             "apparent power")
            ratio_1 = 0 if ppc['branch'][i, 8] == 0 else (ppc['branch'][i, 8] - 1) * 100
            i0_percent = -ppc['branch'][i, 4] * 100 * baseMVA / sn
            if i0_percent < 0:
                logger.info('A transformer always behaves inductive consumpting but the '
                            'susceptance of pypower branch %d (from_bus, to_bus)=(%d, %d) is '
                            'positive.', i, ppc['branch'][i, 0], ppc['branch'][i, 1])

            pp.create_transformer_from_parameters(
                net, hv_bus=hv_bus, lv_bus=lv_bus, sn_mva=sn, vn_hv_kv=vn_hv_kv,
                vn_lv_kv=vn_lv_kv, vk_percent=sign(xk) * zk * sn * 100 / baseMVA,
                vkr_percent=rk * sn * 100 / baseMVA, max_loading_percent=100,
                pfe_kw=0, i0_percent=i0_percent, in_service=bool(ppc['branch'][i, 10]),
                shift_degree=ppc['branch'][i, 9] if tap_side == 'hv' else -ppc['branch'][i, 9],
                tap_step_percent=abs(ratio_1) if ratio_1 else nan,
                tap_pos=sign(ratio_1) if ratio_1 else nan,
                tap_side=tap_side if ratio_1 else None, tap_neutral=0 if ratio_1 else nan)
    # unused data of ppc: rateB, rateC

    if 'gencost' in ppc and len(ppc['gencost']):
        costs = atleast_2d(ppc['gencost'])
        ng = len(gen_lookup)
        if len(costs) > 2 * ng:
            raise ValueError("More generator cost rows than active and reactive power variables")
        for i in range(min(len(costs), ng)):
            cp = _polynomial_coefficients(costs[i])
            cq = _polynomial_coefficients(costs[ng + i]) if ng + i < len(costs) else zeros(3)
            pp.create_poly_cost(net, gen_lookup.at[i, "element"], gen_lookup.at[i, "element_type"],
                                cp1_eur_per_mw=cp[1], cp0_eur=cp[0], cp2_eur_per_mw2=cp[2],
                                cq1_eur_per_mvar=cq[1], cq0_eur=cq[0], cq2_eur_per_mvar2=cq[2])

    # areas are unconverted

    if validate_conversion:
        if not validate_from_ppc(ppc, net, **kwargs):
            logger.error("Validation failed.")

    return net


def _validate_diff_res(diff_res, max_diff_values):
    columns = {"bus_vm_pu": ("bus", 0), "bus_va_degree": ("bus", 1),
               "branch_p_mw": ("branch", [0, 2]), "branch_q_mvar": ("branch", [1, 3]),
               "gen_p_mw": ("gen", 0), "gen_q_mvar": ("gen", 1)}
    aliases = {"vm_pu": "bus_vm_pu", "va_degree": "bus_va_degree",
               "p_branch_mw": "branch_p_mw", "q_branch_mvar": "branch_q_mvar",
               "p_gen_mw": "gen_p_mw", "q_gen_mvar": "gen_q_mvar"}
    if not isinstance(max_diff_values, dict) or not max_diff_values:
        raise ValueError("At least one conversion tolerance is required")
    matches = True
    for name, limit in max_diff_values.items():
        key = aliases.get(name, name)
        if key not in columns or not isfinite(limit) or limit < 0:
            raise ValueError("Invalid conversion tolerance %s=%s" % (name, limit))
        table, col = columns[key]
        if not (abs(diff_res[table][:, col]) <= limit).all():
            matches = False
    return matches


def validate_from_ppc(ppc_net, net, pf_type="runpp", max_diff_values={
    "bus_vm_pu": 1e-6, "bus_va_degree": 1e-5, "branch_p_mw": 1e-6, "branch_q_mvar": 1e-6,
        "gen_p_mw": 1e-6, "gen_q_mvar": 1e-6}, run=True):
    """
    This function validates the pypower case files to pandapower net structure conversion via a \
    comparison of loadflow calculation results. (Hence the opf cost conversion is not validated.)

    INPUT:

        **ppc_net** - The pypower case file, which must already contain the pypower powerflow
            results or pypower must be importable.

        **net** - The pandapower network.

    OPTIONAL:

        **pf_type** ("runpp", string) - Type of validated power flow. Possible are ("runpp",
            "rundcpp", "runopp", "rundcopp")

        **max_diff_values** - Dictionary of nonnegative absolute tolerances. The quantities
        are bus_vm_pu, bus_va_degree, branch_p_mw, branch_q_mvar, gen_p_mw and gen_q_mvar.
        The aliases vm_pu, va_degree, p_branch_mw, q_branch_mvar, p_gen_mw and q_gen_mvar
        are also accepted. Branch limits apply at both terminals. At a bus with parallel
        generators, reactive power is compared for the group.

        **run** (True, bool or list of two bools) - changing the value to False avoids trying to run
            (optimal) loadflows. Giving a list of two bools addresses first pypower and second
            pandapower.

    OUTPUT:

        **conversion_success** - conversion_success is returned as False if pypower or pandapower
        cannot calculate a powerflow or if the maximum difference values (max_diff_values )
        cannot be hold.

    EXAMPLE:

        import pandapower.converter as pc

        net = pc.from_ppc(ppc_net, f_hz=50)

        conversion_success = pc.validate_from_ppc(ppc_net, net)

    NOTE:

        The user has to take care that the loadflow results already are included in the provided \
        ppc_net or pypower is importable.
    """
    ppc_net = dict(ppc_net, gen=atleast_2d(ppc_net["gen"]))
    if pf_type not in ("runpp", "rundcpp", "runopp", "rundcopp"):
        raise ValueError("Unknown conversion validation method %s" % pf_type)
    if "opp" in pf_type:
        if bool(len(net.poly_cost) or len(net.pwl_cost)) != bool(len(ppc_net.get("gencost", []))):
            logger.error("The networks disagree on the presence of dispatch costs.")
            return False

    # guarantee run parameter as list, for pypower and pandapower (optimal) powerflow run
    run = [run, run] if isinstance(run, bool) else run

    # --- check pypower powerflow success, if possible
    if pypower_import and run[0]:
        try:
            if pf_type == "runpp":
                ppc_net = runpf.runpf(ppc_net, ppopt)[0]
            elif pf_type == "rundcpp":
                ppc_net = rundcpf.rundcpf(ppc_net, ppopt)[0]
            elif pf_type == "runopp":
                ppc_net = runopf.runopf(ppc_net, ppopt)
            elif pf_type == "rundcopp":
                ppc_net = rundcopf.rundcopf(ppc_net, ppopt)
            else:
                raise ValueError("The pf_type %s is unknown" % pf_type)
        except Exception:
            logger.exception("The reference PYPOWER calculation failed.")
            return False
    ppc_success = True
    if 'success' in ppc_net.keys():
        if ppc_net['success'] != 1:
            ppc_success = False
            logger.error("The given ppc data indicates an unsuccessful pypower powerflow: " +
                         "'ppc_net['success'] != 1'")
    if (ppc_net['branch'].shape[1] < 17):
        ppc_success = False
        logger.error("The shape of given ppc data indicates missing pypower powerflow results.")

    # --- try to run a pandapower powerflow
    if run[1]:
        try:
            if pf_type == "runpp":
                try:
                    pp.runpp(net, init="dc", calculate_voltage_angles=True, trafo_model="pi")
                except pp.LoadflowNotConverged:
                    pp.runpp(net, init="flat", calculate_voltage_angles=True, trafo_model="pi")
            elif pf_type == "rundcpp":
                pp.rundcpp(net, trafo_model="pi")
            elif pf_type == "runopp":
                try:
                    pp.runopp(net, init="flat", calculate_voltage_angles=True)
                except pp.OPFNotConverged:
                    pp.runopp(net, init="pf", calculate_voltage_angles=True)
            else:
                pp.rundcopp(net)
        except (pp.OPFNotConverged, pp.LoadflowNotConverged):
            logger.exception("The converted network did not converge.")
            return False

    # --- prepare powerflow result comparison by reordering pp results as they are in ppc results
    if not ppc_success:
        return False
    if "opp" in pf_type:
        if not net.OPF_converged:
            return False
    elif not net.converged:
        return False

    # --- store pypower powerflow results
    ppc_res = dict.fromkeys(ppc_elms)
    ppc_res["branch"] = ppc_net['branch'][:, 13:17]
    ppc_res["bus"] = ppc_net['bus'][:, 7:9]
    ppc_res["gen"] = ppc_net['gen'][:, 1:3]

    # Match terminal powers in PPC order, including parallel elements and reversed transformers.
    bus_indices = dict(zip(net.bus.name, net.bus.index))
    pp_res = {"branch": [], "gen": []}
    gen_indices = defaultdict(deque)
    for kind in ("ext_grid", "gen", "sgen"):
        elements = net[kind]
        if kind == "sgen" and "controllable" in elements:
            # Negative fixed demand is also imported as an sgen, before the PPC generator rows.
            elements = elements.loc[elements.controllable.fillna(False)]
        for idx, bus in elements.bus.items():
            gen_indices[kind, bus].append(idx)

    branch_indices = defaultdict(deque)
    for kind, terminals in (("line", ["from_bus", "to_bus"]), ("trafo", ["hv_bus", "lv_bus"])):
        for idx, first, second in net[kind][terminals].itertuples():
            branch_indices[kind, first, second].append(idx)

    gen_buses = ppc_net["gen"][:, GEN_BUS]
    try:
        bus_order = [bus_indices[number] for number in ppc_net["bus"][:, BUS_I]]
        pp_res["bus"] = net.res_bus.loc[bus_order, ["vm_pu", "va_degree"]].values
        for i, number in enumerate(gen_buses):
            bus_type, _, _, first_online, _ = _gen_bus_info(ppc_net, i)
            kind = {2: "gen", 3: "ext_grid"}.get(bus_type, "sgen") if i == first_online else "sgen"
            idx = gen_indices[kind, bus_indices[number]].popleft()
            pp_res["gen"].append(net["res_" + kind].loc[idx, ["p_mw", "q_mvar"]].values)

        for row in ppc_net["branch"]:
            first, second = bus_indices[row[0]], bus_indices[row[1]]
            from_kv, to_kv = net.bus.vn_kv.at[first], net.bus.vn_kv.at[second]
            if _is_line(from_kv, to_kv, row):
                kind = "line"
                columns = ["p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar"]
            else:
                kind = "trafo"
                columns = ["p_hv_mw", "q_hv_mvar", "p_lv_mw", "q_lv_mvar"]
                if from_kv < to_kv:
                    first, second = second, first
                    columns = columns[2:] + columns[:2]
            idx = branch_indices[kind, first, second].popleft()
            pp_res["branch"].append(net["res_" + kind].loc[idx, columns].values)
    except (KeyError, IndexError):
        logger.exception("A PPC bus, generator or branch has no matching network result.")
        return False
    pp_res["gen"] = array(pp_res["gen"]).reshape(-1, 2)
    pp_res["branch"] = array(pp_res["branch"]).reshape(-1, 4)

    # --- do the powerflow result comparison
    diff_res = dict.fromkeys(ppc_elms)
    diff_res["bus"] = ppc_res["bus"] - pp_res["bus"]
    diff_res["bus"][:, 1] -= diff_res["bus"][0, 1]  # remove va_degree offset
    diff_res["branch"] = ppc_res["branch"] - pp_res["branch"]
    diff_res["gen"] = ppc_res["gen"] - pp_res["gen"]
    # comparison of buses with several generator units only as q sum
    for bus in set(gen_buses):
        rows = gen_buses == bus
        diff_res["gen"][rows, 1] = diff_res["gen"][rows, 1].sum()
    return _validate_diff_res(diff_res, max_diff_values)
