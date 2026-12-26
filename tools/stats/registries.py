from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar, TypeVar

from collect.downloads.clients import CLIENTS
from collect.downloads.history import History

RegistryType = TypeVar("RegistryType", bound=type["Registry"])

REGISTRIES: dict[str, "Registry"] = {}


def registry(cls: RegistryType) -> RegistryType:
    REGISTRIES[cls.key] = cls()

    return cls


@dataclass(frozen=True, slots=True)
class Split:
    key: str
    label: str
    url: str
    people: int
    bots: int
    unnamed: int
    method: str
    updated: str

    @property
    def total(self) -> int:
        return self.people + self.bots + self.unnamed


class Registry(ABC):
    key: ClassVar[str]
    label: ClassVar[str]
    source: ClassVar[str]
    home: ClassVar[str] = ""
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
            method=self.method,
            updated=history.as_of(self.source),
        )


@registry
class Pypi(Registry):
    key = "pypi"
    label = "PyPI"
    source = "clickpy"
    home = "pypi"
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
    method = "npm counts every fetch of the package and never says who made it."

    def total(self, history: History) -> int:
        return sum(history.counts("npm.daily").get("downloads", {}).values())


@registry
class GitHub(Registry):
    key = "github"
    label = "GitHub"
    source = "github"
    method = "GitHub counts every fetch of a release file, CI included, and never says who made it."

    def total(self, history: History) -> int:
        return sum(
            history.latest(metric) or 0
            for metric in history.snapshots
            if metric.startswith("github.")
        )


@registry
class Marketplace(Registry):
    key = "marketplace"
    label = "VS Code"
    source = "marketplace"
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
    method = "NuGet publishes one running total and never says who downloads."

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
