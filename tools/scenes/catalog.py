from collections.abc import Iterator
from typing import Any, ClassVar

import seraplot as sp

from collect.facts import Facts

from . import samples
from .scene import Frame, Scene, Spatial, families, register
from .style import house, surface_only
from .theme import Theme

STRIP = Frame(width=420, height=320, output=520)

TWIN = Frame(width=560, height=420, output=760)

QUARTERS = ("Q1", "Q2", "Q3", "Q4")


def spread(items: list[str], count: int) -> list[str]:
    if len(items) <= count:
        return items

    picks = sorted({round(step * (len(items) - 1) / (count - 1)) for step in range(count)})

    return [items[index] for index in picks]


@register
class VariantTile(Scene):
    name: ClassVar[str] = "variant"
    group: ClassVar[str] = "variants"
    family: ClassVar[str] = "bar"
    docs: ClassVar[str] = "charts/2d/bar.html"
    frame: ClassVar[Frame] = STRIP
    limit: ClassVar[int] = 8

    def __init__(self, variant: str = "basic", *, total: int = 0) -> None:
        self.variant = variant
        self.total = total
        self.title = variant.replace("_", " ")
        self.alt = f"Bar chart family drawn with the {self.title} variant"
        self.code = f'sp.bar(variant="{variant}")'

    @classmethod
    def expand(cls, facts: Facts) -> Iterator["VariantTile"]:
        entry = families(facts).get(cls.family)

        if not entry:
            return

        params = sp.params(cls.family) or {}
        ready = [variant for variant in entry["variants"] if variant in params]

        for variant in spread(ready, cls.limit):
            yield cls(variant, total=len(entry["variants"]))

    @property
    def key(self) -> str:
        return f"{self.family}-{self.variant.replace('_', '-')}"

    def build(self, theme: Theme, frame: Frame) -> Any:
        params = samples.demo(
            sp.params(self.family), self.variant, drop=("title", "width", "height")
        )
        params["variant"] = self.variant
        chart = getattr(sp, self.family)(
            self.title,
            **params,
            width=frame.width,
            height=frame.height,
        )

        return house(chart, theme).no_legend()

    def details(self) -> dict[str, Any]:
        return {"variant": self.variant, "total": self.total}


class TwinMixin:
    group: ClassVar[str] = "twins"
    frame: ClassVar[Frame] = TWIN
    values: ClassVar[tuple[float, ...]] = (24, 38, 17, 42)
    series: ClassVar[tuple[tuple[float, ...], ...]] = (
        (24, 38, 17, 42),
        (18, 29, 33, 21),
        (12, 15, 28, 30),
    )


@register
class TwinFlat(TwinMixin, Scene):
    name: ClassVar[str] = "twin-2d"
    family: ClassVar[str] = "bar"
    title: ClassVar[str] = "sp.bar"
    docs: ClassVar[str] = "charts/2d/bar.html"
    alt: ClassVar[str] = "Grouped bar chart of three products over four quarters"
    code: ClassVar[str] = 'sp.bar("Sales", variant="grouped", ...)'

    def build(self, theme: Theme, frame: Frame) -> Any:
        chart = sp.bar(
            "Sales",
            labels=list(QUARTERS),
            series=[list(row) for row in self.series],
            series_names=["North", "South", "East"],
            variant="grouped",
            width=frame.width,
            height=frame.height,
        )

        return surface_only(chart, theme)


@register
class TwinSpatial(TwinMixin, Spatial):
    name: ClassVar[str] = "twin-3d"
    family: ClassVar[str] = "bar_3d"
    title: ClassVar[str] = "sp.bar3d"
    docs: ClassVar[str] = "charts/3d/bar3d.html"
    alt: ClassVar[str] = "The same grouped bars extruded as 3D prisms"
    code: ClassVar[str] = 'sp.bar3d("Sales", variant="grouped", ...)'
    frame: ClassVar[Frame] = Frame(width=560, height=442, output=760)

    def build(self, theme: Theme, frame: Frame) -> Any:
        return sp.bar3d(
            "",
            labels=list(QUARTERS),
            series=[list(row) for row in self.series],
            series_names=["North", "South", "East"],
            variant="grouped",
            bg_color=theme.surface,
            width=frame.width,
            height=frame.height,
        )
