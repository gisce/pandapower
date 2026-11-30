from pandapower.plotting.collections import *
from pandapower.plotting.colormaps import *
from pandapower.plotting.generic_geodata import *
from pandapower.plotting.powerflow_results import *
from pandapower.plotting.simple_plot import *
from pandapower.plotting.plotly import *
from pandapower.plotting.geo import *
from pandapower.plotting.to_html import to_html

from matplotlib.backend_bases import GraphicsContextBase, RendererBase

class GC(GraphicsContextBase):
    def __init__(self):
        super(GC, self).__init__()
        self._capstyle = 'round'

def custom_new_gc(self):
    return GC()

RendererBase.new_gc = custom_new_gc
