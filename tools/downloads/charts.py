from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any, ClassVar, TypeVar

from sitegen.style import rule
from sitegen.theme import DARK, Theme

from .figures import Figure

THEME = "ledger"

COMPACT = "compact"

FOLDER = "assets/downloads"

ROW_HEIGHT = 30

ROWS_FRAME = 90

PainterType = TypeVar("PainterType", bound=type["Painter"])

PAINTERS: dict[str, "Painter"] = {}

TONES: dict[str, int] = {
    "people": 0xD0602C,
    "bots": 0x2B5FAF,
    "unnamed": 0x8E9AAF,
    "mirror": 0x2B5FAF,
    "unknown": 0x5B8FE0,
    "browser": 0x0F9A83,
    "script": 0x6CC3B0,
    "ci": 0xB8860B,
    "sweep": 0x9B4DCA,
    "pypi": 0x2B5FAF,
    "npm": 0x0F9A83,
    "with_mirrors": 0x8E9AAF,
    "without_mirrors": 0x2B5FAF,
}


class MissingFeature(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class Canvas:
    width: int
    height: int
    legend: str = "right"


CANVASES: dict[str, Canvas] = {
    "wide": Canvas(width=1156, height=400),
    "half": Canvas(width=570, height=360, legend="bottom"),
    COMPACT: Canvas(width=360, height=320, legend="bottom"),
}


def canvas_of(figure: Figure, name: str) -> Canvas:
    canvas = CANVASES[name]

    if figure.kind != "rows":
        return canvas

    return Canvas(
        width=canvas.width,
        height=ROWS_FRAME + ROW_HEIGHT * len(figure.x),
        legend=canvas.legend,
    )


def file_name(figure: Figure, *, compact: bool = False) -> str:
    return f"{figure.name}-{COMPACT}.html" if compact else f"{figure.name}.html"


def painter(cls: PainterType) -> PainterType:
    PAINTERS[cls.kind] = cls()

    return cls


@dataclass(frozen=True, slots=True)
class Capabilities:
    theme: bool
    unified: bool

    @classmethod
    def of(cls, sp: ModuleType) -> "Capabilities":
        return cls(
            theme=THEME in sp.themes(),
            unified=hasattr(sp.Chart, "hover_unified"),
        )

    @property
    def missing(self) -> list[str]:
        wanted = {
            f'the "{THEME}" theme': self.theme,
            "the hover_unified() chart method": self.unified,
        }

        return [name for name, present in wanted.items() if not present]


def night(theme: Theme) -> str:
    rules = (
        rule("html,body,.chart-container", background=f"{theme.surface} !important"),
        rule(".sp-bg", fill=f"{theme.surface} !important"),
        rule(".sp-ttl", fill=f"{theme.ink} !important"),
        rule(".sp-xt,.sp-yt,.sp-xl,.sp-yl", fill=f"{theme.muted} !important"),
        rule("svg g[data-legend] text", fill=f"{theme.ink} !important"),
        rule(".sp-ax-x,.sp-ax-y", stroke=f"{theme.rule} !important"),
        rule(":root .sp-gl.sp-gl.sp-gl.sp-gl", stroke=f"{theme.rule} !important"),
    )

    return f"@media (prefers-color-scheme:dark){{{''.join(rules)}}}"


def dress() -> str:
    flat = rule(
        '[id^="spp"],.chart-container,.c3w,div:has(> svg)',
        border_radius="0 !important",
        box_shadow="none !important",
    )

    return flat + night(DARK)


class Painter(ABC):
    kind: ClassVar[str]
    unified: ClassVar[bool] = True

    @abstractmethod
    def draw(self, sp: ModuleType, figure: Figure, canvas: Canvas) -> Any: ...

    def colors(self, figure: Figure) -> list[int] | None:
        known = [TONES[line.key] for line in figure.lines if line.key in TONES]

        return known if len(known) == len(figure.lines) else None

    def paint(self, sp: ModuleType, figure: Figure, canvas: Canvas) -> Any:
        chart = self.draw(sp, figure, canvas).no_title().show_grid().nice_y_axis()
        colors = self.colors(figure)

        if colors:
            chart = chart.palette(colors)

        if len(figure.lines) > 1:
            chart = chart.legend_position(canvas.legend)

        if self.unified:
            chart = chart.hover_unified(
                list(figure.x),
                figure.series,
                names=figure.names,
                notes=figure.notes,
                total=figure.total,
                sort="desc",
            )

        return chart.inject_css(dress())


@painter
class LinePainter(Painter):
    kind = "line"

    def draw(self, sp: ModuleType, figure: Figure, canvas: Canvas) -> Any:
        return sp.multiline(
            figure.title,
            x_labels=list(figure.x),
            series=figure.series,
            series_names=figure.names,
            show_points=False,
            width=canvas.width,
            height=canvas.height,
        )


@painter
class StackPainter(Painter):
    kind = "stacked"

    def draw(self, sp: ModuleType, figure: Figure, canvas: Canvas) -> Any:
        return sp.area(
            figure.title,
            x_labels=list(figure.x),
            series=figure.series,
            series_names=figure.names,
            variant="stacked",
            width=canvas.width,
            height=canvas.height,
        )


@painter
class RowPainter(Painter):
    kind = "rows"
    unified = False

    def draw(self, sp: ModuleType, figure: Figure, canvas: Canvas) -> Any:
        return sp.bar(
            figure.title,
            labels=list(figure.x),
            values=figure.series[0],
            variant="horizontal",
            color=f"#{TONES['people']:06x}",
            width=canvas.width,
            height=canvas.height,
        )


@painter
class StackedBarPainter(Painter):
    kind = "stacked-bars"

    def draw(self, sp: ModuleType, figure: Figure, canvas: Canvas) -> Any:
        return sp.bar(
            figure.title,
            labels=list(figure.x),
            values=figure.series[0],
            series=figure.series,
            series_names=figure.names,
            variant="stacked",
            width=canvas.width,
            height=canvas.height,
        )


@dataclass(frozen=True, slots=True)
class Renderer:
    folder: Path
    sp: ModuleType

    def check(self) -> None:
        missing = Capabilities.of(self.sp).missing

        if missing:
            raise MissingFeature(f"seraplot {self.sp.__version__} lacks {' and '.join(missing)}")

    def render(self, figures: list[Figure]) -> list[Path]:
        self.check()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.sp.theme(THEME)

        try:
            written = [path for figure in figures for path in self.write(figure)]
        finally:
            self.sp.reset_theme()

        self.prune(written)

        return written

    def write(self, figure: Figure) -> Iterator[Path]:
        for name in (figure.layout, COMPACT):
            chart = PAINTERS[figure.kind].paint(self.sp, figure, canvas_of(figure, name))
            path = self.folder / file_name(figure, compact=name == COMPACT)
            path.write_text(str(chart), encoding="utf-8", newline="\n")

            yield path

    def prune(self, written: list[Path]) -> None:
        for path in self.folder.glob("*.html"):
            if path not in written:
                path.unlink()
