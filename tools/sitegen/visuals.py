import json
import shutil
from collections.abc import Iterable
from dataclasses import dataclass, field
from importlib.metadata import version
from pathlib import Path

from PIL import Image

from . import catalog, demos, gallery, hero, loops, maps, methods, pulse, share, themes, tooling
from .encode import WebP
from .facts import Facts
from .scene import Entry, Paths, Scene, chosen
from .studio import Studio

MODULES = (
    catalog,
    demos,
    gallery,
    hero,
    loops,
    maps,
    methods,
    pulse,
    share,
    themes,
    tooling,
)


class VersionMismatch(RuntimeError):
    pass


@dataclass(slots=True)
class Visuals:
    paths: Paths
    facts: Facts
    encoder: WebP = field(default_factory=WebP)

    def check(self) -> str:
        installed = version("seraplot")
        expected = self.facts.value("release.version")

        if installed != expected:
            raise VersionMismatch(
                f"seraplot {installed} is installed, the facts describe {expected}"
            )

        return installed

    def measure(self, scene: Scene, images: dict[str, str]) -> tuple[int, int]:
        pictures = [path for path in images.values() if path.endswith(".webp")]

        if not pictures:
            return scene.frame.width, scene.frame.height

        with Image.open(self.paths.root / pictures[0].lstrip("/")) as image:
            return image.size

    def manifest(self) -> dict[str, dict]:
        if not self.paths.manifest.exists():
            return {}

        return json.loads(self.paths.manifest.read_text(encoding="utf-8"))

    def write(self, records: dict[str, dict]) -> Path:
        ordered = dict(sorted(records.items(), key=lambda item: (item[1]["group"], item[0])))
        self.paths.manifest.parent.mkdir(parents=True, exist_ok=True)
        self.paths.manifest.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")

        return self.paths.manifest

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
                (self.paths.root / path.lstrip("/")).unlink(missing_ok=True)

        self.write(records)

        return stale

    def run(self, *, names: tuple[str, ...] = (), groups: tuple[str, ...] = ()) -> list[Entry]:
        self.check()
        entries: list[Entry] = []

        with Studio(self.paths.root) as studio:
            for order, scene in chosen(self.facts, names=names, groups=groups):
                images = scene.produce(studio, self.paths, self.encoder)
                width, height = self.measure(scene, images)
                entry = scene.entry(images, width=width, height=height, order=order)
                entries.append(entry)
                self.save((entry,))
                print(f"{scene.group:<10} {scene.key:<28} {width}x{height}")

        shutil.rmtree(self.paths.scratch, ignore_errors=True)

        if not names:
            covered = set(groups) or {entry.group for entry in entries}
            self.prune(covered, {entry.name for entry in entries})

        return entries
