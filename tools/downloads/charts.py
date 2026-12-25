from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any, ClassVar, TypeVar

from .figures import Figure

THEME = "ledger"

WIDTH = 1100

HEIGHT = 440

PainterType = TypeVar("PainterType", bound=type["Painter"])

PAINTERS: dict[str, "Painter"] = {}


class MissingFeature(RuntimeError):
    pass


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


class Painter(ABC):
    kind: ClassVar[str]
    unified: ClassVar[bool] = True

    @abstractmethod
    def draw(self, sp: ModuleType, figure: Figure) -> Any: ...

    def paint(self, sp: ModuleType, figure: Figure) -> Any:
        chart = self.draw(sp, figure).show_grid()

        if hasattr(chart, "nice_y_axis"):
            chart = chart.nice_y_axis()

        if not self.unified:
            return chart

        return chart.hover_unified(
            list(figure.x),
            figure.series,
            names=figure.names,
            notes=figure.notes,
            total=figure.total,
            sort="desc",
        )


@painter
class LinePainter(Painter):
    kind = "line"

    def draw(self, sp: ModuleType, figure: Figure) -> Any:
        return sp.multiline(
            figure.title,
            x_labels=list(figure.x),
            series=figure.series,
            series_names=figure.names,
            y_label=figure.unit,
            show_points=False,
            width=WIDTH,
            height=HEIGHT,
        )


@painter
class StackPainter(Painter):
    kind = "stacked"

    def draw(self, sp: ModuleType, figure: Figure) -> Any:
        return sp.area(
            figure.title,
            x_labels=list(figure.x),
            series=figure.series,
            series_names=figure.names,
            variant="stacked",
            y_label=figure.unit,
            width=WIDTH,
            height=HEIGHT,
        )


@painter
class BarPainter(Painter):
    kind = "bars"
    unified = False

    def draw(self, sp: ModuleType, figure: Figure) -> Any:
        return sp.bar(
            figure.title,
            labels=list(figure.x),
            values=figure.series[0],
            y_label=figure.unit,
            width=WIDTH,
            height=HEIGHT,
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
            return [self.write(figure) for figure in figures]
        finally:
            self.sp.reset_theme()

    def write(self, figure: Figure) -> Path:
        chart = PAINTERS[figure.kind].paint(self.sp, figure)
        path = self.folder / f"{figure.name}.html"
        path.write_text(str(chart), encoding="utf-8")

        return path
