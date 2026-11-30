# -*- coding: utf-8 -*-

# Copyright (c) 2016-2019 by University of Kassel and Fraunhofer Institute for Energy Economics
# and Energy System Technology (IEE), Kassel. All rights reserved.


import numpy as np
import pandas as pd
from pandapower.auxiliary import _select_is_elements_numba, _add_ppc_options, _add_auxiliary_elements
from pandapower.pd2ppc import _pd2ppc
from pandapower.estimation.idx_bus import *
from pandapower.estimation.idx_brch import *
from pandapower.pypower.idx_brch import branch_cols
from pandapower.pypower.idx_bus import bus_cols
from pandapower.pf.run_newton_raphson_pf import _run_dc_pf
from pandapower.run import rundcpp
from pandapower.create import create_buses, create_line_from_parameters

try:
    import pplog as logging
except ImportError:
    import logging
std_logger = logging.getLogger(__name__)

AUX_BUS_NAME, AUX_LINE_NAME, AUX_SWITCH_NAME =\
    "aux_bus_se", "aux_line_se", "aux_bbswitch_se"

def _add_aux_elements_for_bb_switch(net, bus_to_be_fused):
    """
    Add auxiliary elements (bus, bb switch, line) to the pandapower net to avoid
    automatic fuse of buses connected with bb switch with elements on it
    :param net: pandapower net
    :return: None
    """
    def get_bus_branch_mapping(net, bus_to_be_fused):
        bus_with_elements = set(net.load.bus).union(set(net.sgen.bus)).union(
                        set(net.shunt.bus)).union(set(net.gen.bus)).union(
                        set(net.ext_grid.bus)).union(set(net.ward.bus)).union(
                        set(net.xward.bus))
#        bus_with_pq_measurement = set(net.measurement[(net.measurement.measurement_type=='p')&(net.measurement.element_type=='bus')].element.values)
#        bus_with_elements = bus_with_elements.union(bus_with_pq_measurement)
        
        bus_ppci = pd.DataFrame(data=net._pd2ppc_lookups['bus'], columns=["bus_ppci"])
        bus_ppci['bus_with_elements'] = bus_ppci.index.isin(bus_with_elements)
        existed_bus = bus_ppci[bus_ppci.index.isin(net.bus.index)]
        bus_ppci['vn_kv'] = net.bus.loc[existed_bus.index, 'vn_kv']
        ppci_bus_with_elements = bus_ppci.groupby('bus_ppci')['bus_with_elements'].sum()
        bus_ppci.loc[:, 'elements_in_cluster'] = ppci_bus_with_elements[bus_ppci['bus_ppci'].values].values 
        bus_ppci['bus_to_be_fused'] = False
        if bus_to_be_fused is not None:
            bus_ppci.loc[bus_to_be_fused, 'bus_to_be_fused'] = True
            bus_cluster_to_be_fused_mask = bus_ppci.groupby('bus_ppci')['bus_to_be_fused'].any()
            bus_ppci.loc[bus_cluster_to_be_fused_mask[bus_ppci['bus_ppci'].values].values, 'bus_to_be_fused'] = True    
        return bus_ppci

    # find the buses which was fused together in the pp2ppc conversion with elements on them
    # the first one will be skipped
    rundcpp(net)
    bus_ppci_mapping = get_bus_branch_mapping(net, bus_to_be_fused)
    bus_to_be_handled = bus_ppci_mapping[(bus_ppci_mapping ['elements_in_cluster']>=2)&\
                                          bus_ppci_mapping ['bus_with_elements']&\
                                          (~bus_ppci_mapping ['bus_to_be_fused'])]
    bus_to_be_handled = bus_to_be_handled[bus_to_be_handled['bus_ppci'].duplicated(keep='first')]

    # create auxiliary buses for the buses need to be handled
    aux_bus_index = create_buses(net, bus_to_be_handled.shape[0], bus_to_be_handled.vn_kv.values, 
                                 name=AUX_BUS_NAME)
    bus_aux_mapping = pd.Series(aux_bus_index, index=bus_to_be_handled.index.values)

    # create auxiliary switched and disable original switches connected to the related buses
    net.switch.loc[:, 'original_closed'] = net.switch.loc[:, 'closed']
    switch_to_be_replaced_sel = ((net.switch.et == 'b') &
                                 (net.switch.element.isin(bus_to_be_handled.index) | 
                                  net.switch.bus.isin(bus_to_be_handled.index)))
    net.switch.loc[switch_to_be_replaced_sel, 'closed'] = False

    # create aux switches with selecting the existed switches
    aux_switch = net.switch.loc[switch_to_be_replaced_sel, ['bus', 'closed', 'element', 
                                                            'et', 'name', 'original_closed', 'z_ohm']]
    aux_switch.loc[:,'name'] = AUX_SWITCH_NAME
    
    # replace the original bus with the correspondent auxiliary bus
    bus_to_be_replaced = aux_switch.loc[aux_switch.bus.isin(bus_to_be_handled.index), 'bus']
    element_to_be_replaced = aux_switch.loc[aux_switch.element.isin(bus_to_be_handled.index), 'element']
    aux_switch.loc[bus_to_be_replaced.index, 'bus'] =\
        bus_aux_mapping[bus_to_be_replaced].values.astype(int)
    aux_switch.loc[element_to_be_replaced.index, 'element'] =\
        bus_aux_mapping[element_to_be_replaced].values.astype(int)
    aux_switch['closed'] = aux_switch['original_closed']

    net.switch = pd.concat([net.switch, aux_switch], ignore_index=True, sort=False)

    # create auxiliary lines as small impedance
    for bus_ori, bus_aux in bus_aux_mapping.items():
        create_line_from_parameters(net, bus_ori, bus_aux, length_km=1, name=AUX_LINE_NAME,
                                    r_ohm_per_km=0.15, x_ohm_per_km=0.2, c_nf_per_km=0, max_i_ka=1)


