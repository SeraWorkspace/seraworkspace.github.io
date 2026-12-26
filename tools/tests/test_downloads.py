import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from downloads import dress
from downloads.badges import BADGES, humanise, publish
from downloads.breakdowns import newest
from downloads.catalog import build_all
from downloads.charts import CANVASES, COMPACT, PAINTERS, Capabilities, MissingFeature, Renderer
from downloads.clients import CLIENTS, SWEEP_VERSIONS, classify
from downloads.collection import Collection
from downloads.figures import FIGURES, Line, calendar, fold
from downloads.history import Daily, Fact, History, Snapshot, Stamp
from downloads.registries import REGISTRIES, Totals
from downloads.sources import SOURCES, ClickPy, Project
from downloads.view import GROUPS, JOINED, View
from downloads.web import FetchError


def history() -> History:
    days = calendar("2026-12-01", "2026-12-05")
    minor = {
        "null": 90,
        "3.8": 1,
        "3.9": 2,
        "3.10": 3,
        "3.11": 9,
        "3.12": 8,
        "3.13": 7,
        "3.14": 6,
        "3.15": 5,
    }
    records = [
        Daily("pypi.overall", "with_mirrors", {day: 100 for day in days}),
        Daily("pypi.overall", "without_mirrors", {day: 20 for day in days[1:]}),
        Daily("pypi.python_major", "null", {day: 15 for day in days}),
        Daily("pypi.python_major", "3", {day: 5 for day in days}),
        Daily("pypi.system", "Linux", {day: 4 for day in days}),
        Daily("npm.daily", "downloads", {day: 3 for day in days}),
        Snapshot("nuget.total", "2026-12-05", 40),
        Snapshot("marketplace.installs", "2026-12-05", 12),
        Snapshot("marketplace.downloads", "2026-12-05", 8),
        Snapshot("github.Sera-workspace", "2026-12-05", 30),
        Fact("maven", {"latest": "2.8.9", "versions": 1, "downloads": None}),
        Fact("pypi.countries", {"France": {"total": 9, "people": 4}}),
        Fact("pypi.people_systems", {"Linux": 3, "unknown": 1}),
        Fact("pypi.versions", {"2.9.0": {"total": 9, "people": 4}}),
        *(
            Daily("pypi.python_minor", category, {day: count for day in days})
            for category, count in minor.items()
        ),
        *(
            Daily("pypi.clients", client, {day: 10 * (i + 1) for day in days})
            for i, client in enumerate(CLIENTS)
        ),
    ]

    return History(updated="2026-12-05").apply(records)


def test_daily_counts_keep_old_days_and_take_new_values() -> None:
    store = History().apply(
        [
            Daily("pypi.overall", "with_mirrors", {"2026-01-01": 4, "2026-01-02": 5}),
            Daily("pypi.overall", "with_mirrors", {"2026-01-02": 7, "2026-01-03": 1}),
        ]
    )

    assert store.counts("pypi.overall")["with_mirrors"] == {
        "2026-01-01": 4,
        "2026-01-02": 7,
        "2026-01-03": 1,
    }


def test_a_replacing_record_drops_days_it_no_longer_has() -> None:
    store = History().apply(
        [
            Daily("pypi.clients", "people", {"2026-01-01": 4}),
            Daily("pypi.clients", "people", {"2026-01-02": 2}, replace=True),
        ]
    )

    assert store.counts("pypi.clients")["people"] == {"2026-01-02": 2}


def test_the_history_survives_a_round_trip(tmp_path: Path) -> None:
    path = history().save(tmp_path / "downloads.json")

    assert History.load(path).payload() == history().payload()
    assert History.load(tmp_path / "missing.json").payload()["daily"] == {}


def test_snapshots_give_the_latest_total() -> None:
    store = History().apply(
        [
            Snapshot("nuget.total", "2026-12-01", 10),
            Snapshot("nuget.total", "2026-12-03", 14),
        ]
    )

    assert store.latest("nuget.total") == 14
    assert store.latest("absent") is None


@pytest.mark.parametrize(
    ("installer", "options", "client"),
    [
        ("bandersnatch", {}, "mirror"),
        ("Nexus", {}, "mirror"),
        ("", {}, "unknown"),
        ("Browser", {}, "browser"),
        ("requests", {}, "script"),
        ("curl", {}, "script"),
        ("pip", {"ci": True}, "ci"),
        ("uv", {"sweep": True}, "sweep"),
        ("pip", {}, "people"),
    ],
)
def test_clients_are_classified(installer: str, options: dict[str, bool], client: str) -> None:
    assert classify(installer, **options) == client


