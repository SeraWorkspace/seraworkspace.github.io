import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class Section:
    updated: str
    url: str
    value: Any


@dataclass(slots=True)
class Community:
    sections: dict[str, Section] = field(default_factory=dict)

    def __contains__(self, name: str) -> bool:
        return name in self.sections

    def value(self, name: str) -> Any:
        return self.sections[name].value

    def tree(self) -> dict[str, dict[str, Any]]:
        return {name: asdict(section) for name, section in sorted(self.sections.items())}

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(self.tree(), indent=2, ensure_ascii=False)
        path.write_text(text + "\n", encoding="utf-8", newline="\n")

        return path

    @classmethod
    def load(cls, path: Path) -> "Community":
        if not path.exists():
            return cls()

        payload = json.loads(path.read_text(encoding="utf-8"))

        return cls(sections={name: Section(**section) for name, section in payload.items()})
