from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from collect.downloads.clients import CLIENTS
from collect.downloads.history import History

from .catalog import build_all
from .charts import COMPACT, FOLDER, Canvas, canvas_of, file_name
from .figures import Figure
from .registries import Totals


@dataclass(frozen=True, slots=True)
class Group:
    key: str
    label: str
    title: str
    lead: str
    figures: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Chart:
    figure: Figure

    @property
    def canvas(self) -> Canvas:
        return canvas_of(self.figure, self.figure.layout)

    @property
    def compact(self) -> Canvas:
        return canvas_of(self.figure, COMPACT)

    @property
    def href(self) -> str:
        return f"/{FOLDER}/{file_name(self.figure)}"

    @property
    def compact_href(self) -> str:
        return f"/{FOLDER}/{file_name(self.figure, compact=True)}"


JOINED: tuple[str, ...] = ("registries", "registries-filtered")

GROUPS: tuple[Group, ...] = (
    Group(
        key="clients",
        label="Who downloads",
        title="Mirrors, crawlers and CI, then people",
        lead=(
            "PyPI logs the program behind each download since the first release, so its count can "
            "be taken apart day by day."
        ),
        figures=("pypi-clients",),
    ),
    Group(
        key="pypi",
        label="PyPI per day",
        title="What PyPI serves each day",
        lead="Every file PyPI served, then the same days by Python version and by system.",
        figures=("pypi-overall", "pypi-python-minor", "pypi-python-major", "pypi-system"),
    ),
    Group(
        key="history",
        label="Since the start",
        title="How the totals grew",
        lead="Everyone first, mirrors and bots included. Then only the installs that look like people.",
        figures=("growth-everyone", "growth-close", "growth-people"),
    ),
    Group(
        key="people",
        label="People",
        title="Who installs SeraPlot, and which version",
        lead="Mirrors, bots and CI left out: installs by people on PyPI.",
        figures=("countries", "systems", "versions"),
    ),
)


@dataclass(frozen=True, slots=True)
class View:
    history: History

    def charts(self, names: tuple[str, ...]) -> list[Chart]:
        found = {figure.name: figure for figure in build_all(self.history)}

        return [Chart(figure=found[name]) for name in names if name in found]

    def groups(self) -> Iterator[dict[str, Any]]:
        for group in GROUPS:
            charts = self.charts(group.figures)

            if charts:
                yield {"about": group, "charts": charts}

    def clients(self) -> list[dict[str, Any]]:
        counts = self.history.counts("pypi.clients")

        return [
            {"about": client, "total": sum(counts.get(client.key, {}).values())}
            for client in CLIENTS.values()
        ]

    def context(self) -> dict[str, Any]:
        return {
            "totals": Totals.of(self.history),
            "joined": self.charts(JOINED),
            "groups": list(self.groups()),
            "clients": self.clients(),
            "private": self.history.facts.get("maven", {}),
            "private_url": self.history.sources["maven"].url
            if "maven" in self.history.sources
            else "",
            "updated": self.history.updated,
        }