def _drop_aux_elements_for_bb_switch(net):
    """
    Remove auxiliary elements (bus, bb switch, line) added by
    _add_aux_elements_for_bb_switch function
    :param net: pandapower net
    :return: None
    """
    # Remove auxiliary switches and restore switch status
    net.switch = net.switch[net.switch.name!=AUX_SWITCH_NAME]
    if 'original_closed' in net.switch.columns:
        net.switch.loc[:, 'closed'] = net.switch.loc[:, 'original_closed']
        net.switch.drop('original_closed', axis=1, inplace=True)
    
    # Remove auxiliary buses, lines in net and result
    for element, name in (("bus", AUX_BUS_NAME), ("line", AUX_LINE_NAME)):
        auxiliary = net[element].index[net[element].name == name]
        net[element] = net[element].drop(auxiliary)
        for key in net:
            if key.startswith("res_" + element):
                net[key] = net[key].drop(net[key].index.intersection(auxiliary))



def _init_ppc(net, v_start, delta_start, calculate_voltage_angles):
    # select elements in service and convert pandapower ppc to ppc
    net._options = {}
    _add_ppc_options(net, check_connectivity=False, init_vm_pu=v_start, init_va_degree=delta_start,
                     trafo_model="pi", mode="pf", enforce_q_lims=False,
                     calculate_voltage_angles=calculate_voltage_angles, switch_rx_ratio=2,
                     recycle=dict(_is_elements=False, ppc=False, Ybus=False))
    net["_is_elements"] = _select_is_elements_numba(net)
    _add_auxiliary_elements(net)
    ppc, ppci = _pd2ppc(net)

    # do dc power flow for phase shifting transformers
    if np.any(net.trafo.shift_degree):
        vm_backup = ppci["bus"][:, 7].copy()
        ppci["bus"][:, [2, 3]] = 0.
        ppci = _run_dc_pf(ppci)
        ppci["bus"][:, 7] = vm_backup

    return ppc, ppci


