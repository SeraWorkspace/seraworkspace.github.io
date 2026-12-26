import json
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


class MissingFact(KeyError):
    pass


@dataclass(frozen=True, slots=True)
class Origin:
    label: str
    url: str


@dataclass(frozen=True, slots=True)
class Fact:
    key: str
    value: Any
    origin: Origin

    def record(self) -> dict[str, Any]:
        return {"value": self.value, "source": asdict(self.origin)}


@dataclass(slots=True)
class Facts:
    entries: dict[str, Fact] = field(default_factory=dict)

    def add(self, facts: Iterable[Fact]) -> "Facts":
        for fact in facts:
            self.entries.setdefault(fact.key, fact)

        return self

    def __contains__(self, key: str) -> bool:
        return key in self.entries

    def __iter__(self) -> Iterator[Fact]:
        return iter(self.entries.values())

    def fact(self, key: str) -> Fact:
        try:
            return self.entries[key]
        except KeyError as missing:
            raise MissingFact(f"fact `{key}` was not collected") from missing

    def value(self, key: str) -> Any:
        return self.fact(key).value

    def origin(self, key: str) -> Origin:
        return self.fact(key).origin

    def tree(self) -> dict[str, Any]:
        root: dict[str, Any] = {}

        for fact in self:
            node = root
            *parents, leaf = fact.key.split(".")

            for part in parents:
                node = node.setdefault(part, {})

            node[leaf] = fact.value

        return root

    def sources(self) -> dict[str, dict[str, str]]:
        return {fact.key: asdict(fact.origin) for fact in self}

    def save(self, path: Path) -> Path:
        payload = {fact.key: fact.record() for fact in sorted(self, key=lambda item: item.key)}
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, indent=2, ensure_ascii=False)
        path.write_text(text + "\n", encoding="utf-8", newline="\n")

        return path

    @classmethod
    def load(cls, path: Path) -> "Facts":
        payload = json.loads(path.read_text(encoding="utf-8"))

        return cls().add(
            Fact(key=key, value=entry["value"], origin=Origin(**entry["source"]))
            for key, entry in payload.items()
        )
