import re
from collections.abc import Iterator
from dataclasses import dataclass

from sitegen.style import rule
from sitegen.theme import DARK, LIGHT, Theme

LEGEND = re.compile(
    r'<g data-legend="1"[^>]*data-series="(?P<series>\d+)"[^>]*>'
    r'<rect x="(?P<x>[\d.]+)" y="(?P<y>[\d.]+)"[^>]*/?>'
)

X_LABEL = re.compile(r'<text x="(?P<x>[\d.]+)"[^>]*class="sp-xt"[^>]*>(?P<text>[^<]*)<')

OVERLAY = re.compile(r"<script>(?:(?!</script>).)*?sp-leg-(?:(?!</script>).)*</script>", re.DOTALL)

POLYLINE = re.compile(
    r'(?P<head><polyline data-series="(?P<series>\d+)"[^>]*?)points="(?P<points>[^"]*)"'
)

FRAME = re.compile(r'data-sp="(?P<box>[^"]*)"')

GROOVE = LIGHT.surface

LETTER = 6.3

ROW = 20

EDGE = 12

SWATCH = 30

VALUE_COLUMN = 40

WHOLE_VALUES = (
    "document.querySelectorAll('.sp-val').forEach(function(mark){"
    "mark.textContent=Math.round(parseFloat(mark.textContent)).toLocaleString('en-US')"
    "});"
)

BLANK_TOP = 34

GAP = 10


@dataclass(frozen=True, slots=True)
class Tone:
    light: int
    dark: int


TONES: dict[str, Tone] = {
    "people": Tone(light=0xD0602C, dark=0xE8804D),
    "people-pypi": Tone(light=0xD0602C, dark=0xE8804D),
    "people-marketplace": Tone(light=0x8A3B14, dark=0xF5BE9B),
    "bots": Tone(light=0x2B5FAF, dark=0x5B8FE0),
    "unnamed": Tone(light=0x8E9AAF, dark=0x7C869E),
    "mirror": Tone(light=0x2B5FAF, dark=0x4A7FD4),
    "unknown": Tone(light=0x7FA6E3, dark=0x8FB3EE),
    "browser": Tone(light=0x0F8F7A, dark=0x1FB092),
    "script": Tone(light=0x6CC3B0, dark=0x86D9C7),
    "ci": Tone(light=0xB8860B, dark=0xD3A22A),
    "sweep": Tone(light=0x9B4DCA, dark=0xB489E4),
    "pypi": Tone(light=0x2B5FAF, dark=0x5B8FE0),
    "npm": Tone(light=0x0F8F7A, dark=0x1FB092),
    "jsdelivr": Tone(light=0xC2417A, dark=0xE77BA8),
    "github": Tone(light=0x57504B, dark=0xC9CBE0),
    "marketplace": Tone(light=0x9B4DCA, dark=0xB489E4),
    "nuget": Tone(light=0xB8860B, dark=0xD3A22A),
    "with_mirrors": Tone(light=0x8E9AAF, dark=0x7C869E),
    "without_mirrors": Tone(light=0x2B5FAF, dark=0x5B8FE0),
    "null": Tone(light=0x8E9AAF, dark=0x7C869E),
    "other": Tone(light=0xB9A99F, dark=0x5A6280),
}

SPARE: tuple[Tone, ...] = (
    TONES["bots"],
    TONES["people"],
    TONES["browser"],
    TONES["ci"],
    TONES["sweep"],
    TONES["unknown"],
    TONES["script"],
)


def tones_for(keys: list[str]) -> list[Tone]:
    spare = iter(SPARE)

    return [TONES[key] if key in TONES else next(spare) for key in keys]


def hexed(color: int) -> str:
    return f"#{color:06x}"


def surface(theme: Theme) -> str:
    axes = ".sp-ax-x,.sp-ax-y"
    grid = ":root .sp-gl.sp-gl.sp-gl.sp-gl"
    ticks = "svg .sp-xt,svg .sp-yt,svg .sp-xl,svg .sp-yl,svg .sp-val"
    page = "html,body,.chart-container"

    return "".join(
        (
            rule(page, background=f"{theme.surface} !important"),
            rule(".sp-bg", fill=f"{theme.surface} !important"),
            rule(ticks, fill=f"{theme.muted} !important"),
            rule("svg g[data-legend] text", fill=f"{theme.ink} !important"),
            rule(axes, stroke=f"{theme.rule} !important"),
            rule(grid, stroke=f"{theme.rule} !important"),
            rule("svg rect[data-idx]", stroke=f"{theme.surface} !important"),
            rule("#sp-cut-layer rect", fill=theme.surface),
        )
    )


