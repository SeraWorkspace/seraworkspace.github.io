import re
from dataclasses import dataclass
from typing import TypeVar

from .theme import Theme

Chart = TypeVar("Chart")

FAMILY = "IBM Plex Sans"


@dataclass(frozen=True, slots=True)
class Face:
    family: str
    weight: int
    url: str

    def css(self) -> str:
        return (
            "@font-face{"
            f'font-family:"{self.family}";'
            f"font-weight:{self.weight};"
            "font-style:normal;"
            "font-display:swap;"
            f'src:url("{self.url}") format("woff2")'
            "}"
        )


ENGINE_COLORS = (
    "rgb(99,102,241)",
    "rgb(244,63,94)",
    "rgb(16,185,129)",
    "rgb(245,158,11)",
    "rgb(139,92,246)",
    "rgb(6,182,212)",
)

ENGINE_INKS = ("#1a202c", "#111827", "#0f172a", "#1e293b", "#334155", "#374151")

ENGINE_MUTED = ("#4b5563", "#475569", "#64748b", "#6b7280")

LAND = {
    "light": ("#ddd3cb", "#fdf7f5"),
    "dark": ("#2a3043", "#1d2130"),
    "plate": ("#252c40", "#141826"),
}

FACES = (
    Face(family=FAMILY, weight=400, url="/fonts/ibm-plex-sans-400.woff2"),
    Face(family=FAMILY, weight=600, url="/fonts/ibm-plex-sans-600.woff2"),
)


def faces() -> str:
    return "".join(face.css() for face in FACES)


def rule(selector: str, **declarations: str) -> str:
    body = ";".join(f"{name.replace('_', '-')}:{value}" for name, value in declarations.items())

    return f"{selector}{{{body}}}"


def flush() -> str:
    return rule("div:has(> svg)", border_radius="0 !important", box_shadow="none !important")


def inks(theme: Theme) -> tuple[str, ...]:
    strong = ",".join(f'svg text[fill="{color}"]' for color in ENGINE_INKS)
    soft = ",".join(f'svg text[fill="{color}"]' for color in ENGINE_MUTED)

    return (
        rule(strong, fill=theme.ink),
        rule(soft, fill=theme.muted),
    )


def chart_css(theme: Theme, *, ticks: int = 12) -> str:
    rules = (
        *inks(theme),
        rule(".sp-xt,.sp-yt", fill=theme.muted, font_size=f"{ticks}px"),
        rule(".sp-gl", stroke=theme.rule, stroke_opacity="1"),
        rule(".sp-ax-x,.sp-ax-y", stroke=theme.rule),
        rule("svg text", font_family=f'"{FAMILY}",system-ui,sans-serif'),
    )

    return faces() + "".join(rules)


def house(
    chart: Chart,
    theme: Theme,
    *,
    colors: list[int] | None = None,
    ticks: int = 12,
    title: bool = False,
) -> Chart:
    styled = (
        chart.palette(colors or theme.series(len(theme.palette)))
        .set_bg(theme.surface)
        .font(FAMILY)
        .inject_css(chart_css(theme, ticks=ticks))
    )

    return styled if title else styled.no_title()


def surface_only(chart: Chart, theme: Theme, *, title: bool = False) -> Chart:
    styled = chart.set_bg(theme.surface).font(FAMILY).inject_css(chart_css(theme))

    return styled if title else styled.no_title()


def recolor(theme: Theme) -> str:
    rules: list[str] = []

    for index, engine in enumerate(ENGINE_COLORS):
        color = f"#{theme.palette[index % len(theme.palette)]:06x}"
        rules.append(rule(f'[stroke="{engine}"]', stroke=color))
        rules.append(rule(f'[fill="{engine}"]', fill=color))

    return "".join(rules)


def land(theme: Theme) -> str:
    fill, edge = LAND[theme.name]

    return "".join(
        (
            rule('path[fill="#151b23"]', fill=fill, stroke=edge, stroke_width=".5"),
            rule('circle[stroke="white"]', stroke=theme.surface),
        )
    )


def keep_inside(html: str, width: int, *, reach: int = 48, shift: int = 22) -> str:
    edges = sorted(
        {
            position
            for position in re.findall(r'<text[^>]* x="([\d.]+)"', html)
            if float(position) > width - reach
        }
    )

    return "".join(
        rule(f'text[x="{position}"]', text_anchor="end", transform=f"translateX(-{shift}px)")
        for position in edges
    )