class FakeWeb:
    def __init__(self, pages: list[list[dict[str, Any]]]) -> None:
        self.pages = pages

    def json(self, url: str, **options: Any) -> dict[str, Any]:
        return {"data": self.pages.pop(0)}


def install(day: str, version: str, place: str = "FR") -> dict[str, Any]:
    return {
        "day": day,
        "installer": "pip",
        "place": place,
        "system": "Linux",
        "python": "3.12",
        "version": version,
        "downloads": "1",
    }


def test_clickpy_splits_version_sweeps_from_people() -> None:
    agents = [
        {"day": "2026-12-01", "installer": "bandersnatch", "ci": 0, "downloads": "50"},
        {"day": "2026-12-01", "installer": "pip", "ci": 1, "downloads": "3"},
        {"day": "2026-12-01", "installer": "pip", "ci": 0, "downloads": "99"},
    ]
    sweep = [install("2026-12-01", f"1.{n}", place="SG") for n in range(SWEEP_VERSIONS)]
    people = [install("2026-12-01", "1.0"), install("2026-12-02", "1.1")]
    minor = [
        {"day": "2026-12-01", "key": "3.12", "downloads": "4"},
        {"day": "2026-12-01", "key": "3.13", "downloads": "2"},
        {"day": "2026-12-01", "key": "", "downloads": "9"},
    ]
    systems = [{"day": "2026-12-01", "key": "Linux", "downloads": "5"}]
    versions = [{"key": "1.0", "downloads": "60"}, {"key": "", "downloads": "2"}]
    countries = [{"code": "FR", "name": "France"}]
    places = [{"key": "FR", "downloads": "70"}]
    source = ClickPy(
        project=Project(),
        web=FakeWeb([agents, sweep + people, minor, systems, versions, countries, places]),
        today="2026-12-02",
    )

    store = History().apply(source.records())
    totals = {key: sum(days.values()) for key, days in store.counts("pypi.clients").items()}

    assert totals["mirror"] == 50
    assert totals["ci"] == 3
    assert totals["sweep"] == SWEEP_VERSIONS
    assert totals["people"] == 2
    assert set(totals) == set(CLIENTS)
    assert store.facts["pypi.sweep_groups"] == 1
    assert store.counts("pypi.overall") == {
        "with_mirrors": {"2026-12-01": 152},
        "without_mirrors": {"2026-12-01": 102},
    }
    assert store.counts("pypi.python_major") == {
        "null": {"2026-12-01": 9},
        "3": {"2026-12-01": 6},
    }
    assert store.counts("pypi.system") == {"Linux": {"2026-12-01": 5}}
    assert store.facts["pypi.versions"] == {"1.0": {"total": 60, "people": 1}}
    assert store.facts["pypi.countries"] == {"France": {"total": 70, "people": 2}}


def test_calendar_fills_every_day() -> None:
    assert calendar("2026-02-27", "2026-03-02") == (
        "2026-02-27",
        "2026-02-28",
        "2026-03-01",
        "2026-03-02",
    )


def test_fold_keeps_the_palette_slots() -> None:
    lines = [Line(key=str(i), name=str(i), values=(float(i),)) for i in range(10)]
    folded = fold(lines)

    assert len(folded) == 8
    assert folded[-1].name == "Other"
    assert folded[-1].values == (7.0 + 8.0 + 9.0,)
    assert folded[-1].note == "7, 8, 9"


def test_every_figure_is_built_from_the_history() -> None:
    figures = {figure.name: figure for figure in build_all(history())}

    assert set(figures) == set(FIGURES)
    assert all(figure.kind in PAINTERS for figure in figures.values())

    minor = figures["pypi-python-minor"]

    assert minor.lines[0].name == "Not sent"
    assert "crawlers" in minor.lines[0].note
    assert len(minor.lines) == 8

    overall = figures["pypi-overall"]

    assert overall.lines[1].values[0] == 0.0
    assert overall.rows(last=2)[0][0] == "2026-12-05"


def test_capabilities_name_what_is_missing() -> None:
    class Chart:
        pass

    old = SimpleNamespace(themes=lambda: ["dark"], Chart=Chart)
    new = SimpleNamespace(
        themes=lambda: ["dark", "ledger"],
        Chart=type("Chart", (), {"hover_unified": None}),
    )

    assert len(Capabilities.of(old).missing) == 2
    assert Capabilities.of(new).missing == []


def test_every_figure_has_a_place_on_the_page() -> None:
    placed = [*JOINED, *(name for group in GROUPS for name in group.figures)]

    assert sorted(placed) == sorted(FIGURES)


