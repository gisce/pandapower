# -*- coding: utf-8 -*-

# Copyright (c) 2016-2019 by University of Kassel and Fraunhofer Institute for Energy Economics
# and Energy System Technology (IEE), Kassel. All rights reserved.

import pandas as pd
import numpy as np
import copy
import six
from packaging import version
from pandapower.create import create_empty_network, create_poly_cost
from pandapower.results import reset_results
from pandapower._version import FORMAT_VERSION

def _uses_legacy_units(net):
    if "sn_kva" in net:
        return True
    # Partial column-oriented exports may contain only a shunt or a transformer.
    # Core loss pfe_kw is also used in modern networks and is not a discriminator.
    signatures = (("load", "p_kw"), ("sgen", "p_kw"), ("gen", "p_kw"),
                  ("storage", "p_kw"), ("shunt", "q_kvar"), ("ward", "ps_kw"),
                  ("xward", "ps_kw"), ("dcline", "p_kw"), ("trafo", "sn_kva"),
                  ("trafo3w", "sn_hv_kva"), ("impedance", "sn_kva"))
    return any(column in net.get(table, {}) for table, column in signatures)


def convert_format(net):
    """
    Converts old nets to new format to ensure consistency. The converted net is returned.
    """
    stored_version = net.get("version")
    if stored_version is None:
        # Some GISCE exports omit the version but retain the original column
        # names. Determine the unit system before filling missing tables.
        legacy_units = _uses_legacy_units(net)
    else:
        revision = version.parse(six.text_type(stored_version))
        if revision > version.parse(FORMAT_VERSION):
            return net
        legacy_units = revision < version.parse("2")

    if legacy_units and len(net.get("piecewise_linear_cost", [])):
        raise NotImplementedError("Legacy piecewise-linear costs need manual conversion")
    migrated_costs = _legacy_costs(net, legacy_units)
    _add_nominal_power(net)
    _add_missing_tables(net)
    _rename_columns(net)
    _add_missing_columns(net)
    for (element_type, element), coefficients in sorted(migrated_costs.items()):
        create_poly_cost(net, element, element_type, **coefficients)
    for element_type in ("gen", "sgen", "ext_grid"):
        table = net[element_type]
        for column in ("cost_per_kw", "cost_per_kvar"):
            if column in table:
                del table[column]
    if legacy_units:
        _convert_to_generation_system(net)
        net.pop("polynomial_cost", None)
        net.pop("piecewise_linear_cost", None)
        _convert_to_mw(net)
        _update_trafo_parameter_names(net)
        reset_results(net)
    _set_data_type_of_columns(net)
    net.version = FORMAT_VERSION
    return net


def _convert_to_generation_system(net):
    for element, column in (("sgen", "p_kw"), ("sgen", "q_kvar"), ("gen", "p_kw")):
        if column in net[element]:
            net[element][column] *= -1
    for element in ["gen", "sgen", "ext_grid"]:
        for suffix in ["p_kw", "q_kvar"]:
            constraints = {}
            if "min_%s" % suffix in net[element]:
                constraints["max_%s" % suffix] = net[element]["min_%s" % suffix] * -1
                del net[element]["min_%s" % suffix]
            if "max_%s" % suffix in net[element]:
                constraints["min_%s" % suffix] = net[element]["max_%s" % suffix] * -1
                del net[element]["max_%s" % suffix]
            for column, values in constraints.items():
                net[element][column] = values
    pq_measurements = net.measurement[net.measurement.measurement_type.isin(["p", "q"])].index
    net.measurement.loc[pq_measurements, ["value", "std_dev"]] *= 1e-3
        
