import json
import shutil
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from downloads.badges import BADGES, humanise, publish
from downloads.charts import PAINTERS, Capabilities, MissingFeature, Renderer
from downloads.clients import CLIENTS, SWEEP_VERSIONS, classify
from downloads.figures import FIGURES, Line, build_all, calendar, fold
from downloads.history import Daily, Fact, History, Snapshot
from downloads.page import Estimate, Page
from downloads.sources import ClickPy, Project

FIXTURES = Path(__file__).parent / "fixtures"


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
        Snapshot("github.Sera-workspace", "2026-12-05", 30),
        Fact("maven", {"latest": "2.8.9", "versions": 1, "downloads": None}),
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
    source = ClickPy(
        project=Project(),
        web=FakeWeb([agents, sweep + people]),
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

    assert minor.lines[0].name == "Unknown / mirrors"
    assert "crawlers" in minor.lines[0].note
    assert "Nexus" in minor.lines[0].note
    assert len(minor.lines) == 8

    overall = figures["pypi-overall"]

    assert overall.lines[1].values[0] == 0.0
    assert overall.rows(last=2)[0][0] == "2026-12-05"

    cumulative = figures["cumulative"]

    assert cumulative.lines[0].values[-1] == sum(10 * (i + 1) for i in range(7)) * 5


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


@pytest.fixture
def site(tmp_path: Path) -> Iterator[Path]:
    (tmp_path / "data").mkdir()
    shutil.copy(FIXTURES / "facts.json", tmp_path / "data" / "facts.json")

    yield tmp_path


def test_the_page_embeds_every_chart_with_a_table_view(site: Path) -> None:
    figures = build_all(history())
    html = Page(root=site, history=history(), figures=figures).render().read_text("utf-8")

    for figure in figures:
        assert f'src="/assets/downloads/{figure.name}.html"' in html

    assert html.count("<details class=\"downloads-table\">") == len(figures)
    assert '<link rel="canonical" href="https://seraworkspace.github.io/downloads.html">' in html
    assert "Installs by people" in html
    assert "null" in html


def test_the_estimate_splits_bots_unsure_and_people() -> None:
    estimate = Estimate.of(history())
    per_client = {key: 10 * (i + 1) * 5 for i, key in enumerate(CLIENTS)}

    assert estimate.people == per_client["people"]
    assert estimate.unsure == per_client["ci"] + per_client["sweep"]
    assert estimate.bots + estimate.unsure + estimate.people == estimate.every
    assert estimate.served == 500
    assert estimate.unsynced == 80
    assert estimate.versionless == 75


def test_an_older_seraplot_leaves_the_committed_charts_alone(tmp_path: Path) -> None:
    kept = tmp_path / "pypi-overall.html"
    kept.write_text("ledger chart", encoding="utf-8")
    old = SimpleNamespace(
        __version__="2.8.9",
        themes=lambda: ["dark"],
        Chart=type("Chart", (), {}),
    )

    with pytest.raises(MissingFeature, match="ledger"):
        Renderer(folder=tmp_path, sp=old).render(build_all(history()))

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
    npm, github, nuget, marketplace = 15, 30, 40, 12

    payload = BADGES["downloads"](history=history()).payload()

    assert BADGES["downloads"](history=history()).count() == (
        every + npm + github + nuget + marketplace
    )
    assert payload["label"] == "downloads"
    assert payload["message"] == "1.5k"


def test_the_installs_badge_counts_only_people() -> None:
    store = history()
    badge = BADGES["installs"](history=store)

    assert badge.count() == Estimate.of(store).people
    assert badge.payload()["message"] == "350"
