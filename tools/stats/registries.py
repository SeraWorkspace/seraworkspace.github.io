from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar, TypeVar

from collect.downloads.clients import CLIENTS, NUGET_WINDOW_DAYS
from collect.downloads.estimates import apart
from collect.downloads.history import History

RegistryType = TypeVar("RegistryType", bound=type["Registry"])

REGISTRIES: dict[str, "Registry"] = {}


def registry(cls: RegistryType) -> RegistryType:
    REGISTRIES[cls.key] = cls()

    return cls


COUNTED = "Counted"

ESTIMATED = "Estimated"

NOT_KNOWN = "Not known"


def latest_sum(history: History, prefix: str) -> int:
    return sum(
        history.latest(metric) or 0 for metric in history.snapshots if metric.startswith(prefix)
    )


@dataclass(frozen=True, slots=True)
class Split:
    key: str
    label: str
    url: str
    people: int
    bots: int
    unnamed: int
    basis: str
    method: str
    updated: str

    @property
    def known(self) -> bool:
        return self.basis != NOT_KNOWN

    @property
    def total(self) -> int:
        return self.people + self.bots + self.unnamed


class Registry(ABC):
    key: ClassVar[str]
    label: ClassVar[str]
    source: ClassVar[str]
    home: ClassVar[str] = ""
    basis: ClassVar[str] = NOT_KNOWN
    method: ClassVar[str]

    def people(self, history: History) -> int:
        return 0

    def bots(self, history: History) -> int:
        return 0

    @abstractmethod
    def total(self, history: History) -> int: ...

    def split(self, history: History) -> Split | None:
        total = self.total(history)

        if not total:
            return None

        people = self.people(history)
        bots = self.bots(history)
        stamp = history.sources.get(self.home or self.source)

        return Split(
            key=self.key,
            label=self.label,
            url=stamp.url if stamp else "",
            people=people,
            bots=bots,
            unnamed=total - people - bots,
            basis=self.basis,
            method=self.method,
            updated=history.as_of(self.source),
        )


@registry
class Pypi(Registry):
    key = "pypi"
    label = "PyPI"
    source = "clickpy"
    home = "pypi"
    basis = ESTIMATED
    method = (
        "PyPI logs the program behind every download. pip, uv, poetry and pdm outside CI and "
        "outside version sweeps count as people; mirrors, crawlers, scripts, CI and requests "
        "that name no program count as mirrors and bots. The estimate leans low: someone who tried "
        "every version is left out."
    )

    @staticmethod
    def clients(history: History) -> dict[str, int]:
        counts = history.counts("pypi.clients")

        return {key: sum(counts.get(key, {}).values()) for key in CLIENTS}

    def total(self, history: History) -> int:
        return sum(self.clients(history).values())

    def people(self, history: History) -> int:
        clients = self.clients(history)

        return sum(clients[key] for key, client in CLIENTS.items() if client.person)

    def bots(self, history: History) -> int:
        return self.total(history) - self.people(history)


@registry
class Npm(Registry):
    key = "npm"
    label = "npm"
    source = "npm"
    method = (
        "npm counts every fetch of the package and never says who made it. The count jumps after "
        "each release and, on many days, is one fetch of every version ever published: mirrors "
        "and scanners. What is left on the latest version is no more than small packages in "
        "general get, so nothing here can be called a person."
    )

    def total(self, history: History) -> int:
        return sum(history.counts("npm.daily").get("downloads", {}).values())


@registry
class JsDelivr(Registry):
    key = "jsdelivr"
    label = "jsDelivr"
    source = "jsdelivr"
    method = (
        "jsDelivr serves the npm package to web pages. A hit is a file loaded by a page or a "
        "crawler, not an install. unpkg does the same and publishes no count."
    )

    def total(self, history: History) -> int:
        return sum(history.counts("jsdelivr.daily").get("hits", {}).values())


@registry
class GitHub(Registry):
    key = "github"
    label = "GitHub"
    source = "github"
    basis = ESTIMATED
    method = (
        "GitHub counts every fetch of a release file and never says who made it. Indexers take "
        "each file of a release the same number of times, so the most common count in a release "
        "is background. Only installers and archives fetched more often than that count, and "
        "only for the busiest release of each repository, since an update is not a new person. "
        "Python wheels and engine files never count: Sera Desktop and CI fetch them on their own."
    )

    def people(self, history: History) -> int:
        return latest_sum(history, "people.github.")

    def total(self, history: History) -> int:
        return latest_sum(history, "github.")


@registry
class Marketplace(Registry):
    key = "marketplace"
    label = "VS Code"
    source = "marketplace"
    basis = COUNTED
    method = (
        "The VS Code Marketplace counts installs made from the editor, which count as people, "
        "apart from downloads of the extension file, which name nobody."
    )

    def people(self, history: History) -> int:
        return history.latest("marketplace.installs") or 0

    def total(self, history: History) -> int:
        return self.people(history) + (history.latest("marketplace.downloads") or 0)


@registry
class NuGet(Registry):
    key = "nuget"
    label = "NuGet"
    source = "nuget"
    basis = ESTIMATED
    method = (
        "NuGet names the program behind the downloads of the last six weeks. Visual Studio, "
        "dotnet, nuget and Paket count as people; named mirrors, scanners and scripts count as "
        "bots. Browsers, requests with no name and NuGet clients older than .NET 6 are not told "
        "apart. Reports that overlap are never added together, and earlier downloads stay "
        "unknown, so the estimate leans low. NuGet does not flag CI."
    )

    def people(self, history: History) -> int:
        return apart(history.snapshot("people.nuget"), days=NUGET_WINDOW_DAYS)

    def bots(self, history: History) -> int:
        return apart(history.snapshot("bots.nuget"), days=NUGET_WINDOW_DAYS)

    def total(self, history: History) -> int:
        return history.latest("nuget.total") or 0


@dataclass(frozen=True, slots=True)
class Totals:
    splits: tuple[Split, ...]

    @classmethod
    def of(cls, history: History) -> "Totals":
        made = (kind.split(history) for kind in REGISTRIES.values())
        found = [split for split in made if split is not None]

        return cls(splits=tuple(sorted(found, key=lambda split: -split.total)))

    @property
    def every(self) -> int:
        return sum(split.total for split in self.splits)

    @property
    def people(self) -> int:
        return sum(split.people for split in self.splits)

    @property
    def bots(self) -> int:
        return sum(split.bots for split in self.splits)

    @property
    def unnamed(self) -> int:
        return sum(split.unnamed for split in self.splits)
