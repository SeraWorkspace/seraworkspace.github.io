from collections.abc import Iterator
from typing import Any, ClassVar

import seraplot as sp

from . import samples
from .facts import Facts
from .scene import Frame, Scene, register
from .style import FAMILY, faces
from .theme import LIGHT, Theme

SWATCH = Frame(width=420, height=300, output=520)


@register
class ThemeTile(Scene):
    name: ClassVar[str] = "theme"
    group: ClassVar[str] = "themes"
    family: ClassVar[str] = "stackplot"
    docs: ClassVar[str] = "config/themes.html"
    frame: ClassVar[Frame] = SWATCH
    themes: ClassVar[tuple[Theme, ...]] = (LIGHT,)
    limit: ClassVar[int] = 6

    def __init__(self, preset: str = "none") -> None:
        self.preset = preset
        self.title = "default" if preset == "none" else preset
        self.alt = f"The same stacked area chart drawn with the {self.title} theme"
        self.code = f'sp.config(theme="{preset}")'

    @classmethod
    def expand(cls, facts: Facts) -> Iterator["ThemeTile"]:
        for preset in facts.value("themes.names")[: cls.limit]:
            yield cls(preset)

    @property
    def key(self) -> str:
        return f"theme-{self.preset}"

    def build(self, theme: Theme, frame: Frame) -> Any:
        weeks, series = samples.channel_streams(weeks=12)
        chart = sp.stackplot(
            self.title,
            x_labels=list(weeks),
            series=[list(row) for row in series[:3]],
            series_names=["Web", "App", "Store"],
            theme=self.preset,
            width=frame.width,
            height=frame.height,
        )

        return chart.font(FAMILY).inject_css(faces()).no_legend()
