import re
from typing import Any, ClassVar

import seraplot as sp

from layout import Layout

from . import samples
from .encode import WebP
from .scene import Frame, Loop, Scene, register
from .studio import Move, Studio
from .style import house, keep_inside
from .theme import Theme

LOOPS = "loops"

STAGE = Frame(width=560, height=340, output=640)


@register
class HoverLoop(Loop):
    name: ClassVar[str] = "loop-hover"
    group: ClassVar[str] = LOOPS
    family: ClassVar[str] = "line"
    title: ClassVar[str] = "Hover"
    docs: ClassVar[str] = "config/hover.html"
    alt: ClassVar[str] = "Cursor sweeping a line chart while a crosshair follows it"
    code: ClassVar[str] = "chart.crosshair()"
    frame: ClassVar[Frame] = STAGE
    points: ClassVar[int] = 120
    steps: ClassVar[int] = 18
    still_at: ClassVar[int] = 9

    def route(self, html: str) -> tuple[Move, ...]:
        box = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)" data-sp="([\d.,]+)"', html)
        width, height = float(box.group(1)), float(box.group(2))
        left, top, span, depth = (float(part) for part in box.group(3).split(","))
        _, values = samples.sensor_trace(points=self.points)
        ceiling = max(values)
        moves: list[Move] = []

        for step in range(self.steps):
            index = round(4 + step * (len(values) - 9) / (self.steps - 1))
            x = left + span * index / (len(values) - 1)
            y = top + depth * (1 - values[index] / ceiling)
            moves.append(Move(x=x / width, y=y / height, hold=140))

        return tuple(moves)

    def build(self, theme: Theme, frame: Frame) -> Any:
        labels, values = samples.sensor_trace(points=self.points)
        chart = sp.line(
            "Sensor reading",
            x_labels=list(labels),
            values=list(values),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme, colors=[theme.palette[0]]).no_tooltip().crosshair()


@register
class ZoomLoop(Loop):
    name: ClassVar[str] = "loop-zoom"
    group: ClassVar[str] = LOOPS
    family: ClassVar[str] = "scatter"
    title: ClassVar[str] = "Zoom and pan"
    docs: ClassVar[str] = "getting-started/chart-methods.html"
    alt: ClassVar[str] = "Scatter plot of 1,200 points zooming in under the mouse wheel"
    code: ClassVar[str] = "chart.zoom()"
    frame: ClassVar[Frame] = STAGE
    moves: ClassVar[tuple[Move, ...]] = (
        Move(x=0.55, y=0.45, hold=600),
        *(Move(x=0.55, y=0.45, wheel=-260, hold=160) for _ in range(4)),
        Move(x=0.55, y=0.45, hold=900),
        *(Move(x=0.55, y=0.45, wheel=260, hold=160) for _ in range(4)),
    )
    still_at: ClassVar[int] = 4

    def build(self, theme: Theme, frame: Frame) -> Any:
        xs, ys = samples.correlated_cloud(points=1200)
        chart = sp.scatter(
            "1,200 points",
            x=list(xs),
            y=list(ys),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme, colors=[theme.palette[0]]).no_tooltip().zoom()


@register
class LinkedLoop(Loop):
    name: ClassVar[str] = "loop-linked"
    group: ClassVar[str] = LOOPS
    family: ClassVar[str] = "sankey"
    title: ClassVar[str] = "Linked highlight"
    docs: ClassVar[str] = "charts/2d/sankey.html"
    alt: ClassVar[str] = "Hovering a sankey node lights up every flow connected to it"
    code: ClassVar[str] = "chart.hover_family()"
    frame: ClassVar[Frame] = STAGE
    moves: ClassVar[tuple[Move, ...]] = (
        Move(x=0.03, y=0.12, hold=900),
        Move(x=0.03, y=0.42, hold=900),
        Move(x=0.5, y=0.5, hold=900),
        Move(x=0.97, y=0.82, hold=900),
    )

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

        guarded = styled.inject_css(keep_inside(styled.html, frame.width))

        return guarded.no_tooltip().hover_family()


@register
class LiveLoop(Scene):
    name: ClassVar[str] = "loop-live"
    group: ClassVar[str] = LOOPS
    family: ClassVar[str] = "line"
    title: ClassVar[str] = "Live data"
    kind: ClassVar[str] = "Live"
    docs: ClassVar[str] = "seraplot/pulse.html"
    alt: ClassVar[str] = "Line chart scrolling as new readings arrive"
    code: ClassVar[str] = "chart.push(x, y)"
    frame: ClassVar[Frame] = STAGE
    window: ClassVar[int] = 60
    steps: ClassVar[int] = 24

    def build(self, theme: Theme, frame: Frame, offset: int = 0) -> Any:
        labels, values = samples.sensor_trace(points=self.window + self.steps * 3)
        start = offset * 3
        chart = sp.line(
            "Live reading",
            x_labels=list(labels[start : start + self.window]),
            values=list(values[start : start + self.window]),
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme, colors=[theme.accent])

    def produce(self, studio: Studio, layout: Layout, encoder: WebP) -> dict[str, str]:
        images: dict[str, str] = {}

        for theme in self.themes:
            frames = []

            for offset in range(self.steps):
                draft = layout.scratch / f"{self.key}-{theme.name}-{offset}.html"
                draft.parent.mkdir(parents=True, exist_ok=True)
                self.build(theme, self.frame, offset).save(str(draft))
                frames.append((studio.still(self.shot(draft)), 120))

            moving = encoder.loop(frames, self.target(theme, layout), width=self.frame.output)
            still = encoder.still(
                frames[-1][0],
                self.target(theme, layout, suffix="-still"),
                width=self.frame.output,
            )
            images[theme.name] = layout.site(moving)
            images[f"{theme.name}-still"] = layout.site(still)

        return images
