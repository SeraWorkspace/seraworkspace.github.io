from collections.abc import Iterable, Mapping
from functools import cmp_to_key

from collect.downloads.history import History

from .figures import Figure, Line, figure, label
from .registries import Totals

TOP_COUNTRIES = 10

TOP_VERSIONS = 8

MOST_BLOCKS = 12

BLOCK_STEPS = (1, 2, 5)

SPLIT_NAMES: dict[str, str] = {
    "people": "People",
    "bots": "Mirrors and bots",
    "unnamed": "Not told apart",
}

SPLIT_NOTES: dict[str, str] = {
    "people": "Installs that look like a person at a keyboard.",
    "bots": "Mirrors, crawlers, scripts and CI.",
    "unnamed": "The registry does not say who downloads.",
}


def version_key(version: str) -> tuple[tuple[int, int | str], ...]:
    parts = version.replace("-", ".").split(".")

    return tuple((0, int(part)) if part.isdigit() else (1, part) for part in parts)


def by_version(left: str, right: str) -> int:
    first, second = version_key(left), version_key(right)

    return (first > second) - (first < second)


def newest(versions: Mapping[str, object], *, keep: int = TOP_VERSIONS) -> list[str]:
    ordered = sorted(versions, key=cmp_to_key(by_version))

    return ordered[-keep:]


def categories(
    name: str,
    *,
    title: str,
    caption: str,
    x: list[str],
    lines: list[Line],
    axis: str,
    kind: str = "rows",
    unit: str = "Downloads",
    layout: str = "half",
    cut: bool = False,
) -> Figure | None:
    if not x or not any(line.total for line in lines):
        return None

    return Figure(
        name=name,
        title=title,
        caption=caption,
        kind=kind,
        layout=layout,
        x=tuple(x),
        lines=tuple(lines),
        unit=unit,
        axis=axis,
        block=block_for(map(sum, zip(*(line.filled for line in lines)))) if cut else 0,
    )


def block_for(values: Iterable[float]) -> int:
    highest = max(values, default=0)
    power = 1

    while True:
        for step in BLOCK_STEPS:
            if highest / (step * power) <= MOST_BLOCKS:
                return step * power

        power *= 10


def split_lines(totals: Totals, *parts: str) -> list[Line]:
    return [
        Line(
            key=part,
            name=SPLIT_NAMES[part],
            values=tuple(float(getattr(split, part)) for split in totals.splits),
            note=SPLIT_NOTES[part],
        )
        for part in parts
    ]


@figure("registries")
def registries(history: History) -> Figure | None:
    totals = Totals.of(history)

    return categories(
        "registries",
        title="Every download, on every registry",
        caption="Everything each registry served since the first release.",
        x=[split.label for split in totals.splits],
        lines=split_lines(totals, "people", "bots", "unnamed"),
        kind="stacked-bars",
        axis="Registry",
    )


@figure("registries-filtered")
def registries_filtered(history: History) -> Figure | None:
    totals = Totals.of(history)

    return categories(
        "registries-filtered",
        title="The same, without known mirrors and bots",
        caption="What is left once the mirrors and bots a registry names are taken out.",
        x=[split.label for split in totals.splits],
        lines=split_lines(totals, "people", "unnamed"),
        kind="stacked-bars",
        axis="Registry",
    )


@figure("countries")
def countries(history: History) -> Figure | None:
    found = history.facts.get("pypi.countries", {})
    ranked = sorted(found, key=lambda name: (-found[name]["people"], name))
    picked = [name for name in ranked if found[name]["people"]][:TOP_COUNTRIES]

    return categories(
        "countries",
        title="Installs by people, by country",
        caption="PyPI is the only registry that publishes a country.",
        x=picked,
        lines=[
            Line(
                key="people",
                name="Installs by people",
                values=tuple(float(found[name]["people"]) for name in picked),
            )
        ],
        unit="Installs",
        axis="Country",
        cut=True,
    )


@figure("systems")
def systems(history: History) -> Figure | None:
    found = history.facts.get("pypi.people_systems", {})
    ranked = sorted(found, key=lambda name: -found[name])

    return categories(
        "systems",
        title="Installs by people, by operating system",
        caption="As pip, uv, poetry and pdm report it.",
        x=[label(name) for name in ranked],
        lines=[
            Line(
                key="people",
                name="Installs by people",
                values=tuple(float(found[name]) for name in ranked),
            )
        ],
        unit="Installs",
        axis="System",
        cut=True,
    )


@figure("versions")
def versions(history: History) -> Figure | None:
    found = history.facts.get("pypi.versions", {})
    picked = newest(found)
    people = tuple(float(found[version]["people"]) for version in picked)
    everyone = tuple(float(found[version]["total"]) for version in picked)

    return categories(
        "versions",
        title="PyPI downloads of the latest versions",
        caption="Mirrors copy every new version, whoever installs it.",
        x=picked,
        lines=[
            Line(key="people", name=SPLIT_NAMES["people"], values=people),
            Line(
                key="bots",
                name=SPLIT_NAMES["bots"],
                values=tuple(total - kept for total, kept in zip(everyone, people)),
            ),
        ],
        kind="stacked-bars",
        layout="wide",
        axis="Version",
        cut=True,
    )
