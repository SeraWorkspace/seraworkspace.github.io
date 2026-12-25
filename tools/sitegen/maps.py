from typing import Any, ClassVar

import seraplot as sp

from . import samples
from .scene import Frame, Scene, Spatial, register
from .style import land, recolor, rule, surface_only
from .theme import Theme

MAPS = "maps"

POSITION = ("title", "center_lat", "center_lon")

PANEL = Frame(width=640, height=400, output=1160)


REST = "Territories"


def continents() -> tuple[tuple[str, tuple[str, ...]], ...]:
    grouped = {
        continent: tuple(sp.region_labels("world", continent))
        for continent in samples.CONTINENTS
        if continent != REST
    }
    placed = {code for codes in grouped.values() for code in codes}
    rest = tuple(code for code in sp.region_labels("world") if code not in placed)

    return (*grouped.items(), (REST, rest))


def bubbles(theme: Theme) -> str:
    return rule(
        'circle[fill^="rgb("]',
        fill=theme.accent_hex,
        stroke=theme.surface,
        fill_opacity=".72",
    )


@register
class WorldChoropleth(Scene):
    name: ClassVar[str] = "map-choropleth"
    group: ClassVar[str] = MAPS
    family: ClassVar[str] = "choropleth"
    title: ClassVar[str] = "Choropleth"
    kind: ClassVar[str] = "Map"
    docs: ClassVar[str] = "charts/map/choropleth.html"
    alt: ClassVar[str] = "World choropleth with every country shaded in seven quantile classes"
    code: ClassVar[str] = 'sp.choropleth(map="world", variant="binned")'
    frame: ClassVar[Frame] = PANEL
    settle: ClassVar[int] = 1600

    def build(self, theme: Theme, frame: Frame) -> Any:
        world = samples.world_index(continents())
        chart = sp.choropleth(
            "Broadband adoption",
            labels=list(world.categories),
            values=list(world.values),
            map="world",
            variant="binned",
            bins=7,
            width=frame.width,
            height=frame.height,
        )

        return surface_only(chart, theme).inject_css(land(theme))


@register
class BubbleMap(Scene):
    name: ClassVar[str] = "map-bubble"
    group: ClassVar[str] = MAPS
    family: ClassVar[str] = "bubble_map"
    title: ClassVar[str] = "Bubble map"
    kind: ClassVar[str] = "Map"
    docs: ClassVar[str] = "charts/map/bubble-map.html"
    alt: ClassVar[str] = "World bubble map with one circle per country sized by its population"
    code: ClassVar[str] = "sp.bubble_map()"
    frame: ClassVar[Frame] = PANEL
    settle: ClassVar[int] = 1200

    def build(self, theme: Theme, frame: Frame) -> Any:
        chart = sp.bubble_map(
            "Population by country",
            **samples.demo(sp.params("bubble_map"), "globe", drop=POSITION),
            width=frame.width,
            height=frame.height,
        )

        return surface_only(chart, theme).inject_css(land(theme) + bubbles(theme))


@register
class Globe(Spatial):
    name: ClassVar[str] = "map-globe"
    group: ClassVar[str] = MAPS
    family: ClassVar[str] = "globe"
    title: ClassVar[str] = "Globe"
    kind: ClassVar[str] = "Map 3D"
    docs: ClassVar[str] = "charts/3d/globe3d.html"
    alt: ClassVar[str] = "3D globe with pins standing on fifteen cities"
    code: ClassVar[str] = "sp.globe3d()"
    frame: ClassVar[Frame] = PANEL

    def build(self, theme: Theme, frame: Frame) -> Any:
        return sp.globe3d(
            "",
            **samples.demo(sp.params("globe"), "basic"),
            bg_color=theme.surface,
            width=frame.width,
            height=frame.height,
        )


@register
class FlowMap(Scene):
    name: ClassVar[str] = "map-flow"
    group: ClassVar[str] = MAPS
    family: ClassVar[str] = "flow_map"
    title: ClassVar[str] = "Flow map"
    kind: ClassVar[str] = "Map"
    docs: ClassVar[str] = "charts/map/flow-map.html"
    alt: ClassVar[str] = "Flow map with tapered ribbons between twelve trade hubs"
    code: ClassVar[str] = 'sp.flow_map(variant="ribbon")'
    frame: ClassVar[Frame] = PANEL
    settle: ClassVar[int] = 2400

    def build(self, theme: Theme, frame: Frame) -> Any:
        flows = samples.trade_routes()
        chart = sp.flow_map(
            "Shipping lanes",
            labels=list(flows.labels),
            edges_i=list(flows.sources),
            edges_j=list(flows.targets),
            edges_w=list(flows.weights),
            variant="ribbon",
            width=frame.width,
            height=frame.height,
        )

        return surface_only(chart, theme).inject_css(land(theme) + recolor(theme))
