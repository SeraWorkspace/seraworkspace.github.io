import json
import subprocess
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from community.model import Community
from downloads.history import History
from downloads.view import View
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup

from .facts import Facts
from .drawn import Drawn
from .highlight import colour
from .words import listing

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"

STYLES = Path(__file__).resolve().parents[2]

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
    root: Path
    facts: Facts
    templates: Path = TEMPLATES
    styles: Path = STYLES
    targets: tuple[Target, ...] = TARGETS
    required: tuple[str, ...] = REQUIRED_GROUPS
    manifest: Path | None = None
    data: Path | None = None
    visuals: dict[str, list[dict[str, Any]]] = field(default_factory=dict)

    def environment(self) -> Environment:
        environment = Environment(
            loader=FileSystemLoader(self.templates),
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
        environment.globals["stylesheet"] = self.stylesheet

        return environment

    def stylesheet(self, name: str) -> Markup:
        return Markup((self.styles / name).read_text(encoding="utf-8"))

    def load_visuals(self) -> dict[str, list[dict[str, Any]]]:
        path = self.manifest or self.root / "data" / "visuals.json"
        records = json.loads(path.read_text(encoding="utf-8"))
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

        for record in sorted(records.values(), key=lambda item: item.get("order", 0)):
            groups[record["group"]].append(record)

        missing = [group for group in self.required if not groups.get(group)]

        if missing:
            raise MissingVisual(f"no rendered visuals for {', '.join(missing)}")

        return dict(groups)

    def record(self, name: str) -> Path:
        return (self.data or self.root / "data") / name

    def updated(self) -> str:
        design = last_change(self.root, "tools/templates", "assets/site.css", "assets/site.js")

        return max(self.facts.value("release.date"), design)

    def context(self) -> dict[str, Any]:
        return {
            "facts": self.facts.tree(),
            "sources": self.facts.sources(),
            "visuals": self.visuals or self.load_visuals(),
            "updated": self.updated(),
            "downloads": View(history=History.load(self.record("downloads.json"))).context(),
            "drawn": Drawn.load(self.record("charts.json")),
            "images": Drawn.load(self.record("images.json")),
            "community": Community.load(self.record("community.json")).tree(),
        }

    def render(self) -> list[Path]:
        environment = self.environment()
        context = self.context()
        written: list[Path] = []

        for target in self.targets:
            html = environment.get_template(target.template).render(**context)
            path = self.root / target.output
            path.write_text(html, encoding="utf-8", newline="\n")
            written.append(path)

        return written
