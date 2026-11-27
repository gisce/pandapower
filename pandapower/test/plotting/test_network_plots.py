from io import BytesIO

import matplotlib.pyplot as plt
import numpy as np
import pytest

import pandapower as pp
import pandapower.networks as nw
import pandapower.plotting as plot


def test_distribution_drawing():
    net = nw.simple_four_bus_system()
    pp.create_switch(net, net.line.from_bus.at[0], 0, et="l", closed=True)
    ax = plot.simple_plot(net, plot_loads=True, plot_sgens=True,
                          plot_line_switches=True, show_plot=False)
    try:
        bus_collection = ax.collections[0]
        np.testing.assert_array_equal(bus_collection.bus_indices, net.bus.index)
        assert len(bus_collection.get_paths()) == len(net.bus)
        image = BytesIO()
        ax.figure.savefig(image, format="png")
        assert image.getvalue().startswith(b"\x89PNG\r\n\x1a\n")
    finally:
        plt.close(ax.figure)


def test_voltage_profile_and_loading():
    net = nw.simple_four_bus_system()
    with pytest.raises(ValueError):
        plot.voltage_profile_to_bus_geodata(net)
    pp.runpp(net, numba=False)
    profile = plot.voltage_profile_to_bus_geodata(net)
    np.testing.assert_allclose(profile.y.values, net.res_bus.vm_pu.values)
    np.testing.assert_allclose(profile.x.values, [0., 0., .5, 1.])
    fig, (upper, lower) = plt.subplots(2)
    try:
        plot.plot_voltage_profile(net, ax=upper)
        assert len(upper.lines) == len(net.line) + len(net.trafo)
        plot.plot_loading(net, ax=lower)
        assert any(np.allclose(line.get_ydata(), np.median(net.res_line.loading_percent))
                   for line in lower.lines if len(line.get_ydata()) == 2)
    finally:
        plt.close(fig)
