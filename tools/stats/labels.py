from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from html import escape
from pathlib import Path

from collect.downloads.history import History
from collect.facts import Facts

from .badges import humanise
from .registries import Totals

NARROW = frozenset("fijlrtI.,:;|!'()[] -")

WIDE = frozenset("mwMW@%")

INK = "#ffffff"

SHADE = "#555555"


@dataclass(frozen=True, slots=True)
class Style:
    folder: str
    height: int
    size: float
    padding: int
    radius: int
    spacing: float
    upper: bool

    def shown(self, text: str) -> str:
        return text.upper() if self.upper else text

    def advance(self, letter: str) -> float:
        if letter in NARROW:
            return self.size * 0.42

        if letter in WIDE:
            return self.size * 0.95

        return self.size * (0.74 if letter.isupper() else 0.62)

    def width(self, text: str) -> int:
        letters = sum(self.advance(letter) + self.spacing for letter in self.shown(text))

        return round(letters)


FLAT = Style(
    folder="",
    height=20,
    size=11,
    padding=7,
    radius=3,
    spacing=0,
    upper=False,
)

LARGE = Style(
    folder="large",
    height=28,
    size=10,
    padding=12,
    radius=0,
    spacing=1.2,
    upper=True,
)

STYLES: tuple[Style, ...] = (FLAT, LARGE)


@dataclass(frozen=True, slots=True)
class Label:
    name: str
    label: str
    message: str
    color: str

    def cell(self, text: str, *, left: int, width: int, style: Style) -> str:
        baseline = round(style.height / 2 + style.size * 0.35, 1)

        return (
            f'<text x="{left + style.padding}" y="{baseline}" textLength="{width}"'
            f' lengthAdjust="spacingAndGlyphs">{escape(style.shown(text))}</text>'
        )

    def svg(self, style: Style) -> str:
        name_width = style.width(self.label)
        text_width = style.width(self.message)
        split = name_width + 2 * style.padding
        total = split + text_width + 2 * style.padding
        height = style.height
        title = escape(f"{self.label}: {self.message}")

        parts = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="{height}"'
            f' role="img" aria-label="{title}">',
            f"<title>{title}</title>",
            f'<clipPath id="r"><rect width="{total}" height="{height}"'
            f' rx="{style.radius}"/></clipPath>',
            '<g clip-path="url(#r)">',
            f'<rect width="{split}" height="{height}" fill="{SHADE}"/>',
            f'<rect x="{split}" width="{total - split}" height="{height}" fill="{self.color}"/>',
            "</g>",
            f'<g fill="{INK}" font-family="Verdana,Geneva,DejaVu Sans,sans-serif"'
            f' font-size="{style.size}">',
            self.cell(self.label, left=0, width=name_width, style=style),
            self.cell(self.message, left=split, width=text_width, style=style),
            "</g>",
            "</svg>",
        )

        return "\n".join(parts) + "\n"

    def write(self, folder: Path) -> Iterator[Path]:
        for style in STYLES:
            target = folder / style.folder
            target.mkdir(parents=True, exist_ok=True)

            path = target / f"{self.name}.svg"
            path.write_text(self.svg(style), encoding="utf-8", newline="\n")

            yield path


FIXED: tuple[Label, ...] = (
    Label("docs", "docs", "seraworkspace.github.io", "#2b4aa8"),
    Label("methods", "docs", "chart methods", "#2b4aa8"),
    Label("community", "community", "discussions", "#8a6a34"),
    Label("rust", "core", "Rust", "#b7410e"),
    Label("wasm", "web", "WebAssembly", "#654ff0"),
    Label("license", "license", "MIT", "#1f6fb2"),
    Label("engine", "engine", "SeraPlot", "#0f172a"),
    Label("platforms", "platforms", "Windows | macOS | Linux", "#3f4b63"),
)

PACKAGES: tuple[tuple[str, str, str, str], ...] = (
    ("pypi", "PyPI", "python", "#3776ab"),
    ("npm", "npm", "javascript", "#cb3837"),
    ("nuget", "NuGet", "csharp", "#512bd4"),
    ("maven", "Maven", "java", "#b85900"),
)

RELEASES: tuple[tuple[str, str, str, str], ...] = (
    ("release", "release", "release.version", "#1e3a8a"),
    ("desktop", "release", "companions.desktop", "#1e3a8a"),
    ("vscode", "vsix", "companions.vscode", "#4f46e5"),
)


def tagged(version: str) -> str:
    return "v" + version.removeprefix("v")


def packages(languages: list[Mapping[str, str]]) -> Iterator[Label]:
    versions = {language["id"]: language["version"] for language in languages}

    for name, label, language, color in PACKAGES:
        yield Label(name, label, tagged(versions[language]), color)


def labels(facts: Facts, history: History) -> Iterator[Label]:
    yield from FIXED
    yield from packages(facts.value("languages.list"))

    for name, label, key, color in RELEASES:
        if key in facts:
            yield Label(name, label, tagged(facts.value(key)), color)

    people = humanise(Totals.of(history).people)

    yield Label("downloads", "installs by people (estimate)", people, "#2e7d32")


def draw(facts: Facts, history: History, folder: Path) -> list[Path]:
    return [path for label in labels(facts, history) for path in label.write(folder)]
