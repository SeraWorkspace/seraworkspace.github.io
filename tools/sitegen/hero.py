from typing import Any, ClassVar

import seraplot as sp

from . import samples
from .scene import Frame, Scene, Spatial, register
from .style import house, land, recolor
from .theme import PLATE, Theme

HERO = "hero"


@register
class HeroMap(Scene):
    name: ClassVar[str] = "hero-map"
    group: ClassVar[str] = HERO
    family: ClassVar[str] = "flow_map"
    title: ClassVar[str] = "Flow map"
    kind: ClassVar[str] = "Map"
    docs: ClassVar[str] = "charts/map/flow-map.html"
    alt: ClassVar[str] = "SeraPlot flow map: arcs between twelve trade hubs on a dark world map"
    code: ClassVar[str] = 'sp.flow_map(variant="arc")'
    frame: ClassVar[Frame] = Frame(width=900, height=470, output=1200)
    themes: ClassVar[tuple[Theme, ...]] = (PLATE,)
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
class HeroGlobe(Spatial):
    name: ClassVar[str] = "hero-globe"
    group: ClassVar[str] = HERO
    family: ClassVar[str] = "globe"
    title: ClassVar[str] = "Globe"
    kind: ClassVar[str] = "Map 3D"
    docs: ClassVar[str] = "charts/3d/globe3d.html"
    alt: ClassVar[str] = "SeraPlot 3D globe with pins standing on fifteen cities"
    code: ClassVar[str] = "sp.globe3d()"
    frame: ClassVar[Frame] = Frame(width=440, height=382, output=600)
    themes: ClassVar[tuple[Theme, ...]] = (PLATE,)

    def build(self, theme: Theme, frame: Frame) -> Any:
        return sp.globe3d(
            "",
            **samples.demo(sp.params("globe"), "basic"),
            bg_color=theme.surface,
            width=frame.width,
            height=frame.height,
        )


@register
class HeroChord(Scene):
    name: ClassVar[str] = "hero-chord"
    group: ClassVar[str] = HERO
    family: ClassVar[str] = "chord"
    title: ClassVar[str] = "Chord diagram"
    docs: ClassVar[str] = "charts/2d/chord.html"
    alt: ClassVar[str] = "SeraPlot chord diagram of exchanges between five world regions"
    code: ClassVar[str] = "sp.chord()"
    frame: ClassVar[Frame] = Frame(width=440, height=360, output=600)
    themes: ClassVar[tuple[Theme, ...]] = (PLATE,)

    def build(self, theme: Theme, frame: Frame) -> Any:
        labels, matrix = samples.region_exchange()
        chart = sp.chord(
            "Exchanges between regions",
            labels=list(labels),
            matrix=[list(row) for row in matrix],
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme, ticks=11)
