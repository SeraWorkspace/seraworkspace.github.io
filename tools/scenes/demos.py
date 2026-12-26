from typing import Any, ClassVar

import seraplot as sp

from . import samples
from .scene import Frame, Page, register
from .style import house, keep_inside
from .theme import Theme

DEMOS = "demos"


@register
class FirstChart(Page):
    name: ClassVar[str] = "revenue-by-quarter"
    group: ClassVar[str] = DEMOS
    family: ClassVar[str] = "bar"
    title: ClassVar[str] = "chart.html"
    docs: ClassVar[str] = "charts/2d/bar.html"
    alt: ClassVar[str] = "Live SeraPlot bar chart of revenue by quarter, with tooltips"
    code: ClassVar[str] = 'sp.bar("Revenue by quarter", labels=quarters, values=revenue)'
    frame: ClassVar[Frame] = Frame(width=900, height=480, output=900)

    def build(self, theme: Theme, frame: Frame) -> Any:
        return sp.bar(
            "Revenue by quarter",
            labels=["Q1", "Q2", "Q3", "Q4"],
            values=[24, 38, 17, 42],
        )


@register
class Explore(Page):
    name: ClassVar[str] = "explore-a-trace"
    group: ClassVar[str] = DEMOS
    family: ClassVar[str] = "line"
    title: ClassVar[str] = "Hover, zoom and pan"
    docs: ClassVar[str] = "config/hover.html"
    alt: ClassVar[str] = "Live SeraPlot line chart with a crosshair, wheel zoom and drag to pan"
    code: ClassVar[str] = "chart.crosshair().zoom()"
    frame: ClassVar[Frame] = Frame(width=900, height=460, output=900)

    def build(self, theme: Theme, frame: Frame) -> Any:
        labels, values = samples.sensor_trace()
        chart = sp.line(
            "Sensor reading",
            x_labels=list(labels),
            values=list(values),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme, colors=[theme.palette[0]], title=True).crosshair().zoom()


@register
class Lineage(Page):
    name: ClassVar[str] = "follow-a-flow"
    group: ClassVar[str] = DEMOS
    family: ClassVar[str] = "sankey"
    title: ClassVar[str] = "Linked highlight"
    docs: ClassVar[str] = "charts/2d/sankey.html"
    alt: ClassVar[str] = (
        "Live SeraPlot sankey diagram where hovering a node highlights its whole flow"
    )
    code: ClassVar[str] = "chart.hover_family()"
    frame: ClassVar[Frame] = Frame(width=900, height=460, output=900)

    def build(self, theme: Theme, frame: Frame) -> Any:
        flows = samples.funnel_flows()
        chart = sp.sankey(
            "Sign-up funnel",
            labels=list(flows.labels),
            edges_i=list(flows.sources),
            edges_j=list(flows.targets),
            edges_w=list(flows.weights),
            width=frame.width,
            height=frame.height,
        )
        styled = house(chart, theme, title=True)

        return styled.inject_css(keep_inside(styled.html, frame.width)).hover_family()
