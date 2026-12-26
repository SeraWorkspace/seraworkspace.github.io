from typing import Any, ClassVar

import seraplot as sp

from . import samples
from .scene import Frame, Scene, register
from .style import flush, house, rule
from .theme import DARK, LIGHT, PLATE, Theme

HERO = "hero"

WIDE = Frame(width=640, height=300, output=1280)

CELL = Frame(width=320, height=250, output=640)

PLATES = (LIGHT, DARK, PLATE)


@register
class HeroSignups(Scene):
    name: ClassVar[str] = "hero-signups"
    group: ClassVar[str] = HERO
    family: ClassVar[str] = "area"
    title: ClassVar[str] = "Stacked area"
    docs: ClassVar[str] = "charts/2d/area.html"
    alt: ClassVar[str] = "SeraPlot stacked area chart of weekly sign-ups across five channels"
    code: ClassVar[str] = 'sp.area(variant="stacked")'
    frame: ClassVar[Frame] = WIDE
    themes: ClassVar[tuple[Theme, ...]] = PLATES
    settle: ClassVar[int] = 1600

    def build(self, theme: Theme, frame: Frame) -> Any:
        weeks, series = samples.channel_signups()
        chart = sp.area(
            "Weekly sign-ups, thousands",
            x_labels=list(weeks),
            series=[list(values) for values in series],
            series_names=list(samples.CHANNELS),
            variant="stacked",
            width=frame.width,
            height=frame.height,
        )

        styled = house(chart, theme, ticks=11, title=True).no_tooltip()
        dots = rule("circle[data-series]", display="none")

        return styled.inject_css(dots + flush())


def ring(theme: Theme) -> str:
    return "".join(
        (
            rule('svg text[fill="#e2e8f0"]', fill=theme.ink),
            rule('svg text[fill="#cbd5e1"]', fill=theme.muted),
            rule('[stroke="#0d1117"]', stroke=theme.surface),
        )
    )


@register
class HeroShare(Scene):
    name: ClassVar[str] = "hero-share"
    group: ClassVar[str] = HERO
    family: ClassVar[str] = "pie"
    title: ClassVar[str] = "Donut"
    docs: ClassVar[str] = "charts/2d/pie.html"
    alt: ClassVar[str] = "SeraPlot donut chart of each channel's share of sign-ups"
    code: ClassVar[str] = 'sp.pie(variant="donut")'
    frame: ClassVar[Frame] = CELL
    themes: ClassVar[tuple[Theme, ...]] = PLATES
    settle: ClassVar[int] = 1800

    def build(self, theme: Theme, frame: Frame) -> Any:
        share = samples.channel_share()
        chart = sp.pie(
            "Share by channel",
            labels=list(share.categories),
            values=list(share.values),
            variant="donut",
            width=frame.width,
            height=frame.height,
        )

        styled = house(chart, theme, ticks=11, title=True)

        return styled.inject_css(ring(theme) + flush())


PERCENT = (
    "document.querySelectorAll('.sp-val').forEach("
    "(label) => label.textContent = `+${Math.round(parseFloat(label.textContent))}%`)"
)


@register
class HeroGrowth(Scene):
    name: ClassVar[str] = "hero-growth"
    group: ClassVar[str] = HERO
    family: ClassVar[str] = "bar"
    title: ClassVar[str] = "Bars"
    docs: ClassVar[str] = "charts/2d/bar.html"
    alt: ClassVar[str] = "SeraPlot bar chart of sign-up growth per channel over six months"
    code: ClassVar[str] = "sp.bar(show_values=True)"
    frame: ClassVar[Frame] = CELL
    themes: ClassVar[tuple[Theme, ...]] = PLATES

    def build(self, theme: Theme, frame: Frame) -> Any:
        growth = samples.channel_growth()
        chart = sp.bar(
            "Growth over six months",
            labels=list(growth.categories),
            values=list(growth.values),
            show_values=True,
            width=frame.width,
            height=frame.height,
        )

        styled = house(chart, theme, ticks=11, title=True).no_legend()
        hidden = rule(".sp-yt,.sp-ax-y", display="none")
        lifted = rule(".sp-ttl", transform="translateY(-9px)")

        return styled.inject_css(hidden + lifted + flush()).custom_js(PERCENT)
