import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, TypeVar

from .figures import registry_totals
from .history import History
from .page import Estimate

BadgeType = TypeVar("BadgeType", bound=type["Badge"])

BADGES: dict[str, type["Badge"]] = {}

SCHEMA_VERSION = 1

SUFFIXES: tuple[str, ...] = ("", "k", "M", "B")


def badge(cls: BadgeType) -> BadgeType:
    BADGES[cls.name] = cls

    return cls


def humanise(count: int) -> str:
    scaled = float(count)

    for suffix in SUFFIXES:
        if round(scaled, 1) < 1000 or suffix == SUFFIXES[-1]:
            break

        scaled /= 1000

    return f"{f'{scaled:.1f}'.removesuffix('.0')}{suffix}"


@dataclass(frozen=True, slots=True)
class Badge(ABC):
    name: ClassVar[str]
    label: ClassVar[str]
    color: ClassVar[str]

    history: History

    @abstractmethod
    def count(self) -> int: ...

    def payload(self) -> dict[str, int | str]:
        return {
            "schemaVersion": SCHEMA_VERSION,
            "label": self.label,
            "message": humanise(self.count()),
            "color": self.color,
        }

    def write(self, folder: Path) -> Path:
        path = folder / f"{self.name}.json"
        text = json.dumps(self.payload(), ensure_ascii=False)
        path.write_text(text + "\n", encoding="utf-8")

        return path


@badge
@dataclass(frozen=True, slots=True)
class Downloads(Badge):
    name: ClassVar[str] = "downloads"
    label: ClassVar[str] = "downloads"
    color: ClassVar[str] = "blue"

    def count(self) -> int:
        pypi = Estimate.of(self.history).every
        others = registry_totals(self.history)[1:]

        return pypi + sum(total for _, total, _ in others)


@badge
@dataclass(frozen=True, slots=True)
class Installs(Badge):
    name: ClassVar[str] = "installs"
    label: ClassVar[str] = "pypi installs by people"
    color: ClassVar[str] = "brightgreen"

    def count(self) -> int:
        return Estimate.of(self.history).people


def publish(history: History, folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)

    return [kind(history=history).write(folder) for kind in BADGES.values()]