def test_the_joined_charts_hold_every_registry_with_a_count() -> None:
    view = View(history=history()).context()
    labels = {split.label for split in view["totals"].splits}

    assert labels == {kind.label for kind in REGISTRIES.values()}

    for chart in view["joined"]:
        assert set(chart.figure.x) == labels
        assert chart.figure.categorical


def test_people_bots_and_unnamed_add_up_to_the_total() -> None:
    totals = Totals.of(history())
    clients = {key: 10 * (i + 1) * 5 for i, key in enumerate(CLIENTS)}

    assert totals.people + totals.bots + totals.unnamed == totals.every
    assert totals.people == clients["people"] + 12
    assert totals.bots == sum(clients.values()) - clients["people"]


def test_a_failed_source_keeps_its_last_value_and_date() -> None:
    class Offline:
        def json(self, url: str, **options: Any) -> Any:
            raise FetchError(url)

        text = json

    store = history()
    store.sources["nuget"] = Stamp(updated="2026-12-05", url="https://example.org")
    collection = Collection(today="2026-12-06", web=Offline())
    collection.run(store)
    nuget = REGISTRIES["nuget"].split(store)

    assert len(collection.failures) == len(SOURCES)
    assert store.updated == "2026-12-05"
    assert (nuget.total, nuget.updated) == (40, "2026-12-05")


def test_versions_are_ordered_by_number() -> None:
    found = dict.fromkeys(("2.10.0", "2.9.0", "2.9.0.post1", "2.8.12"))

    assert newest(found, keep=3) == ["2.9.0", "2.9.0.post1", "2.10.0"]


@pytest.mark.parametrize("canvas", [canvas.width for canvas in CANVASES.values()])
def test_the_legend_wraps_inside_the_chart(canvas: int) -> None:
    names = [client.label for client in CLIENTS.values()]
    placed = list(dress.slots(names, canvas))
    seats = {(slot.row, slot.left) for slot in placed}

    assert len(seats) == len(names)

    for slot, name in zip(placed, names):
        assert slot.left + dress.LETTER * len(name) < canvas


def test_crowded_dates_are_hidden() -> None:
    label = '<text x="{x}" y="9" class="sp-xt">2026-12-01</text>'
    html = "".join(label.format(x=x) for x in (50, 80, 200))

    assert list(dress.crowded(html)) == ["80"]


def test_an_older_seraplot_leaves_the_committed_charts_alone(tmp_path: Path) -> None:
    kept = tmp_path / "pypi-overall.html"
    kept.write_text("ledger chart", encoding="utf-8")
    old = SimpleNamespace(
        __version__="2.8.9",
        themes=lambda: ["dark"],
        Chart=type("Chart", (), {}),
    )

    with pytest.raises(MissingFeature, match="ledger"):
        Renderer(
            folder=tmp_path,
            sp=old,
            day="2026-12-05",
            record=tmp_path / "charts.json",
        ).render(build_all(history()))

    assert kept.read_text(encoding="utf-8") == "ledger chart"
    assert [path.name for path in tmp_path.iterdir()] == ["pypi-overall.html"]


@pytest.mark.parametrize(
    ("count", "message"),
    [
        (0, "0"),
        (999, "999"),
        (1_000, "1k"),
        (12_345, "12.3k"),
        (999_949, "999.9k"),
        (999_999, "1M"),
        (2_500_000, "2.5M"),
        (3_000_000_000_000, "3000B"),
    ],
)
def test_badge_counts_are_humanised(count: int, message: str) -> None:
    assert humanise(count) == message


def test_each_badge_is_written_as_a_shields_endpoint(tmp_path: Path) -> None:
    paths = publish(history(), tmp_path / "badges")

    assert [path.name for path in paths] == [f"{name}.json" for name in BADGES]

    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))

        assert set(payload) == {"schemaVersion", "label", "message", "color"}
        assert payload["schemaVersion"] == 1


def test_the_downloads_badge_adds_every_registry() -> None:
    every = sum(10 * (i + 1) * 5 for i in range(len(CLIENTS)))
    npm, github, nuget, marketplace = 15, 30, 40, 12 + 8

    payload = BADGES["downloads"](history=history()).payload()

    assert BADGES["downloads"](history=history()).count() == (
        every + npm + github + nuget + marketplace
    )
    assert payload["label"] == "downloads"
    assert payload["message"] == "1.5k"


def test_the_installs_badge_counts_only_people() -> None:
    store = history()
    badge = BADGES["installs"](history=store)

    assert badge.count() == Totals.of(store).people - 12
    assert badge.payload()["message"] == "350"