def _add_bus_power_meters(bus_append, meters, positions, sizes, fields):
    """Combine independent readings in pu, retaining the data for individual bus results."""
    value, deviation, index = fields
    repeated = pd.Index(positions).duplicated(keep=False)
    single = (sizes[positions] == 1) & ~repeated
    unique = meters.iloc[np.flatnonzero(single)]
    bus_append[positions[single], value] = unique.value.values
    bus_append[positions[single], deviation] = unique.std_dev.values
    bus_append[positions[single], index] = unique.index.values

    by_position = {}
    grouped = meters.iloc[np.flatnonzero(~single)]
    for position, readings in grouped.groupby(positions[~single]):
        observations = {}
        for bus, devices in readings.groupby("element"):
            weights = 1. / devices.std_dev.values**2
            observations[bus] = (np.average(devices.value.values, weights=weights), 1. / weights.sum())
        by_position[position] = observations
        # A meter at only part of an ideal node cannot measure the node's total.
        if len(observations) == sizes[position]:
            bus_append[position, value] = sum(mean for mean, variance in observations.values())
            bus_append[position, deviation] = np.sqrt(sum(var for mean, var in observations.values()))
            # An aggregate residual does not identify the faulty device.
    return by_position


def _add_measurements_to_ppc(net, ppci, zero_injection):
    """
    Add pandapower measurements to the ppci structure by adding new columns
    :param net: pandapower net
    :param ppci: generated ppci
    :return: ppc with added columns
    """
    meas = net.measurement.copy()
    powers = meas.measurement_type.isin(["p", "q"])
    meas.loc[powers, ["value", "std_dev"]] = (
        meas.loc[powers, ["value", "std_dev"]] / ppci["baseMVA"])

    map_bus = net["_pd2ppc_lookups"]["bus"]
    active_buses = net.bus.index[net.bus.in_service.values]
    active_positions = map_bus[active_buses.values]
    active = (active_positions >= 0) & (active_positions < len(ppci["bus"]))
    active_buses, active_positions = active_buses[active], active_positions[active]
    sizes = np.bincount(active_positions, minlength=len(ppci["bus"]))
    multiple = sizes[active_positions] > 1
    fused_buses = pd.Series(active_buses[multiple].values, index=active_positions[multiple])
    ppci["internal"]["fused_buses"] = {pos: group.values for pos, group in
                                        fused_buses.groupby(level=0)}
    meas_bus = meas[(meas.element_type == "bus") & meas.element.isin(active_buses)]

    # set measurements for ppc format
    # add 9 columns to ppc[bus] for Vm, Vm std dev, P, P std dev, Q, Q std dev,
    # pandapower measurement indices V, P, Q
    bus_append = np.full((ppci["bus"].shape[0], bus_cols_se), np.nan, dtype=ppci["bus"].dtype)
    
    v_measurements = meas_bus[(meas_bus.measurement_type == "v")]
    if len(v_measurements):
        bus_positions = map_bus[v_measurements.element.values.astype(int)]
        bus_append[bus_positions, VM] = v_measurements.value.values
        bus_append[bus_positions, VM_STD] = v_measurements.std_dev.values
        bus_append[bus_positions, VM_IDX] = v_measurements.index.values

    injection_meters = {}
    for kind, fields in (("p", (P, P_STD, P_IDX)), ("q", (Q, Q_STD, Q_IDX))):
        meters = meas_bus[meas_bus.measurement_type == kind]
        positions = map_bus[meters.element.values.astype(int)]
        injection_meters[kind] = _add_bus_power_meters(bus_append, meters, positions, sizes, fields)
    ppci["internal"]["injection_meters"] = injection_meters

    #add zero injection measurement and labels defined in parameter zero_injection
    bus_append = _add_zero_injection(net, ppci, bus_append, zero_injection)
    # add virtual measurements for artificial buses, which were created because
    # of an open line switch. p/q are 0. and std dev is 1. (small value)
    new_in_line_buses = np.setdiff1d(np.arange(ppci["bus"].shape[0]), map_bus[map_bus >= 0])
    bus_append[new_in_line_buses, 2] = 0.
    bus_append[new_in_line_buses, 3] = 1. / ppci["baseMVA"]
    bus_append[new_in_line_buses, 4] = 0.
    bus_append[new_in_line_buses, 5] = 1. / ppci["baseMVA"]

    # add 15 columns to mpc[branch] for Im_from, Im_from std dev, Im_to, Im_to std dev,
    # P_from, P_from std dev, P_to, P_to std dev, Q_from, Q_from std dev,  Q_to, Q_to std dev,
    # pandapower measurement index I, P, Q
    branch_append = np.full((ppci["branch"].shape[0], branch_cols_se),
                            np.nan, dtype=ppci["branch"].dtype)

    # Convert external branch positions to rows of the in-service solver matrix.
    # Each three-winding transformer contributes three consecutive winding blocks.
    in_service = ppci["internal"]["branch_is"]
    internal_row = np.cumsum(in_service) - 1
    terminals = {"line": (("from", 0, True), ("to", 0, False)),
                 "trafo": (("hv", 0, True), ("lv", 0, False)),
                 "trafo3w": (("hv", 0, True), ("mv", 1, False), ("lv", 2, False))}
    columns = {"i": ((IM_FROM, IM_FROM_STD, IM_FROM_IDX), (IM_TO, IM_TO_STD, IM_TO_IDX)),
               "p": ((P_FROM, P_FROM_STD, P_FROM_IDX), (P_TO, P_TO_STD, P_TO_IDX)),
               "q": ((Q_FROM, Q_FROM_STD, Q_FROM_IDX), (Q_TO, Q_TO_STD, Q_TO_IDX))}
    for meter in meas[meas.element_type.isin(terminals.keys())].itertuples():
        kind, et = meter.measurement_type, meter.element_type
        table = net[et]
        if kind not in columns or meter.element not in table.index:
            continue
        start = net["_pd2ppc_lookups"]["branch"][et][0]
        for name, block, from_end in terminals[et]:
            bus = table.at[meter.element, name + "_bus"]
            if meter.side != name and meter.side != bus:
                continue
            external = start + block * len(table) + table.index.get_loc(meter.element)
            if in_service[external]:
                factor = np.sqrt(3.) * net.bus.at[bus, "vn_kv"] / ppci["baseMVA"] if kind == "i" else 1.
                fields = columns[kind][0 if from_end else 1]
                branch_append[internal_row[external], list(fields)] = (
                    meter.value * factor, meter.std_dev * factor, meter.Index)
            break

    ppci["bus"] = np.hstack((ppci["bus"], bus_append))
    ppci["branch"] = np.hstack((ppci["branch"], branch_append))
    return ppci


