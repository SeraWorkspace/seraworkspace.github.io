import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    url: str
    organization: str
    repository: str
    source: str
    indexnow_key: str

    @property
    def docs(self) -> str:
        return f"{self.url}Sera-workspace/"

    @property
    def host(self) -> str:
        return self.url.split("/")[2]

    @property
    def key_file(self) -> str:
        return f"{self.indexnow_key}.txt"

    @classmethod
    def load(cls, path: Path) -> "Settings":
        return cls(**json.loads(path.read_text(encoding="utf-8")))


@dataclass(frozen=True, slots=True)
class Layout:
    root: Path

    @property
    def settings(self) -> Path:
        return self.root / "site" / "settings.json"

    @property
    def templates(self) -> Path:
        return self.root / "site" / "templates"

    @property
    def static(self) -> Path:
        return self.root / "site" / "static"

    @property
    def rendered(self) -> Path:
        return self.root / "rendered"

    @property
    def data(self) -> Path:
        return self.root / "data"

    @property
    def dist(self) -> Path:
        return self.root / "dist"

    @property
    def scratch(self) -> Path:
        return self.root / ".render"

    @property
    def visuals(self) -> Path:
        return self.data / "visuals.json"

    @property
    def facts(self) -> Path:
        return self.data / "facts.json"

    @property
    def downloads(self) -> Path:
        return self.data / "downloads.json"

    @property
    def community(self) -> Path:
        return self.data / "community.json"

    @property
    def drawn(self) -> Path:
        return self.data / "charts.json"

    @property
    def images(self) -> Path:
        return self.data / "images.json"

    @property
    def download_charts(self) -> Path:
        return self.rendered / "assets" / "downloads"

    @property
    def charts(self) -> Path:
        return self.rendered / "assets" / "charts"

    @property
    def videos(self) -> Path:
        return self.rendered / "assets" / "video"

    @property
    def share(self) -> Path:
        return self.rendered / "assets" / "og.png"

    @property
    def demos(self) -> Path:
        return self.rendered / "demos"

    @property
    def served(self) -> tuple[Path, ...]:
        return (self.scratch, self.rendered, self.static)

    def site(self, path: Path) -> str:
        return "/" + path.relative_to(self.rendered).as_posix()

    def shown(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()


HERE = Layout(root=Path(__file__).resolve().parent.parent)
