from typing import Any, ClassVar

import seraplot as sp

from . import samples
from .scene import Frame, Scene, Spatial, register
from .style import house, keep_inside, land, recolor, surface_only
from .theme import Theme

GALLERY = "gallery"

WIDE = Frame(width=960, height=480, output=1280)

SQUARE = Frame(width=560, height=460, output=760)

SPATIAL = Frame(width=560, height=482, output=760)

SIZED = ("title", "width", "height")


@register
class FlowMap(Scene):
    name: ClassVar[str] = "flow-map"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "flow_map"
    title: ClassVar[str] = "Flow map"
    kind: ClassVar[str] = "Map"
    docs: ClassVar[str] = "charts/map/flow-map.html"
    alt: ClassVar[str] = "Flow map of a world map with weighted arcs between twelve trade hubs"
    code: ClassVar[str] = 'sp.flow_map(variant="arc")'
    frame: ClassVar[Frame] = WIDE
    settle: ClassVar[int] = 3200

    def build(self, theme: Theme, frame: Frame) -> Any:
        flows = samples.trade_routes()
        chart = sp.flow_map(
            "Shipping lanes",
            labels=list(flows.labels),
            edges_i=list(flows.sources),
            edges_j=list(flows.targets),
            edges_w=list(flows.weights),
            variant="arc",
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme).inject_css(land(theme) + recolor(theme))


@register
class Scatter3D(Spatial):
    name: ClassVar[str] = "scatter-3d"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "scatter3d"
    title: ClassVar[str] = "Scatter 3D"
    docs: ClassVar[str] = "charts/3d/scatter3d.html"
    alt: ClassVar[str] = "3D scatter plot of three point clusters inside a rotatable box"
    code: ClassVar[str] = "sp.scatter3d()"
    frame: ClassVar[Frame] = SPATIAL

    def build(self, theme: Theme, frame: Frame) -> Any:
        xs, ys, zs, groups = samples.clusters_3d()

        return sp.scatter3d(
            "",
            x=list(xs),
            y=list(ys),
            z=list(zs),
            color_values=list(groups),
            bg_color=theme.surface,
            width=frame.width,
            height=frame.height,
        )


@register
class Streamgraph(Scene):
    name: ClassVar[str] = "streamgraph"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "stackplot"
    title: ClassVar[str] = "Streamgraph"
    docs: ClassVar[str] = "charts/2d/stackplot.html"
    alt: ClassVar[str] = "Streamgraph of five order channels flowing over thirty weeks"
    code: ClassVar[str] = 'sp.stackplot(variant="streamgraph")'
    frame: ClassVar[Frame] = Frame(width=560, height=418, output=760)

    def build(self, theme: Theme, frame: Frame) -> Any:
        weeks, series = samples.channel_streams()
        chart = sp.stackplot(
            "Orders by channel",
            x_labels=list(weeks),
            series=[list(row) for row in series],
            series_names=["Web", "App", "Store", "Partner", "Phone"],
            variant="streamgraph",
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme).legend("bottom")


@register
class Sankey(Scene):
    name: ClassVar[str] = "sankey"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "sankey"
    title: ClassVar[str] = "Sankey"
    docs: ClassVar[str] = "charts/2d/sankey.html"
    alt: ClassVar[str] = "Sankey diagram of a sign-up funnel from four channels to paid accounts"
    code: ClassVar[str] = "sp.sankey()"
    frame: ClassVar[Frame] = SQUARE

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
        styled = house(chart, theme)

        return styled.inject_css(keep_inside(styled.html, frame.width))


@register
class Dendrogram(Scene):
    name: ClassVar[str] = "dendrogram"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "dendrogram"
    title: ClassVar[str] = "Dendrogram"
    kind: ClassVar[str] = "2D"
    docs: ClassVar[str] = "charts/2d/dendrogram.html"
    alt: ClassVar[str] = "Radial dendrogram of clustered nodes inside soft group halos"
    code: ClassVar[str] = 'sp.dendrogram()'
    frame: ClassVar[Frame] = SQUARE

    def build(self, theme: Theme, frame: Frame) -> Any:
        params = sp.params("dendrogram")
        chart = sp.dendrogram(
            "Clusters",
            **samples.demo(params, next(iter(params)), drop=SIZED),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme)


@register
class Candlestick(Scene):
    name: ClassVar[str] = "candlestick"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "candlestick"
    title: ClassVar[str] = "Candlestick"
    docs: ClassVar[str] = "charts/2d/candlestick.html"
    alt: ClassVar[str] = "Candlestick chart of forty-eight days of prices"
    code: ClassVar[str] = "sp.candlestick()"
    frame: ClassVar[Frame] = SQUARE

    def build(self, theme: Theme, frame: Frame) -> Any:
        walk = samples.market_walk()
        chart = sp.candlestick(
            "Daily prices",
            labels=list(walk.labels),
            open=list(walk.open),
            high=list(walk.high),
            low=list(walk.low),
            close=list(walk.close),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme, colors=[theme.palette[2], theme.palette[1]])


@register
class Hexbin(Scene):
    name: ClassVar[str] = "hexbin"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "hexbin"
    title: ClassVar[str] = "Hexbin"
    docs: ClassVar[str] = "charts/2d/hexbin.html"
    alt: ClassVar[str] = "Hexagonal binning of four thousand correlated points with a colour scale"
    code: ClassVar[str] = "sp.hexbin()"
    frame: ClassVar[Frame] = SQUARE

    def build(self, theme: Theme, frame: Frame) -> Any:
        xs, ys = samples.correlated_cloud()
        chart = sp.hexbin(
            "Density of 4,000 points",
            x=list(xs),
            y=list(ys),
            width=frame.width,
            height=frame.height,
        )

        return surface_only(chart, theme)


