import json
from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class Stamp:
    updated: str
    url: str


@dataclass(slots=True)
class History:
    updated: str = ""
    daily: dict[str, dict[str, dict[str, int]]] = field(default_factory=dict)
    snapshots: dict[str, dict[str, int]] = field(default_factory=dict)
    facts: dict[str, Any] = field(default_factory=dict)
    sources: dict[str, Stamp] = field(default_factory=dict)

    def counts(self, metric: str) -> dict[str, dict[str, int]]:
        return self.daily.get(metric, {})

    def days(self, metric: str) -> list[str]:
        found = {day for counts in self.counts(metric).values() for day in counts}

        return sorted(found)

    def snapshot(self, metric: str) -> dict[str, int]:
        return self.snapshots.get(metric, {})

    def latest(self, metric: str) -> int | None:
        values = self.snapshot(metric)

        return values[max(values)] if values else None

    def as_of(self, source: str) -> str:
        stamp = self.sources.get(source)

        return stamp.updated if stamp else self.updated

    def apply(self, records: Iterable["Record"]) -> "History":
        for record in records:
            record.apply(self)

        return self

    def payload(self) -> dict[str, Any]:
        return {
            "updated": self.updated,
            "sources": {name: asdict(stamp) for name, stamp in sorted(self.sources.items())},
            "daily": {
                metric: {
                    category: dict(sorted(counts.items()))
                    for category, counts in sorted(categories.items())
                }
                for metric, categories in sorted(self.daily.items())
            },
            "snapshots": {
                metric: dict(sorted(values.items()))
                for metric, values in sorted(self.snapshots.items())
            },
            "facts": dict(sorted(self.facts.items())),
        }

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(self.payload(), indent=1, ensure_ascii=False)
        path.write_text(text + "\n", encoding="utf-8", newline="\n")

        return path

    @classmethod
    def load(cls, path: Path) -> "History":
        if not path.exists():
            return cls()

        payload = json.loads(path.read_text(encoding="utf-8"))
        stamps = payload.get("sources", {})

        return cls(
            updated=payload.get("updated", ""),
            daily=payload.get("daily", {}),
            snapshots=payload.get("snapshots", {}),
            facts=payload.get("facts", {}),
            sources={name: Stamp(**stamp) for name, stamp in stamps.items()},
        )


class Record(ABC):
    @abstractmethod
    def apply(self, history: History) -> None: ...


@dataclass(frozen=True, slots=True)
class Daily(Record):
    metric: str
    category: str
    counts: Mapping[str, int]
    replace: bool = False

    def apply(self, history: History) -> None:
        categories = history.daily.setdefault(self.metric, {})

        if self.replace:
            categories[self.category] = {}

        stored = categories.setdefault(self.category, {})
        stored.update({day: int(count) for day, count in self.counts.items()})


@dataclass(frozen=True, slots=True)
class Drop(Record):
    metric: str

    def apply(self, history: History) -> None:
        history.daily.pop(self.metric, None)


@dataclass(frozen=True, slots=True)
class Snapshot(Record):
    metric: str
    day: str
    total: int

    def apply(self, history: History) -> None:
        history.snapshots.setdefault(self.metric, {})[self.day] = int(self.total)


@dataclass(frozen=True, slots=True)
class Fact(Record):
    key: str
    value: Any

    def apply(self, history: History) -> None:
        history.facts[self.key] = self.value


@dataclass(frozen=True, slots=True)
class Checked(Record):
    source: str
    stamp: Stamp

    def apply(self, history: History) -> None:
        history.sources[self.source] = self.stamp
