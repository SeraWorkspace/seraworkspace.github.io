from pathlib import Path
from typing import Any

import pytest
from test_downloads import history

from collect.downloads.clients import NUGET_WINDOW_DAYS, nuget_client
from collect.downloads.estimates import Asset, apart, background, beyond_background, busiest_release
from collect.downloads.history import Daily, History
from collect.downloads.sources import GitHubReleases, JsDelivr, NuGetClients, Project
from stats.badges import BADGES, humanise, publish
from stats.registries import NOT_KNOWN, REGISTRIES, Totals


class Answer:
    def __init__(self, payload: Any) -> None:
        self.payload = payload

    def json(self, url: str, **options: Any) -> Any:
        return self.payload


def asked(client: str, version: str, amount: int) -> dict[str, Any]:
    return {
        "Dimensions": {"ClientName": client, "ClientVersion": version},
        "Amount": amount,
    }


@pytest.mark.parametrize(
    ("name", "version", "part"),
    [
        ("NuGet .NET Core MSBuild Task", "7.9", "people"),
        ("NuGet VS VSIX", "17.0", "people"),
        ("Paket", "(unknown)", "people"),
        ("NuGet Cross-Platform Command Line", "5.7", "unnamed"),
        ("NuGet Command Line", "(unknown)", "unnamed"),
        ("(unknown)", "(unknown)", "unnamed"),
        ("Browsers", "(unknown)", "unnamed"),
        ("NuGetMirror", "(unknown)", "bots"),
        ("a scanner nobody listed", "1.0", "bots"),
    ],
)
def test_nuget_clients_are_told_apart(name: str, version: str, part: str) -> None:
    assert nuget_client(name, version) == part


def test_nuget_counts_only_the_clients_it_names() -> None:
    report = {
        "Facts": [
            asked("NuGet .NET Core MSBuild Task", "7.9", 4),
            asked("NuGet Cross-Platform Command Line", "5.7", 30),
            asked("JFrog Artifactory", "(unknown)", 6),
        ]
    }
    source = NuGetClients(project=Project(), web=Answer(report), today="2026-12-05")
    nuget = REGISTRIES["nuget"].split(history().apply(source.records()))

    assert (nuget.people, nuget.bots, nuget.unnamed) == (4, 6, 30)


def test_overlapping_reports_are_never_added_together() -> None:
    readings = {
        "2026-01-01": 5,
        "2026-01-20": 9,
        "2026-02-12": 6,
        "2026-03-03": 4,
    }

    assert apart(readings, days=NUGET_WINDOW_DAYS) == 9 + 4
    assert apart({"2026-01-01": 5}, days=NUGET_WINDOW_DAYS) == 5
    assert apart({}, days=NUGET_WINDOW_DAYS) == 0


def test_an_estimate_over_time_never_falls() -> None:
    readings: dict[str, int] = {}
    reached = []

    for day, count in (("2026-01-01", 5), ("2026-01-30", 1), ("2026-02-12", 2), ("2026-04-01", 0)):
        readings[day] = count
        reached.append(apart(readings, days=NUGET_WINDOW_DAYS))

    assert reached == sorted(reached)


def test_the_most_common_count_of_a_release_is_background() -> None:
    assert background([1, 1, 1, 9]) == 1
    assert background([1, 1, 3, 3]) == 3
    assert background([]) == 0


def test_only_files_a_person_picks_count_beyond_the_background() -> None:
    release = (
        Asset("seraplot-cp312-win_amd64.whl", 700),
        Asset("seraplot-linux-x64.so", 40),
        Asset("Sera.Desktop_x64-setup.exe", 6),
        Asset("Sera.Desktop_amd64.AppImage", 0),
        Asset("SHA256SUMS", 1),
        Asset("Sera.Desktop_amd64.deb", 1),
    )

    assert beyond_background(release) == 5
    assert beyond_background((Asset("seraplot.vsix", 12),)) == 0


def test_an_update_is_not_a_new_person() -> None:
    first = (Asset("setup.exe", 8), Asset("a.deb", 1), Asset("b.deb", 1))
    second = (Asset("setup.exe", 5), Asset("a.deb", 1), Asset("b.deb", 1))

    assert busiest_release([first, second]) == 7
    assert busiest_release([]) == 0


def test_github_people_and_totals_are_kept_apart() -> None:
    releases = [
        {
            "assets": [
                {"name": "setup.exe", "download_count": 4},
                {"name": "a.whl", "download_count": 1},
                {"name": "b.whl", "download_count": 1},
            ]
        }
    ]
    project = Project(repositories=("SeraWorkspace/sera-desktop",))
    source = GitHubReleases(project=project, web=Answer(releases), today="2026-12-05")
    github = REGISTRIES["github"].split(History().apply(source.records()))

    assert (github.total, github.people, github.unnamed) == (6, 3, 3)


def test_page_loads_are_not_installs() -> None:
    answer = {"hits": {"dates": {"2026-12-01": 3, "2026-12-02": 0}}}
    source = JsDelivr(project=Project(), web=Answer(answer), today="2026-12-05")
    split = REGISTRIES["jsdelivr"].split(History().apply(source.records()))

    assert (split.total, split.people, split.basis) == (3, 0, NOT_KNOWN)


def test_a_burst_on_npm_adds_nobody() -> None:
    burst = history().apply([Daily("npm.daily", "downloads", {"2026-12-05": 9_000})])

    assert REGISTRIES["npm"].split(burst).people == 0
    assert Totals.of(burst).people == Totals.of(history()).people


def test_a_registry_with_no_basis_counts_nobody() -> None:
    for split in Totals.of(history()).splits:
        assert split.method
        assert split.known or split.people == 0


def test_the_page_and_the_badge_show_the_same_count(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    store = History.load(root / "data" / "downloads.json")
    people = Totals.of(store).people

    publish(store, tmp_path)
    badge = (tmp_path / "downloads.json").read_text(encoding="utf-8")

    assert people == sum(split.people for split in Totals.of(store).splits)
    assert BADGES["downloads"](history=store).count() == people
    assert f'"message": "{humanise(people)}"' in badge
