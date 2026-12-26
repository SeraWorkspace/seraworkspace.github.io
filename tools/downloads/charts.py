from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any, ClassVar, TypeVar

from sitegen.drawn import Drawn

from . import dress
from .figures import Figure

THEME = "ledger"

COMPACT = "compact"

FOLDER = "assets/downloads"

ROW_HEIGHT = 30

ROWS_FRAME = 44

LEGEND_COLUMN = 140

NOTED_LINES = 3

SHORT_LINE = 14

PainterType = TypeVar("PainterType", bound=type["Painter"])

PAINTERS: dict[str, "Painter"] = {}

class MissingFeature(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class Canvas:
    width: int
    height: int


CANVASES: dict[str, Canvas] = {
    "wide": Canvas(width=1156, height=400),
    "half": Canvas(width=570, height=360),
    COMPACT: Canvas(width=360, height=320),
}


def canvas_of(figure: Figure, name: str) -> Canvas:
    canvas = CANVASES[name]

    if figure.kind != "rows":
        return canvas

    return Canvas(
        width=canvas.width,
        height=ROWS_FRAME + ROW_HEIGHT * len(figure.x),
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


@dataclass(frozen=True, slots=True)
class Sheet:
    figure: Figure
    canvas: Canvas

    @property
    def names(self) -> list[str]:
        return self.figure.names

    @property
    def tones(self) -> list[dress.Tone]:
        return dress.tones_for([line.key for line in self.figure.lines])

    @property
    def palette(self) -> list[int]:
        return [tone.light for tone in self.tones]

    @property
    def width(self) -> int:
        if self.figure.kind == "rows":
            return self.canvas.width - dress.VALUE_COLUMN

        spare = LEGEND_COLUMN if len(self.names) > 1 else 0

        return self.canvas.width + spare

    @property
    def height(self) -> int:
        return self.canvas.height - dress.lift(self.names, self.canvas.width)

    def labels(self, html: str) -> str:
        if self.figure.kind == "rows":
            return dress.direct()

        if self.figure.block:
            return dress.lean(html) + dress.gridless()

        return dress.lean(html) if self.figure.categorical else dress.thin(html)

    def dots(self) -> str:
        spans = {index: line.known for index, line in enumerate(self.figure.lines)}
        short = [index for index, (first, last) in spans.items() if last - first < SHORT_LINE]

        return "" if self.figure.kind != "line" else dress.dots(short)

    def cut(self, chart: Any) -> Any:
        if not self.figure.block:
            return chart

        return chart.cut_bars(
            step=dress.block_length(
                str(chart),
                series=self.figure.series,
                block=self.figure.block,
                across=self.figure.kind == "rows",
            ),
            color=dress.GROOVE,
        )

    def finish(self, chart: Any) -> str:
        html = dress.plain(str(chart))

        if self.figure.kind != "line":
            return html

        return dress.trim(html, [line.known for line in self.figure.lines])

    def css(self, html: str) -> str:
        parts = (
            dress.frame(self.names, self.canvas.width, self.width),
            dress.colors(self.tones),
            dress.legend(html, self.names, self.canvas.width),
            self.labels(html),
            self.dots(),
        )

        return "".join(parts)


class Painter(ABC):
    kind: ClassVar[str]
    unified: ClassVar[bool] = True

    @abstractmethod
    def draw(self, sp: ModuleType, sheet: Sheet) -> Any: ...

    def paint(self, sp: ModuleType, sheet: Sheet) -> Any:
        figure = sheet.figure
        chart = self.draw(sp, sheet).no_title().show_grid().nice_y_axis()

        if self.unified:
            chart = chart.hover_unified(
                list(figure.x),
                figure.readings,
                names=figure.names,
                notes=figure.notes if len(figure.lines) <= NOTED_LINES else [],
                total=figure.total,
                sort="desc",
            )

        return sheet.cut(chart.inject_css(sheet.css(str(chart))))


@painter
class LinePainter(Painter):
    kind = "line"

    def draw(self, sp: ModuleType, sheet: Sheet) -> Any:
        figure = sheet.figure

        return sp.multiline(
            figure.title,
            x_labels=list(figure.x),
            series=figure.series,
            series_names=figure.names,
            palette=sheet.palette,
            show_points=False,
            width=sheet.width,
            height=sheet.height,
        )


@painter
class StackPainter(Painter):
    kind = "stacked"

    def draw(self, sp: ModuleType, sheet: Sheet) -> Any:
        figure = sheet.figure

        return sp.area(
            figure.title,
            x_labels=list(figure.x),
            series=figure.series,
            series_names=figure.names,
            palette=sheet.palette,
            variant="stacked",
            width=sheet.width,
            height=sheet.height,
        )


@painter
class RowPainter(Painter):
    kind = "rows"
    unified = False

    def draw(self, sp: ModuleType, sheet: Sheet) -> Any:
        figure = sheet.figure

        return sp.bar(
            figure.title,
            labels=list(figure.x),
            values=figure.series[0],
            variant="horizontal",
            show_values=True,
            color=dress.hexed(sheet.palette[0]),
            width=sheet.width,
            height=sheet.height,
        ).custom_js(dress.WHOLE_VALUES)


@painter
class StackedBarPainter(Painter):
    kind = "stacked-bars"

    def draw(self, sp: ModuleType, sheet: Sheet) -> Any:
        figure = sheet.figure

        return sp.bar(
            figure.title,
            labels=list(figure.x),
            values=figure.series[0],
            series=figure.series,
            series_names=figure.names,
            palette=sheet.palette,
            variant="stacked",
            legend_position="right",
            width=sheet.width,
            height=sheet.height,
        )


@dataclass(frozen=True, slots=True)
class Renderer:
    folder: Path
    sp: ModuleType
    day: str
    record: Path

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
        self.sign()

        return written

    def write(self, figure: Figure) -> Iterator[Path]:
        for name in (figure.layout, COMPACT):
            sheet = Sheet(figure=figure, canvas=canvas_of(figure, name))
            chart = PAINTERS[figure.kind].paint(self.sp, sheet)
            path = self.folder / file_name(figure, compact=name == COMPACT)
            path.write_text(sheet.finish(chart), encoding="utf-8", newline="\n")

            yield path

    def sign(self) -> None:
        Drawn(updated=self.day, version=self.sp.__version__).save(self.record)

    def prune(self, written: list[Path]) -> None:
        for path in self.folder.glob("*.html"):
            if path not in written:
                path.unlink()
