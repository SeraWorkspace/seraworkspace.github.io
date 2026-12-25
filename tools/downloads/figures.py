from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import accumulate

from .clients import CLIENTS
from .history import History

PALETTE_SLOTS = 8

LABELS: dict[str, str] = {
    "with_mirrors": "With mirrors",
    "without_mirrors": "Without mirrors",
    "null": "Unknown / mirrors",
    "3": "Python 3",
    "Darwin": "macOS",
    "other": "Other",
}

NOTES: dict[str, str] = {
    "with_mirrors": (
        "Every file PyPI served, mirror syncs and clients without a user agent included."
    ),
    "without_mirrors": (
        "Without bandersnatch syncs and without clients that send no user agent."
    ),
    "null": (
        "No Python version in the user agent: repository caches and mirrors such as Nexus "
        "and Artifactory, browsers and crawlers, and python-requests scripts. "
        "pip and uv always send one."
    ),
}

SHORT: dict[str, str] = {
    "PyPI, installs by people": "PyPI people",
    "GitHub release assets": "GitHub",
    "VS Code Marketplace": "VS Code",
}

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
    total: bool = False
    unit: str = "Downloads"

    @property
    def names(self) -> list[str]:
        return [line.name for line in self.lines]

    @property
    def series(self) -> list[list[float]]:
        return [list(line.values) for line in self.lines]

    @property
    def notes(self) -> list[str]:
        return [line.note for line in self.lines]

    def rows(self, *, last: int = 30) -> list[tuple[str, list[float]]]:
        start = max(0, len(self.x) - last)
        newest = range(len(self.x) - 1, start - 1, -1)
        picked = range(len(self.x)) if self.kind == "bars" else newest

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


def pypistats(history: History, metric: str) -> tuple[str, ...]:
    days = history.days(metric)

    return calendar(days[0], days[-1]) if days else ()


@figure("pypi-overall")
def overall(history: History) -> Figure | None:
    x = pypistats(history, "pypi.overall")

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
        title="Daily PyPI downloads, with and without mirrors",
        caption=(
            "The two series pypistats.org draws. Most of the gap is mirror syncs "
            "and clients that send no user agent."
        ),
        kind="line",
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
) -> Figure | None:
    x = pypistats(history, metric)

    if not x:
        return None

    order = by_total(history, metric, first=("null",))
    lines = lines_for(history, metric, order=order, x=x)

    return Figure(
        name=name,
        title=title,
        caption=caption,
        kind="stacked",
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
        title="Daily PyPI downloads by Python major version",
        caption=(
            "Without bandersnatch syncs, as on pypistats.org. Unknown / mirrors is what "
            "pypistats.org calls null: no Python version was sent."
        ),
    )


@figure("pypi-python-minor")
def python_minor(history: History) -> Figure | None:
    return stacked(
        history,
        "pypi.python_minor",
        name="pypi-python-minor",
        title="Daily PyPI downloads by Python minor version",
        caption=(
            "pypistats.org labels the largest band null; here it is Unknown / mirrors. It is the "
            "downloads whose user agent carries no Python version: caches, mirrors, crawlers "
            "and scripts, not people running pip."
        ),
    )


@figure("pypi-system")
def system(history: History) -> Figure | None:
    return stacked(
        history,
        "pypi.system",
        name="pypi-system",
        title="Daily PyPI downloads by operating system",
        caption=(
            "Without bandersnatch syncs, as on pypistats.org. Unknown / mirrors is what "
            "pypistats.org calls null: no operating system was sent."
        ),
    )


@figure("pypi-clients")
def clients(history: History) -> Figure | None:
    days = history.days("pypi.clients")

    if not days:
        return None

    x = calendar(days[0], days[-1])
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
        title="Daily PyPI downloads by client",
        caption=(
            "Every PyPI download since the first release, sorted by the client that asked for it. "
            "Only the top band is people installing SeraPlot."
        ),
        kind="stacked",
        x=x,
        lines=lines,
        total=True,
    )


def registry_totals(history: History) -> list[tuple[str, int, str]]:
    people = sum(history.counts("pypi.clients").get("people", {}).values())
    npm = sum(history.counts("npm.daily").get("downloads", {}).values())
    github = sum(
        history.latest(metric) or 0
        for metric in history.snapshots
        if metric.startswith("github.")
    )

    return [
        ("PyPI, installs by people", people, "pip, uv, poetry and pdm outside CI and sweeps."),
        ("npm", npm, "Every tarball fetch, bots included: npm publishes no client breakdown."),
        ("GitHub release assets", github, "Wheels and native libraries attached to releases."),
        ("NuGet", history.latest("nuget.total") or 0, "Total downloads of every version."),
        ("VS Code Marketplace", history.latest("marketplace.installs") or 0, "Installs."),
    ]


@figure("registries")
def registries(history: History) -> Figure | None:
    totals = registry_totals(history)

    if not any(total for _, total, _ in totals):
        return None

    return Figure(
        name="registries",
        title="Downloads per registry",
        caption=(
            "PyPI counts only installs by people here; npm and GitHub count every fetch. "
            "Maven Central publishes no download counts."
        ),
        kind="bars",
        x=tuple(SHORT.get(name, name) for name, _, _ in totals),
        lines=(
            Line(
                key="total",
                name="Downloads",
                values=tuple(float(total) for _, total, _ in totals),
            ),
        ),
    )


@figure("cumulative")
def cumulative(history: History) -> Figure | None:
    days = sorted({*history.days("pypi.clients"), *history.days("npm.daily")})

    if not days:
        return None

    x = calendar(days[0], days[-1])
    clients_counts = history.counts("pypi.clients")
    npm_counts = history.counts("npm.daily").get("downloads", {})

    def running(per_day: Callable[[str], float]) -> tuple[float, ...]:
        return tuple(accumulate(per_day(day) for day in x))

    lines = (
        Line(
            key="pypi",
            name="PyPI, all files",
            values=running(lambda day: sum(c.get(day, 0) for c in clients_counts.values())),
            note="Mirrors, bots and people together.",
        ),
        Line(
            key="npm",
            name="npm",
            values=running(lambda day: npm_counts.get(day, 0)),
            note="Every tarball fetch.",
        ),
        Line(
            key="people",
            name="PyPI, people",
            values=running(lambda day: clients_counts.get("people", {}).get(day, 0)),
            note=CLIENTS["people"].note,
        ),
    )

    return Figure(
        name="cumulative",
        title="Cumulative downloads since the first release",
        caption="PyPI from the ClickPy public dataset, npm from the npm downloads API.",
        kind="line",
        x=x,
        lines=lines,
    )


def build_all(history: History) -> list[Figure]:
    made = (maker(history) for maker in FIGURES.values())

    return [item for item in made if item is not None]