def _legacy_costs(net, legacy_units):
    costs = {}
    for et in ("gen", "sgen", "ext_grid"):
        table = net.get(et)
        if table is None:
            continue
        for old, new in (("cost_per_kw", "cp1_eur_per_mw"), ("cost_per_kvar", "cq1_eur_per_mvar")):
            if old in table:
                for element, value in table[old].dropna().items():
                    entry = costs.setdefault((et, element), {"cp1_eur_per_mw": 0.})
                    entry[new] = value * 1e3
    if legacy_units and "polynomial_cost" in net:
        for cost in net.polynomial_cost.itertuples():
            et, kind = cost.element_type, cost.type
            coefficients = np.asarray(cost.c, dtype=float).ravel()
            if kind not in ("p", "q") or not 1 <= len(coefficients) <= 3:
                raise ValueError("Unsupported legacy polynomial cost for %s %s" % (et, cost.element))
            # Match the solver-coordinate objective in v1.6.1 make_objective.
            # kW/kvar coefficients change by 1000 ** degree on MW/MVAr bases.
            if kind == "p":
                sign = 1 if et in ("load", "storage", "dcline") else -1
                names = ("cp0_eur", "cp1_eur_per_mw", "cp2_eur_per_mw2")
            else:
                sign = -1 if et in ("dcline", "storage") else 1
                names = ("cq0_eur", "cq1_eur_per_mvar", "cq2_eur_per_mvar2")
            entry = costs.setdefault((et, cost.element), {"cp1_eur_per_mw": 0.})
            for degree, value in enumerate(coefficients[::-1]):
                entry[names[degree]] = sign * value * 1000. ** degree
    return costs


def _add_nominal_power(net):
    if "sn_kva" not in net and "sn_mva" not in net:
        net.sn_kva = 1e3
    if "sn_kva" in net.keys():
        net.sn_mva = net.pop("sn_kva") * 1e-3

def _add_missing_tables(net):
    net_new = create_empty_network()
    for key in net_new.keys():
        if key.startswith("_empty_res"):
            net[key] = net_new[key]
        elif key not in net.keys():
            net[key] = net_new[key]
    
    
def _rename_columns(net):
    net.line.rename(columns={'imax_ka': 'max_i_ka'}, inplace=True)
    for typ, data in net.std_types["line"].items():
        if "imax_ka" in data:
            net.std_types["line"][typ]["max_i_ka"] = net.std_types["line"][typ].pop("imax_ka")
    _update_trafo_parameter_names(net)
    # initialize measurement dataframe
    if "measurement" in net and "type" in net.measurement:
        if net.measurement.empty:
            net["measurement"] = create_empty_network()["measurement"]
        else:
            net.measurement["side"] = None
            bus_measurements = net.measurement.element_type == "bus"
            net.measurement.loc[bus_measurements, "element"] = net.measurement.loc[
                    bus_measurements, "bus"].values
            net.measurement.loc[~bus_measurements, "side"] = net.measurement.loc[
                    ~bus_measurements, "bus"].values
            net.measurement.rename(columns={'type': 'measurement_type'}, inplace=True)
            net.measurement.drop(["bus"], axis=1, inplace=True)
    if "options" in net:
        if "recycle" in net["options"]:
            if "_is_elements" not in net["options"]["recycle"]:
                net["options"]["recycle"]["_is_elements"] = copy.deepcopy(
                    net["options"]["recycle"]["is_elems"])
                net["options"]["recycle"].pop("is_elems", None)
            
