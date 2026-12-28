import json
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup

from collect.community.model import Community
from collect.downloads.history import History
from collect.facts import Facts
from drawn import Drawn
from layout import Layout, Settings
from stats.view import View
from words import listing

from .highlight import colour

REQUIRED_GROUPS = (
    "hero",
    "gallery",
    "variants",
    "twins",
    "methods",
    "themes",
    "loops",
    "pulse",
    "demos",
    "tooling",
)


class MissingVisual(LookupError):
    pass


@dataclass(frozen=True, slots=True)
class Target:
    template: str
    output: str


TARGETS = (
    Target(template="index.html.j2", output="index.html"),
    Target(template="404.html.j2", output="404.html"),
    Target(template="downloads.html.j2", output="downloads.html"),
    Target(template="robots.txt.j2", output="robots.txt"),
    Target(template="sitemap-root.xml.j2", output="sitemap-root.xml"),
    Target(template="sitemap.xml.j2", output="sitemap.xml"),
)


def number(value: int | float) -> str:
    return f"{round(value):,}"


def percent(part: float, whole: float) -> str:
    return f"{part / whole:.1%}".removesuffix("%") if whole else "0"


def to_json(value: Any) -> Markup:
    text = json.dumps(value, ensure_ascii=False, indent=2)

    return Markup(text.replace("</", "<\\/"))


def last_change(root: Path, *paths: str) -> str:
    result = subprocess.run(
        ["git", "log", "-1", "--format=%cs", "--", *paths],
        cwd=root,
        capture_output=True,
        text=True,
    )

    return result.stdout.strip() if result.returncode == 0 else ""


@dataclass(slots=True)
class Site:
    layout: Layout
    settings: Settings
    facts: Facts
    targets: tuple[Target, ...] = TARGETS
    required: tuple[str, ...] = REQUIRED_GROUPS

    def environment(self) -> Environment:
        environment = Environment(
            loader=FileSystemLoader(self.layout.templates),
            undefined=StrictUndefined,
            autoescape=select_autoescape(("html", "xml", "j2")),
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
        )
        environment.filters["num"] = number
        environment.filters["pct"] = percent
        environment.filters["listing"] = listing
        environment.filters["json"] = to_json
        environment.filters["colour"] = colour
        environment.filters["weight"] = self.weight
        environment.globals["stylesheet"] = self.stylesheet

        return environment

    def weight(self, address: str) -> str:
        page = self.layout.rendered / address.lstrip("/")

        return f"{page.stat().st_size / 1024:.1f}"

    def stylesheet(self, name: str) -> Markup:
        return Markup((self.layout.static / name).read_text(encoding="utf-8"))

    def load_visuals(self) -> dict[str, list[dict[str, Any]]]:
        records = json.loads(self.layout.visuals.read_text(encoding="utf-8"))
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

        for record in sorted(records.values(), key=lambda item: item.get("order", 0)):
            groups[record["group"]].append(record)

        missing = [group for group in self.required if not groups.get(group)]

        if missing:
            raise MissingVisual(f"no rendered visuals for {', '.join(missing)}")

        return dict(groups)

    def updated(self) -> str:
        design = last_change(self.layout.root, "site")

        return max(self.facts.value("release.date"), design)

    def context(self) -> dict[str, Any]:
        return {
            "site": self.settings.url,
            "docs": self.settings.docs,
            "repo": self.settings.repository,
            "organization": self.settings.organization,
            "data": f"{self.settings.source}/blob/main/data/",
            "facts": self.facts.tree(),
            "sources": self.facts.sources(),
            "visuals": self.load_visuals(),
            "updated": self.updated(),
            "downloads": View(history=History.load(self.layout.downloads)).context(),
            "drawn": Drawn.load(self.layout.drawn),
            "images": Drawn.load(self.layout.images),
            "community": Community.load(self.layout.community).tree(),
        }

    def render(self, output: Path) -> list[Path]:
        environment = self.environment()
        context = self.context()
        written: list[Path] = []

        for target in self.targets:
            html = environment.get_template(target.template).render(**context)
            path = output / target.output
            path.write_text(html, encoding="utf-8", newline="\n")
            written.append(path)

        return written
