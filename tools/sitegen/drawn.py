import json
from dataclasses import asdict, dataclass
from pathlib import Path

from packaging.version import Version


@dataclass(frozen=True, slots=True)
class Drawn:
    updated: str
    version: str

    @property
    def released(self) -> bool:
        return not Version(self.version).is_devrelease

    @property
    def commit(self) -> str:
        return (Version(self.version).local or "").removeprefix("g")

    @property
    def label(self) -> str:
        if self.released:
            return f"seraplot {self.version}"

        build = f", build {self.commit}" if self.commit else ""

        return f"the development version of seraplot{build}"

    def save(self, path: Path) -> Path:
        path.write_text(json.dumps(asdict(self)) + "\n", encoding="utf-8", newline="\n")

        return path

    @classmethod
    def load(cls, path: Path) -> "Drawn":
        return cls(**json.loads(path.read_text(encoding="utf-8")))