def repaint(tones: list[Tone]) -> str:
    return "".join(
        rule(f'svg [{part}="{hexed(tone.light)}"]', **{part: hexed(tone.dark)})
        for tone in tones
        for part in ("fill", "stroke")
    )


def colors(tones: list[Tone]) -> str:
    return surface(LIGHT) + f"@media (prefers-color-scheme:dark){{{surface(DARK)}{repaint(tones)}}}"


@dataclass(frozen=True, slots=True)
class Slot:
    series: str
    left: float
    row: int


def slots(names: list[str], width: int) -> Iterator[Slot]:
    left, row = float(EDGE), 0

    for index, name in enumerate(names):
        wide = SWATCH + LETTER * len(name)

        if left > EDGE and left + wide > width - EDGE:
            left, row = float(EDGE), row + 1

        yield Slot(series=str(index), left=left, row=row)

        left += wide


def legend_rows(names: list[str], width: int) -> int:
    if len(names) < 2:
        return 0

    return max(slot.row for slot in slots(names, width)) + 1


def lift(names: list[str], width: int) -> int:
    return legend_rows(names, width) * ROW - BLANK_TOP + GAP


def legend(html: str, names: list[str], width: int) -> str:
    drawn = {found["series"]: found for found in LEGEND.finditer(html)}
    top = GAP - lift(names, width)
    rules: list[str] = []

    for slot in slots(names, width):
        found = drawn.get(slot.series)

        if found is None:
            continue

        across = slot.left - float(found["x"])
        down = top + slot.row * ROW - float(found["y"])
        place = f"translate({across:.0f}px,{down:.0f}px)"
        rules.append(rule(f'svg g[data-legend][data-series="{slot.series}"]', transform=place))

    return "".join(rules)


def crowded(html: str) -> Iterator[str]:
    reach = float("-inf")

    for found in X_LABEL.finditer(html):
        middle = float(found["x"])
        half = LETTER * len(found["text"]) / 2

        if middle - half < reach + GAP:
            yield found["x"]
            continue

        reach = middle + half


def thin(html: str) -> str:
    return "".join(
        rule(f'svg text.sp-xt[x="{place}"]', display="none") for place in crowded(html)
    )


def lean(html: str) -> str:
    if not any(crowded(html)):
        return ""

    return rule(
        "svg .sp-xt",
        transform_box="fill-box",
        transform_origin="top right",
        transform="translateX(-50%) rotate(-38deg)",
    )


def trim(html: str, spans: list[tuple[int, int]]) -> str:
    def known(found: re.Match[str]) -> str:
        first, last = spans[int(found["series"])]
        points = found["points"].split(" ")

        return f'{found["head"]}points="{" ".join(points[first : last + 1])}"'

    return POLYLINE.sub(known, html)


def dots(series: list[int]) -> str:
    return "".join(
        rule(f'svg polyline[data-series="{index}"]', stroke_width="7px") for index in series
    )


def block_length(html: str, *, series: list[list[float]], block: int, across: bool) -> float:
    _, _, width, height = map(float, FRAME.search(html)["box"].split(","))
    highest = max(map(sum, zip(*series)))

    return block * (width if across else height) / highest


def plain(html: str) -> str:
    return OVERLAY.sub("", html)


def frame(names: list[str], width: int, drawn: int) -> str:
    flat = rule(
        '[id^="spp"],.chart-container,.c3w,div:has(> svg)',
        border_radius="0 !important",
        box_shadow="none !important",
    )
    room = rule("body > div", width="100%")
    sheet = rule(
        "div > svg",
        width=f"{drawn}px !important",
        max_width="none !important",
        margin_top=f"{lift(names, width)}px",
        overflow="visible",
    )
    open_box = rule("body div:has(> svg)", overflow="visible !important")
    text = rule("svg .sp-xt,svg .sp-yt,svg g[data-legend] text", font_size="11px")
    bands = rule("svg path[data-series]", fill_opacity=".9")
    keys = rule("svg g[data-legend] rect", fill_opacity="1")

    return flat + room + open_box + sheet + text + bands + keys


def gridless() -> str:
    return rule("svg .sp-gl", display="none !important")


def direct() -> str:
    return "".join(
        (
            rule("svg .sp-xt,svg .sp-gl,svg .sp-ax-x", display="none !important"),
            rule("svg .sp-val", font_size="11px", font_weight="600"),
        )
    )