def _add_zero_injection(net, ppci, bus_append, zero_injection): 
    """
    Add zero injection labels to the ppci structure and add virtual measurements to those buses
    :param net: pandapower net
    :param ppci: generated ppci
    :param bus_append: added columns to the ppci bus with zero injection label
    :param zero_injection: parameter to control which bus to be identified as zero injection
    :return bus_append: added columns
    """   
    bus_append[:, ZERO_INJ_FLAG] = False   
    if zero_injection is not None:
        # identify aux bus to zero injection
        if net._pd2ppc_lookups['aux']:
            aux_bus_lookup = np.concatenate([v for k,v in net._pd2ppc_lookups['aux'].items() if k != 'xward'])
            aux_bus = net._pd2ppc_lookups['bus'][aux_bus_lookup]
            bus_append[aux_bus, ZERO_INJ_FLAG] = True

        if isinstance(zero_injection, str):
            if zero_injection == 'auto':
                # identify bus without elements and pq measurements as zero injection
                zero_inj_bus_mask = (ppci["bus"][:, 1] == 1) & (ppci["bus"][:, 2:6]==0).all(axis=1) &\
                    np.isnan(bus_append[:, P:(Q_STD+1)]).all(axis=1)
                bus_append[zero_inj_bus_mask, ZERO_INJ_FLAG] = True
            elif zero_injection != "aux_bus":
                raise UserWarning("zero injection parameter is not correctly initialized")
        elif hasattr(zero_injection, '__iter__'):
            zero_inj_bus = net._pd2ppc_lookups['bus'][zero_injection]
            bus_append[zero_inj_bus, ZERO_INJ_FLAG] = True

        zero_inj_bus = np.argwhere(bus_append[:, ZERO_INJ_FLAG]).ravel()
        bus_append[zero_inj_bus, P] = 0
        bus_append[zero_inj_bus, P_STD] = 1. / ppci["baseMVA"]
        bus_append[zero_inj_bus, Q] = 0
        bus_append[zero_inj_bus, Q_STD] = 1. / ppci["baseMVA"]
    return bus_append


