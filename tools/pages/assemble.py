import json
import shutil
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from collect.downloads.history import History
from layout import Layout, Settings
from stats.badges import publish
from stats.labels import draw

from .render import Site

INDEXNOW = "https://api.indexnow.org/indexnow"


@dataclass(frozen=True, slots=True)
class Assembly:
    layout: Layout
    settings: Settings
    site: Site

    def clean(self) -> None:
        shutil.rmtree(self.layout.dist, ignore_errors=True)
        self.layout.dist.mkdir(parents=True)

    def copy(self) -> None:
        for folder in (self.layout.static, self.layout.rendered):
            shutil.copytree(folder, self.layout.dist, dirs_exist_ok=True)

    def key(self) -> Path:
        path = self.layout.dist / self.settings.key_file
        path.write_text(self.settings.indexnow_key, encoding="utf-8", newline="\n")

        return path

    def run(self) -> list[Path]:
        self.clean()
        self.copy()

        history = History.load(self.layout.downloads)
        badges = self.layout.dist / "badges"

        return [
            *self.site.render(self.layout.dist),
            *publish(history, badges),
            *draw(self.site.facts, history, badges),
            self.key(),
        ]


def ping(settings: Settings, *, pages: tuple[str, ...]) -> int:
    payload = {
        "host": settings.host,
        "key": settings.indexnow_key,
        "keyLocation": settings.url + settings.key_file,
        "urlList": [settings.url + page for page in pages],
    }
    request = urllib.request.Request(
        INDEXNOW,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return response.status
