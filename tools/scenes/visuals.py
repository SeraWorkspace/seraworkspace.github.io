import json
import shutil
from collections.abc import Iterable
from dataclasses import dataclass, field
from importlib.metadata import version
from pathlib import Path

from packaging.version import Version
from PIL import Image

from collect.facts import Facts
from drawn import Drawn
from layout import Layout

from . import catalog, demos, gallery, hero, loops, methods, pulse, share, themes, tooling
from .encode import WebP
from .scene import Entry, Scene, chosen
from .studio import Studio

MODULES = (
    catalog,
    demos,
    gallery,
    hero,
    loops,
    methods,
    pulse,
    share,
    themes,
    tooling,
)


@dataclass(slots=True)
class Visuals:
    layout: Layout
    facts: Facts
    today: str = ""
    encoder: WebP = field(default_factory=WebP)

    @property
    def installed(self) -> str:
        return version("seraplot")

    @property
    def last(self) -> str:
        if not self.layout.images.exists():
            return ""

        return Drawn.load(self.layout.images).version

    def outdated(self) -> bool:
        return not self.last or Version(self.installed) > Version(self.last)

    def measure(self, scene: Scene, images: dict[str, str]) -> tuple[int, int]:
        pictures = [path for path in images.values() if path.endswith(".webp")]

        if not pictures:
            return scene.frame.width, scene.frame.height

        with Image.open(self.layout.rendered / pictures[0].lstrip("/")) as image:
            return image.size

    def manifest(self) -> dict[str, dict]:
        if not self.layout.visuals.exists():
            return {}

        return json.loads(self.layout.visuals.read_text(encoding="utf-8"))

    def write(self, records: dict[str, dict]) -> Path:
        ordered = dict(sorted(records.items(), key=lambda item: (item[1]["group"], item[0])))
        self.layout.visuals.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(ordered, indent=2)
        self.layout.visuals.write_text(text + "\n", encoding="utf-8", newline="\n")

        return self.layout.visuals

    def save(self, entries: Iterable[Entry]) -> Path:
        records = self.manifest()

        for entry in entries:
            records[entry.name] = entry.record()

        return self.write(records)

    def prune(self, groups: set[str], kept: set[str]) -> list[str]:
        records = self.manifest()
        stale = [
            name
            for name, record in records.items()
            if record["group"] in groups and name not in kept
        ]

        for name in stale:
            for path in records.pop(name)["images"].values():
                (self.layout.rendered / path.lstrip("/")).unlink(missing_ok=True)

        self.write(records)

        return stale

    def run(self, *, names: tuple[str, ...] = (), groups: tuple[str, ...] = ()) -> list[Entry]:
        entries: list[Entry] = []

        with Studio(self.layout.served) as studio:
            for order, scene in chosen(self.facts, names=names, groups=groups):
                images = scene.produce(studio, self.layout, self.encoder)
                width, height = self.measure(scene, images)
                entry = scene.entry(images, width=width, height=height, order=order)
                entries.append(entry)
                self.save((entry,))
                print(f"{scene.group:<10} {scene.key:<28} {width}x{height}")

        shutil.rmtree(self.layout.scratch, ignore_errors=True)

        if not names:
            covered = set(groups) or {entry.group for entry in entries}
            self.prune(covered, {entry.name for entry in entries})

        if not names and not groups:
            Drawn(updated=self.today, version=self.installed).save(self.layout.images)

        return entries
