from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import accumulate

from collect.downloads.clients import CLIENTS
from collect.downloads.history import History

PALETTE_SLOTS = 8

TABLE_DAYS = 30

LABELS: dict[str, str] = {
    "with_mirrors": "With mirrors",
    "without_mirrors": "Without mirrors",
    "null": "Not sent",
    "3": "Python 3",
    "Darwin": "macOS",
    "unknown": "Not sent",
    "other": "Other",
}

NOTES: dict[str, str] = {
    "with_mirrors": "Every file PyPI served, mirror syncs included.",
    "without_mirrors": "Without mirror syncs and without clients that name no program.",
    "null": (
        "No Python version in the request: repository caches, browsers, crawlers and scripts. "
        "pip and uv always send one."
    ),
}

CATEGORICAL: frozenset[str] = frozenset(
    {
        "bars",
        "rows",
        "stacked-bars",
        "stacked-rows",
    }
)

FigureMaker = Callable[[History], "Figure | None"]

FIGURES: dict[str, FigureMaker] = {}


@dataclass(frozen=True, slots=True)
class Line:
    key: str
    name: str
    values: tuple[float, ...]
    note: str = ""

    @property
    def total(self) -> float:
        return sum(self.values)


@dataclass(frozen=True, slots=True)
class Figure:
    name: str
    title: str
    caption: str
    kind: str
    x: tuple[str, ...]
    lines: tuple[Line, ...]
    layout: str = "half"
    total: bool = False
    unit: str = "Downloads"
    axis: str = "Day"

    @property
    def categorical(self) -> bool:
        return self.kind in CATEGORICAL

    @property
    def names(self) -> list[str]:
        return [line.name for line in self.lines]

    @property
    def series(self) -> list[list[float]]:
        return [list(line.values) for line in self.lines]

    @property
    def notes(self) -> list[str]:
        return [line.note for line in self.lines]

    def rows(self, *, last: int = TABLE_DAYS) -> list[tuple[str, list[float]]]:
        start = max(0, len(self.x) - last)
        newest = range(len(self.x) - 1, start - 1, -1)
        picked = range(len(self.x)) if self.categorical else newest

        return [(self.x[i], [line.values[i] for line in self.lines]) for i in picked]


def figure(name: str) -> Callable[[FigureMaker], FigureMaker]:
    def register(maker: FigureMaker) -> FigureMaker:
        FIGURES[name] = maker

        return maker

    return register


def calendar(first: str, last: str) -> tuple[str, ...]:
    start = date.fromisoformat(first)
    span = (date.fromisoformat(last) - start).days

    return tuple((start + timedelta(days=offset)).isoformat() for offset in range(span + 1))


def days_of(history: History, *metrics: str) -> tuple[str, ...]:
    days = sorted({day for metric in metrics for day in history.days(metric)})

    return calendar(days[0], days[-1]) if days else ()


def label(category: str) -> str:
    return LABELS.get(category, category)


def lines_for(
    history: History,
    metric: str,
    *,
    order: Iterable[str],
    x: tuple[str, ...],
) -> list[Line]:
    counts = history.counts(metric)

    return [
        Line(
            key=category,
            name=label(category),
            values=tuple(float(counts.get(category, {}).get(day, 0)) for day in x),
            note=NOTES.get(category, ""),
        )
        for category in order
    ]


def by_total(history: History, metric: str, *, first: Iterable[str] = ()) -> list[str]:
    counts = history.counts(metric)
    leading = [category for category in first if category in counts]
    rest = sorted(
        (category for category in counts if category not in leading),
        key=lambda category: -sum(counts[category].values()),
    )

    return leading + rest


def fold(lines: list[Line], *, slots: int = PALETTE_SLOTS) -> tuple[Line, ...]:
    if len(lines) <= slots:
        return tuple(lines)

    kept, folded = lines[: slots - 1], lines[slots - 1 :]
    merged = tuple(sum(values) for values in zip(*(line.values for line in folded)))
    names = ", ".join(line.name for line in folded)

    return (*kept, Line(key="other", name=label("other"), values=merged, note=names))


