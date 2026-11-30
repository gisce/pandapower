# -*- coding: utf-8 -*-

# Copyright (c) 2016-2019 by University of Kassel and Fraunhofer Institute for Energy Economics
# and Energy System Technology (IEE), Kassel. All rights reserved.



import numpy as np

from pandapower.results import reset_results

    
def _copy_power_flow_results(net):
    """
    copy old power flow results (if they exist) into res_*_power_flow tables for backup
    :param net: pandapower grid
    :return:
    """
    elements_to_init = ["bus", "ext_grid", "line", "load", "sgen", "trafo", "trafo3w",
                        "shunt", "impedance", "gen", "ward", "xward", "dcline"]
    for element in elements_to_init:
        res_name = "res_" + element
        res_name_pf = res_name + "_power_flow"
        if res_name in net:
            net[res_name_pf] = (net[res_name]).copy()
    reset_results(net)


def _rename_results(net):
    """
    write result tables to result tables for estimation (e.g., res_bus -> res_bus_est)
    reset backed up result tables (e.g., res_bus_power_flow -> res_bus)
    :param net: pandapower grid
    :return:
    """
    elements_to_init = ["bus", "ext_grid", "line", "load", "sgen", "trafo", "trafo3w",
                        "shunt", "impedance", "gen", "ward", "xward", "dcline"]
    # rename res_* tables to res_*_est and then res_*_power_flow to res_*
    for element in elements_to_init:
        res_name = "res_" + element
        res_name_pf = res_name + "_power_flow"
        res_name_est = res_name + "_est"
        net[res_name_est] = net[res_name]
        if res_name_pf in net:
            net[res_name] = net[res_name_pf]
        else:
            del net[res_name]

def _allocate_fused_injections(net, ppci):
    """Recover individual injections from the solved total and independent meters."""
    for position, buses in ppci["internal"]["fused_buses"].items():
        for kind, column in (("p", "p_mw"), ("q", "q_mvar")):
            total = net.res_bus_est.at[buses[0], column]
            meters = ppci["internal"]["injection_meters"][kind].get(position, {})
            measured = [bus for bus in buses if bus in meters]
            missing = [bus for bus in buses if bus not in meters]
            # Measurements use the injection convention. Results use consumption.
            values = np.array([-ppci["baseMVA"] * meters[bus][0] for bus in measured])
            remainder = total - values.sum()
            if missing:
                net.res_bus_est.loc[missing, column] = remainder if len(missing) == 1 else np.nan
            else:
                variances = np.array([meters[bus][1] for bus in measured])
                values += remainder * variances / variances.sum()
            if measured:
                net.res_bus_est.loc[measured, column] = values