def _add_missing_columns(net):
    for element in ["trafo", "line"]:
        if "df" not in net[element]:
            net[element]["df"] = 1.0
    if "coords" not in net.bus_geodata:
        net.bus_geodata["coords"] = None        
    if not "tap_at_star_point" in net.trafo3w:
        net.trafo3w["tap_at_star_point"] = False
    if not "tap_step_degree" in net.trafo3w:
        net.trafo3w["tap_step_degree"] = 0
    for column in ("const_z_percent", "const_i_percent"):
        if column not in net.load:
            net.load[column] = 0.

    if "vn_kv" not in net["shunt"]:
        net.shunt["vn_kv"] = net.bus.vn_kv.loc[net.shunt.bus.values].values
    if "step" not in net["shunt"]:
        net.shunt["step"] = 1
    if "max_step" not in net["shunt"]:
        net.shunt["max_step"] = 1
    if "std_type" not in net.trafo3w:
        net.trafo3w["std_type"] = None

    if "current_source" not in net.sgen:
        net.sgen["current_source"] = net.sgen["type"].apply(
            func=lambda x: False if x == "motor" else True)

    if "g_us_per_km" not in net.line:
        net.line["g_us_per_km"] = 0.
        
    if "slack" not in net.gen:
        net.gen["slack"] = False

    if "tap_phase_shifter" not in net.trafo and "tp_phase_shifter" not in net.trafo:
        net.trafo["tap_phase_shifter"] = False

    # unsymmetric impedance
    if "r_pu" in net.impedance:
        net.impedance["rft_pu"] = net.impedance["rtf_pu"] = net.impedance["r_pu"]
        net.impedance["xft_pu"] = net.impedance["xtf_pu"] = net.impedance["x_pu"]

    # Update the switch table with 'z_ohm'
    if 'z_ohm' not in net.switch:
        net.switch['z_ohm'] = 0

    if "name" not in net.measurement:
        net.measurement.insert(0, "name", None)
        
def _update_trafo_type_parameter_names(net):
    for element in ('trafo', 'trafo3w'):
        for type in net.std_types[element].keys():
            keys = {col: _update_column(col) for col in net.std_types[element][type].keys() if
                            col.startswith("tp") or col.startswith("vsc")}
            for old_key, new_key in keys.items():
                net.std_types[element][type][new_key] = net.std_types[element][type].pop(old_key)


def _update_trafo_parameter_names(net):
    for element in ["trafo", "trafo3w"]:
        replace_cols = {col: _update_column(col) for col in net[element].columns if
                        col.startswith("tp") or col.startswith("vsc")}
        net[element].rename(columns=replace_cols, inplace=True)
    _update_trafo_type_parameter_names(net)

def _update_column(column):
    column = column.replace("tp_", "tap_")
    column = column.replace("_st_", "_step_")
    column = column.replace("_mid", "_neutral")
    column = column.replace("vsc", "vk")
    return column


def _set_data_type_of_columns(net):
    new_net = create_empty_network()
    for key, item in net.items():
        if isinstance(item, pd.DataFrame):
            for col in item.columns:
                if key in new_net and col in new_net[key].columns:
                    if set(item.columns) == set(new_net[key]):
                        if version.parse(pd.__version__) < version.parse("0.21"):
                            net[key] = net[key].reindex_axis(new_net[key].columns, axis=1)
                        else:
                            net[key] = net[key].reindex(new_net[key].columns, axis=1)
                    if version.parse(pd.__version__) < version.parse("0.20.0"):
                        net[key][col] = net[key][col].astype(new_net[key][col].dtype,
                                                             raise_on_error=False)
                    else:
                        net[key][col] = net[key][col].astype(new_net[key][col].dtype,
                                                             errors="ignore")

def _convert_to_mw(net):
    replace = [("kw", "mw"), ("kvar", "mvar"), ("kva", "mva")]
    for element, tab in net.items():
        if isinstance(tab, pd.DataFrame):
            for old, new in replace:
                diff = {column: column.replace(old, new) for column in tab.columns if old in column
                        and column != "pfe_kw"}
                tab.rename(columns=diff, inplace=True)
                if len(tab) == 0:
                    continue
                for old, new in diff.items():
                    tab[new] *= 1e-3

    for element, std_types in net.std_types.items():
        for std_type, parameters in std_types.items():
            for parameter, value in list(parameters.items()):
                for old, new in replace:
                    if old in parameter and parameter != "pfe_kw":
                        parameters[parameter.replace(old, new)] = value*1e-3
                        del parameters[parameter]