@figure("pypi-overall")
def overall(history: History) -> Figure | None:
    x = days_of(history, "pypi.overall")

    if not x:
        return None

    lines = lines_for(
        history,
        "pypi.overall",
        order=("with_mirrors", "without_mirrors"),
        x=x,
    )

    return Figure(
        name="pypi-overall",
        title="PyPI per day, with and without mirrors",
        caption="Most of the gap is mirrors that copy every new release.",
        kind="line",
        layout="wide",
        x=x,
        lines=tuple(lines),
    )


def stacked(
    history: History,
    metric: str,
    *,
    name: str,
    title: str,
    caption: str,
    layout: str = "half",
) -> Figure | None:
    x = days_of(history, metric)

    if not x:
        return None

    order = by_total(history, metric, first=("null",))
    lines = lines_for(history, metric, order=order, x=x)

    return Figure(
        name=name,
        title=title,
        caption=caption,
        kind="stacked",
        layout=layout,
        x=x,
        lines=fold(lines),
        total=True,
    )


@figure("pypi-python-major")
def python_major(history: History) -> Figure | None:
    return stacked(
        history,
        "pypi.python_major",
        name="pypi-python-major",
        title="PyPI per day, by Python major version",
        caption="Mirror syncs left out. Not sent means no Python version came with the request.",
    )


@figure("pypi-system")
def system(history: History) -> Figure | None:
    return stacked(
        history,
        "pypi.system",
        name="pypi-system",
        title="PyPI per day, by operating system",
        caption="Mirror syncs left out. Not sent means no system came with the request.",
    )


@figure("pypi-python-minor")
def python_minor(history: History) -> Figure | None:
    return stacked(
        history,
        "pypi.python_minor",
        name="pypi-python-minor",
        title="PyPI per day, by Python version",
        caption=(
            "Mirror syncs left out. The largest band sent no Python version, which pip and uv "
            "always do: caches, crawlers and scripts."
        ),
        layout="wide",
    )


@figure("pypi-clients")
def clients(history: History) -> Figure | None:
    x = days_of(history, "pypi.clients")

    if not x:
        return None

    counts = history.counts("pypi.clients")
    lines = tuple(
        Line(
            key=client.key,
            name=client.label,
            values=tuple(float(counts.get(client.key, {}).get(day, 0)) for day in x),
            note=client.note,
        )
        for client in CLIENTS.values()
    )

    return Figure(
        name="pypi-clients",
        title="PyPI per day, by who asked for the file",
        caption=(
            "Every PyPI download since the first release. "
            "Only the top band is people installing SeraPlot."
        ),
        kind="stacked",
        layout="wide",
        x=x,
        lines=lines,
        total=True,
    )


@figure("cumulative")
def cumulative(history: History) -> Figure | None:
    x = days_of(history, "pypi.clients", "npm.daily")

    if not x:
        return None

    pypi = history.counts("pypi.clients")
    npm = history.counts("npm.daily").get("downloads", {})

    def running(per_day: Callable[[str], float]) -> tuple[float, ...]:
        return tuple(accumulate(per_day(day) for day in x))

    lines = (
        Line(
            key="pypi",
            name="PyPI, everyone",
            values=running(lambda day: sum(counts.get(day, 0) for counts in pypi.values())),
            note="Mirrors, bots and people together.",
        ),
        Line(
            key="npm",
            name="npm, everyone",
            values=running(lambda day: npm.get(day, 0)),
            note="Every fetch of the package.",
        ),
        Line(
            key="people",
            name="PyPI, people",
            values=running(lambda day: pypi.get("people", {}).get(day, 0)),
            note=CLIENTS["people"].note,
        ),
    )

    return Figure(
        name="cumulative",
        title="Running total since the first release",
        caption=(
            "Only PyPI and npm publish a count per day. The other registries publish a running "
            "total, so they have no curve here."
        ),
        kind="line",
        layout="wide",
        x=x,
        lines=lines,
    )
