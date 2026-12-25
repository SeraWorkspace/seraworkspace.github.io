from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jinja2 import ChoiceLoader, Environment, FileSystemLoader, StrictUndefined, select_autoescape
from sitegen.facts import Facts
from sitegen.render import listing, to_json

from .charts import HEIGHT, WIDTH
from .clients import CLIENTS
from .figures import Figure, registry_totals
from .history import History

HERE = Path(__file__).resolve().parent

SITE_TEMPLATES = HERE.parent / "templates"

SECTIONS: dict[str, tuple[str, ...]] = {
    "pypistats": ("pypi-overall", "pypi-python-major", "pypi-python-minor", "pypi-system"),
    "clients": ("pypi-clients",),
    "registries": ("registries", "cumulative"),
}


def number(value: int | float) -> str:
    return f"{round(value):,}"


def share(part: float, whole: float) -> str:
    return f"{100 * part / whole:.1f}" if whole else "0"


@dataclass(frozen=True, slots=True)
class Tile:
    value: str
    label: str
    note: str


@dataclass(frozen=True, slots=True)
class Estimate:
    every: int
    bots: int
    unsure: int
    people: int
    served: int
    synced: int
    versionless: int
    days: int

    @classmethod
    def of(cls, history: History) -> "Estimate":
        counts = history.counts("pypi.clients")
        totals = {key: sum(counts.get(key, {}).values()) for key in CLIENTS}
        unsure = totals["ci"] + totals["sweep"]
        people = totals["people"]
        overall = history.counts("pypi.overall")
        served = sum(overall.get("with_mirrors", {}).values())
        unsynced = sum(overall.get("without_mirrors", {}).values())
        versionless = sum(history.counts("pypi.python_major").get("null", {}).values())

        return cls(
            every=sum(totals.values()),
            bots=sum(totals.values()) - unsure - people,
            unsure=unsure,
            people=people,
            served=served,
            synced=served - unsynced,
            versionless=versionless,
            days=len(history.days("pypi.overall")),
        )

    def percent(self, part: int, whole: int | None = None) -> str:
        return share(part, self.every if whole is None else whole)

    @property
    def unsynced(self) -> int:
        return self.served - self.synced


@dataclass(frozen=True, slots=True)
class Chart:
    figure: Figure
    href: str
    width: int = WIDTH
    height: int = HEIGHT


@dataclass(frozen=True, slots=True)
class Page:
    root: Path
    history: History
    figures: list[Figure]
    folder: str = "assets/downloads"
    output: str = "downloads.html"

    def environment(self) -> Environment:
        environment = Environment(
            loader=ChoiceLoader(
                [
                    FileSystemLoader(HERE / "templates"),
                    FileSystemLoader(SITE_TEMPLATES),
                ]
            ),
            undefined=StrictUndefined,
            autoescape=select_autoescape(("html", "j2")),
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
        )
        environment.filters["num"] = number
        environment.filters["listing"] = listing
        environment.filters["json"] = to_json

        return environment

    def clients(self) -> dict[str, int]:
        counts = self.history.counts("pypi.clients")

        return {key: sum(counts.get(key, {}).values()) for key in CLIENTS}

    def tiles(self) -> list[Tile]:
        clients = self.clients()
        every = sum(clients.values())
        people = clients["people"]
        totals = [
            Tile(value=number(total), label=name, note=note)
            for name, total, note in registry_totals(self.history)[1:]
        ]

        return [
            Tile(
                value=number(every),
                label="PyPI files served",
                note="Every download PyPI counted, bots and mirrors included.",
            ),
            Tile(
                value=number(people),
                label="PyPI installs by people",
                note=f"{share(people, every)} % of the files PyPI served.",
            ),
            *totals,
        ]

    def charts(self) -> dict[str, list[Chart]]:
        named = {figure.name: figure for figure in self.figures}

        return {
            section: [
                Chart(figure=named[name], href=f"/{self.folder}/{name}.html")
                for name in names
                if name in named
            ]
            for section, names in SECTIONS.items()
        }

    def context(self) -> dict[str, Any]:
        facts = Facts.load(self.root / "data" / "facts.json").tree()
        clients = self.clients()

        return {
            "site": "https://seraworkspace.github.io/",
            "docs": "https://seraworkspace.github.io/Sera-workspace/",
            "repo": "https://github.com/SeraWorkspace/Sera-workspace",
            "release": facts["release"],
            "updated": self.history.updated,
            "tiles": self.tiles(),
            "charts": self.charts(),
            "clients": [(CLIENTS[key], total) for key, total in clients.items()],
            "every": sum(clients.values()),
            "estimate": Estimate.of(self.history),
            "installers": self.history.facts.get("pypi.installers", {}),
            "maven": self.history.facts.get("maven", {}),
        }

    def render(self) -> Path:
        html = self.environment().get_template("downloads.html.j2").render(**self.context())
        path = self.root / self.output
        path.write_text(html, encoding="utf-8")

        return path
