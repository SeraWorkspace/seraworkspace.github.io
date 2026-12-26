import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, TypeVar

from collect.downloads.history import History

from .registries import REGISTRIES, Totals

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
        path.write_text(text + "\n", encoding="utf-8", newline="\n")

        return path


@badge
@dataclass(frozen=True, slots=True)
class Downloads(Badge):
    name: ClassVar[str] = "downloads"
    label: ClassVar[str] = "installs by people (estimate)"
    color: ClassVar[str] = "brightgreen"

    def count(self) -> int:
        return Totals.of(self.history).people


@badge
@dataclass(frozen=True, slots=True)
class Installs(Badge):
    name: ClassVar[str] = "installs"
    label: ClassVar[str] = "pypi installs by people (estimate)"
    color: ClassVar[str] = "brightgreen"

    def count(self) -> int:
        return REGISTRIES["pypi"].people(self.history)


def publish(history: History, folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)

    return [kind(history=history).write(folder) for kind in BADGES.values()]
