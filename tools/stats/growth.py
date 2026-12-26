from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import accumulate

from collect.downloads.history import History
from words import listing

from .figures import Figure, Line, calendar, figure
from .registries import REGISTRIES, Totals

Running = Mapping[str, int]


@dataclass(frozen=True, slots=True)
class Curve:
    key: str
    registry: str
    totals: Running
    counted: bool

    @property
    def first(self) -> str:
        return min(self.totals)

    @property
    def last(self) -> str:
        return max(self.totals)

    @property
    def label(self) -> str:
        return REGISTRIES[self.registry].label

    def line(self, x: Iterable[str]) -> Line:
        return Line(
            key=self.key,
            name=self.label,
            values=tuple(self.totals.get(day) for day in x),
        )


def added_up(history: History, metric: str, *categories: str) -> Running:
    counts = history.counts(metric)
    picked = [counts[category] for category in categories or counts if category in counts]
    days = sorted({day for per_day in picked for day in per_day})

    if not days:
        return {}

    x = calendar(days[0], days[-1])

    return dict(zip(x, accumulate(sum(per_day.get(day, 0) for per_day in picked) for day in x)))


def readings(history: History, *metrics: str) -> Running:
    found = [history.snapshot(metric) for metric in metrics if history.snapshot(metric)]

    if not found:
        return {}

    shared = set.intersection(*(set(values) for values in found))

    return {day: sum(values[day] for values in found) for day in sorted(shared)}


def everyone(history: History) -> list[Curve]:
    github = [metric for metric in history.snapshots if metric.startswith("github.")]
    marketplace = ("marketplace.installs", "marketplace.downloads")

    curves = (
        Curve("pypi", "pypi", added_up(history, "pypi.clients"), counted=True),
        Curve("npm", "npm", added_up(history, "npm.daily"), counted=True),
        Curve("jsdelivr", "jsdelivr", added_up(history, "jsdelivr.daily"), counted=True),
        Curve("github", "github", readings(history, *github), counted=False),
        Curve("marketplace", "marketplace", readings(history, *marketplace), counted=False),
        Curve("nuget", "nuget", readings(history, "nuget.total"), counted=False),
    )

    return [curve for curve in curves if curve.totals]


def people(history: History) -> list[Curve]:
    curves = (
        Curve(
            "people-pypi",
            "pypi",
            added_up(history, "pypi.clients", "people"),
            counted=True,
        ),
        Curve(
            "people-marketplace",
            "marketplace",
            readings(history, "marketplace.installs"),
            counted=False,
        ),
    )

    return [curve for curve in curves if curve.totals]


def started(curves: list[Curve]) -> str:
    late = [curve for curve in curves if not curve.counted]

    if not late:
        return ""

    first = min(curve.first for curve in late)
    names = listing([curve.label for curve in late])
    verb, whose = ("publishes", "its") if len(late) == 1 else ("publish", "their")

    return f"{names} only {verb} a total, so {whose} line starts at our first reading, {first}."


def drawing(
    name: str,
    curves: list[Curve],
    *,
    title: str,
    caption: str,
    layout: str = "half",
) -> Figure | None:
    if not curves:
        return None

    first = min(curve.first for curve in curves)
    last = max(curve.last for curve in curves)
    x = calendar(first, last)

    return Figure(
        name=name,
        title=title,
        caption=caption,
        kind="line",
        layout=layout,
        x=x,
        lines=tuple(curve.line(x) for curve in curves),
    )


@figure("growth-everyone")
def growth_everyone(history: History) -> Figure | None:
    curves = everyone(history)

    return drawing(
        "growth-everyone",
        curves,
        title="Everyone: running total since the first release",
        caption=f"Mirrors, bots, CI and people together. {started(curves)}".strip(),
        layout="wide",
    )


@figure("growth-close")
def growth_close(history: History) -> Figure | None:
    curves = [curve for curve in everyone(history) if curve.key != "pypi"]

    return drawing(
        "growth-close",
        curves,
        title="Everyone, without PyPI",
        caption="The same lines on their own scale, since PyPI mirrors flatten them above.",
    )


@figure("growth-people")
def growth_people(history: History) -> Figure | None:
    curves = people(history)
    told = {curve.registry for curve in curves}
    missing = [split for split in Totals.of(history).splits if split.key not in told]
    silent = listing([split.label for split in missing if not split.known])
    partial = listing([split.label for split in missing if split.known])

    reasons = (
        f"{silent} never say who downloads, so they have no line." if silent else "",
        f"{partial} give an estimate of the total only: see the table." if partial else "",
    )

    return drawing(
        "growth-people",
        curves,
        title="People only: running total of installs",
        caption=" ".join(filter(None, (*reasons, started(curves)))),
    )