def _build_measurement_vectors(ppci):
    """
    Building measurement vector z, pandapower to ppci measurement mapping and covariance matrix R
    :param ppci: generated ppci which contains the measurement columns
    :param branch_cols: number of columns in original ppci["branch"] without measurements
    :param bus_cols: number of columns in original ppci["bus"] without measurements
    :return: both created vectors
    """
    p_bus_not_nan = ~np.isnan(ppci["bus"][:, bus_cols + P])
    p_line_f_not_nan = ~np.isnan(ppci["branch"][:, branch_cols + P_FROM])
    p_line_t_not_nan = ~np.isnan(ppci["branch"][:, branch_cols + P_TO])
    q_bus_not_nan = ~np.isnan(ppci["bus"][:, bus_cols + Q])
    q_line_f_not_nan = ~np.isnan(ppci["branch"][:, branch_cols + Q_FROM])
    q_line_t_not_nan = ~np.isnan(ppci["branch"][:, branch_cols + Q_TO])
    v_bus_not_nan = ~np.isnan(ppci["bus"][:, bus_cols + VM])
    i_line_f_not_nan = ~np.isnan(ppci["branch"][:, branch_cols + IM_FROM])
    i_line_t_not_nan = ~np.isnan(ppci["branch"][:, branch_cols + IM_TO])
    # piece together our measurement vector z
    z = np.concatenate((ppci["bus"][p_bus_not_nan, bus_cols + P],
                        ppci["branch"][p_line_f_not_nan, branch_cols + P_FROM],
                        ppci["branch"][p_line_t_not_nan, branch_cols + P_TO],
                        ppci["bus"][q_bus_not_nan, bus_cols + Q],
                        ppci["branch"][q_line_f_not_nan, branch_cols + Q_FROM],
                        ppci["branch"][q_line_t_not_nan, branch_cols + Q_TO],
                        ppci["bus"][v_bus_not_nan, bus_cols + VM],
                        ppci["branch"][i_line_f_not_nan, branch_cols + IM_FROM],
                        ppci["branch"][i_line_t_not_nan, branch_cols + IM_TO]
                        )).real.astype(np.float64)
    # conserve the pandapower indices of measurements in the ppci order
    pp_meas_indices = np.concatenate((ppci["bus"][p_bus_not_nan, bus_cols + P_IDX],
                                      ppci["branch"][p_line_f_not_nan, branch_cols + P_FROM_IDX],
                                      ppci["branch"][p_line_t_not_nan, branch_cols + P_TO_IDX],
                                      ppci["bus"][q_bus_not_nan, bus_cols + Q_IDX],
                                      ppci["branch"][q_line_f_not_nan, branch_cols + Q_FROM_IDX],
                                      ppci["branch"][q_line_t_not_nan, branch_cols + Q_TO_IDX],
                                      ppci["bus"][v_bus_not_nan, bus_cols + VM_IDX],
                                      ppci["branch"][i_line_f_not_nan, branch_cols + IM_FROM_IDX],
                                      ppci["branch"][i_line_t_not_nan, branch_cols + IM_TO_IDX]
                                      )).real
    missing = ~np.isfinite(pp_meas_indices)
    pp_meas_indices = np.ma.array(np.where(missing, 0, pp_meas_indices).astype(int), mask=missing)
    # Covariance matrix R
    r_cov = np.concatenate((ppci["bus"][p_bus_not_nan, bus_cols + P_STD],
                            ppci["branch"][p_line_f_not_nan, branch_cols + P_FROM_STD],
                            ppci["branch"][p_line_t_not_nan, branch_cols + P_TO_STD],
                            ppci["bus"][q_bus_not_nan, bus_cols + Q_STD],
                            ppci["branch"][q_line_f_not_nan, branch_cols + Q_FROM_STD],
                            ppci["branch"][q_line_t_not_nan, branch_cols + Q_TO_STD],
                            ppci["bus"][v_bus_not_nan, bus_cols + VM_STD],
                            ppci["branch"][i_line_f_not_nan, branch_cols + IM_FROM_STD],
                            ppci["branch"][i_line_t_not_nan, branch_cols + IM_TO_STD]
                            )).real.astype(np.float64)
    return z, pp_meas_indices, r_cov