@register
class Choropleth(Scene):
    name: ClassVar[str] = "choropleth"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "choropleth"
    title: ClassVar[str] = "Choropleth"
    kind: ClassVar[str] = "Map"
    docs: ClassVar[str] = "charts/map/choropleth.html"
    alt: ClassVar[str] = "Choropleth of the United States with states shaded in population bins"
    code: ClassVar[str] = 'sp.choropleth(map="usa_states")'
    frame: ClassVar[Frame] = SQUARE

    def build(self, theme: Theme, frame: Frame) -> Any:
        chart = sp.choropleth(
            "Population by state",
            **samples.demo(sp.params("choropleth"), "binned"),
            width=frame.width,
            height=frame.height,
        )

        return surface_only(chart, theme)


@register
class Pie3D(Spatial):
    name: ClassVar[str] = "pie-3d"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "pie3d"
    title: ClassVar[str] = "Pie 3D"
    docs: ClassVar[str] = "charts/3d/pie3d.html"
    alt: ClassVar[str] = "3D pie chart of four order channels, tilted on its stand"
    code: ClassVar[str] = "sp.pie3d()"
    frame: ClassVar[Frame] = SPATIAL

    def build(self, theme: Theme, frame: Frame) -> Any:
        return sp.pie3d(
            "",
            labels=["Web", "App", "Store", "Partner"],
            values=[42, 28, 18, 12],
            bg_color=theme.surface,
            width=frame.width,
            height=frame.height,
        )


@register
class Ridgeline(Scene):
    name: ClassVar[str] = "ridgeline"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "ridgeline"
    title: ClassVar[str] = "Ridgeline"
    docs: ClassVar[str] = "charts/2d/ridgeline.html"
    alt: ClassVar[str] = "Ridgeline of response-time distributions for each day of the week"
    code: ClassVar[str] = "sp.ridgeline()"
    frame: ClassVar[Frame] = SQUARE

    def build(self, theme: Theme, frame: Frame) -> Any:
        data = samples.latency_by_day()
        chart = sp.ridgeline(
            "Response time by weekday",
            categories=list(data.categories),
            values=list(data.values),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme, colors=[theme.palette[0]]).no_legend()


@register
class Radar(Scene):
    name: ClassVar[str] = "radar"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "radar"
    title: ClassVar[str] = "Radar"
    docs: ClassVar[str] = "charts/2d/radar.html"
    alt: ClassVar[str] = "Radar chart comparing two filled profiles on five axes"
    code: ClassVar[str] = 'sp.radar(variant="filled")'
    frame: ClassVar[Frame] = SQUARE

    def build(self, theme: Theme, frame: Frame) -> Any:
        chart = sp.radar(
            "Two profiles",
            **samples.demo(sp.params("radar"), "filled"),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme)


@register
class Cartogram(Scene):
    name: ClassVar[str] = "cartogram"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "cartogram"
    title: ClassVar[str] = "Dorling cartogram"
    kind: ClassVar[str] = "Map"
    docs: ClassVar[str] = "charts/map/cartogram.html"
    alt: ClassVar[str] = "Dorling cartogram with one circle per country sized by its value"
    code: ClassVar[str] = 'sp.cartogram(variant="dorling")'
    frame: ClassVar[Frame] = SQUARE

    def build(self, theme: Theme, frame: Frame) -> Any:
        chart = sp.cartogram(
            "Countries sized by value",
            **samples.demo(sp.params("cartogram"), "dorling"),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme).inject_css(land(theme))


@register
class Venn(Scene):
    name: ClassVar[str] = "venn"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "venn"
    title: ClassVar[str] = "Venn diagram"
    kind: ClassVar[str] = "2D"
    docs: ClassVar[str] = "charts/2d/venn.html"
    alt: ClassVar[str] = "Venn diagram of three overlapping sets"
    code: ClassVar[str] = 'sp.venn()'
    frame: ClassVar[Frame] = SQUARE

    def build(self, theme: Theme, frame: Frame) -> Any:
        params = sp.params("venn")
        chart = sp.venn(
            "Three sets",
            **samples.demo(params, next(iter(params)), drop=SIZED),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme)


@register
class Waterfall(Scene):
    name: ClassVar[str] = "waterfall"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "waterfall"
    title: ClassVar[str] = "Waterfall"
    kind: ClassVar[str] = "2D"
    docs: ClassVar[str] = "charts/2d/waterfall.html"
    alt: ClassVar[str] = "Waterfall chart walking from a start value through four changes to an end value"
    code: ClassVar[str] = 'sp.waterfall()'
    frame: ClassVar[Frame] = SQUARE

    def build(self, theme: Theme, frame: Frame) -> Any:
        params = sp.params("waterfall")
        chart = sp.waterfall(
            "Bridge",
            **samples.demo(params, next(iter(params)), drop=SIZED),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme)


@register
class WordCloud(Scene):
    name: ClassVar[str] = "wordcloud"
    group: ClassVar[str] = GALLERY
    family: ClassVar[str] = "wordcloud"
    title: ClassVar[str] = "Word cloud"
    docs: ClassVar[str] = "charts/2d/wordcloud.html"
    alt: ClassVar[str] = "Word cloud with the largest words rust, python, plot and data"
    code: ClassVar[str] = "sp.wordcloud()"
    frame: ClassVar[Frame] = SQUARE

    def build(self, theme: Theme, frame: Frame) -> Any:
        params = sp.params("wordcloud")
        chart = sp.wordcloud(
            "Words",
            **samples.demo(params, next(iter(params))),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme)
