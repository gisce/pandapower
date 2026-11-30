"""Validate the plotted network in the standalone HTML produced by Plotly."""
import io
import json
import re
import webbrowser

import numpy as np
import pytest

import pandapower as pp
import pandapower.networks as nw
from pandapower.plotting.plotly import pf_res_plotly, simple_plotly, vlevel_plotly
from pandapower.plotting.plotly.traces import get_line_neutral


def test_curve_hover_position():
    assert get_line_neutral([(0., 0.), (0., 1.), (3., 1.)]) == [1., 1.]
    assert get_line_neutral([(1., 0.), (1., 0.)]) == [1., 0.]


@pytest.mark.parametrize("render", [simple_plotly, vlevel_plotly, pf_res_plotly])
def test_html_network(render, tmpdir, monkeypatch):
    pytest.importorskip("plotly")
    monkeypatch.chdir(str(tmpdir))
    monkeypatch.setattr(webbrowser, "open", lambda *args, **kwargs: True)
    net = nw.simple_four_bus_system()
    pp.runpp(net, numba=False)
    render(net)
    with io.open("temp-plot.html", encoding="utf-8") as html:
        content = html.read()
    # Read the figure passed to Plotly, independently of its generated DOM id.
    offset = list(re.finditer(r'Plotly\.newPlot\(\s*"[^"]+",\s*\[', content))[-1].end() - 1
    traces = json.JSONDecoder().raw_decode(content[offset:])[0]
    lines = [trace for trace in traces if trace.get("mode") == "lines"]
    assert len(lines) == len(net.line) + len(net.trafo)
    stations = [(x, y) for trace in traces if trace.get("mode") == "markers"
                for x, y in zip(trace.get("x", []), trace.get("y", []))]
    assert set(zip(net.bus_geodata.x, net.bus_geodata.y)).issubset(stations)
    if render is pf_res_plotly:
        colors = [t["marker"]["color"] for t in traces if "marker" in t and
                  isinstance(t["marker"].get("color"), list)]
        assert any(np.allclose(values, net.res_bus.vm_pu.values)
                   for values in colors if len(values) == len(net.bus))
