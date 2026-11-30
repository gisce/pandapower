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


@pytest.mark.parametrize("bar,ends,expected", [
    ([(0, 0), (4, 2)], [(2, 1), (8, 9)], (2, 1)),
    (np.array([[2, 4], [2, 0]]), [(2, 8), (2, 1)], (2, 1)),
    ([(5, 2), (2, 2)], [(0, 2), (9, 2)], None),
    ([(0, 0), (0, 0), (1, 1)], [(0, 0), (9, 2)], (0, 0)),
    (None, [(0, 2), (5, 3)], (5, 3)),
])
def test_line_terminal_on_busbar(bar, ends, expected):
    net = pp.create_empty_network()
    bus = pp.create_bus(net, 20, geodata=(5, 3))
    net.bus_geodata.at[bus, "coords"] = bar
    assert plot.onBusbar(net, bus, ends) == expected


def test_busbar_colours_and_switch_at_the_connected_terminal():
    net = pp.create_empty_network()
    start = pp.create_bus(net, 20., geodata=(0., 0.))
    end = pp.create_bus(net, 20., geodata=(10., 2.))
    net.bus_geodata.at[start, "coords"] = [(0., -3.), (0., 3.)]
    line = pp.create_line_from_parameters(net, start, end, 1., .1, .3, 0., .4,
                                          geodata=[(0., 2.), (5., 2.), (10., 2.)])
    pp.create_switch(net, start, line, et="l", closed=False)
    patches = plot.create_line_switch_collection(net, size=.2, distance_to_bus=1.,
                                                  use_line_geodata=True)
    vertices = patches.get_paths()[0].vertices
    np.testing.assert_allclose((vertices.min(axis=0) + vertices.max(axis=0)) / 2., [1., 2.])
    bars = plot.create_busbar_collection(net, cmap=plt.get_cmap("viridis"), z=[.98])
    np.testing.assert_allclose(bars.get_segments()[0], [[0, -3], [0, 3]])
    np.testing.assert_allclose(bars.get_array(), [.98])
