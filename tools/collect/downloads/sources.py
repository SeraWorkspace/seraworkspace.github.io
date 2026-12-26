import json
import urllib.parse
import xml.etree.ElementTree as ElementTree
from abc import ABC, abstractmethod
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, ClassVar, TypeVar

from collect.web import Web

from .clients import CLIENTS, INSTALLERS, SWEEP_VERSIONS, UNNAMED, classify, nuget_client
from .estimates import Asset, busiest_release
from .history import Daily, Drop, Fact, Record, Snapshot

SourceType = TypeVar("SourceType", bound=type["Source"])

SOURCES: dict[str, type["Source"]] = {}

NPM_WINDOW_DAYS = 540

CLICKHOUSE_PAGE = 900


def source(cls: SourceType) -> SourceType:
    SOURCES[cls.name] = cls

    return cls


@dataclass(frozen=True, slots=True)
class Project:
    pypi: str = "seraplot"
    npm: str = "seraplot"
    nuget: str = "SeraPlot"
    maven_group: str = "io.github.feur25"
    maven_artifact: str = "seraplot"
    extension: str = "feur25.seraplot-vscode"
    repositories: tuple[str, ...] = (
        "SeraWorkspace/Sera-workspace",
        "SeraWorkspace/sera-desktop",
        "SeraWorkspace/seraplot-extention-vsce",
        "feur25/Sera",
    )


@dataclass(frozen=True, slots=True)
class Source(ABC):
    name: ClassVar[str]
    page_url: ClassVar[str]

    project: Project
    web: Web
    today: str

    @property
    def home(self) -> str:
        return self.page_url.format(project=self.project)

    @abstractmethod
    def records(self) -> Iterator[Record]: ...


@source
@dataclass(frozen=True, slots=True)
class ClickPy(Source):
    name: ClassVar[str] = "clickpy"
    page_url: ClassVar[str] = "https://clickpy.clickhouse.com/dashboard/{project.pypi}"

    endpoint: ClassVar[str] = "https://sql-clickhouse.clickhouse.com/"

    agents_sql: ClassVar[str] = """
        SELECT toString(date) AS day, installer, ci = 'true' AS ci, count() AS downloads
        FROM pypi.pypi
        WHERE project = {project:String}
        GROUP BY day, installer, ci
    """

    installs_sql: ClassVar[str] = """
        SELECT
            toString(date) AS day,
            installer,
            country_code AS place,
            system,
            python_minor AS python,
            version,
            count() AS downloads
        FROM pypi.pypi
        WHERE project = {project:String}
            AND installer IN {installers:Array(String)}
            AND ci != 'true'
        GROUP BY ALL
    """

    daily_sql: ClassVar[dict[str, str]] = {
        "pypi.python_minor": """
            SELECT toString(date) AS day, python_minor AS key, count() AS downloads
            FROM pypi.pypi
            WHERE project = {project:String} AND installer NOT IN {unnamed:Array(String)}
            GROUP BY ALL
        """,
        "pypi.system": """
            SELECT toString(date) AS day, system AS key, count() AS downloads
            FROM pypi.pypi
            WHERE project = {project:String} AND installer NOT IN {unnamed:Array(String)}
            GROUP BY ALL
        """,
    }

    breakdown_sql: ClassVar[dict[str, str]] = {
        "places": """
            SELECT country_code AS key, count() AS downloads
            FROM pypi.pypi
            WHERE project = {project:String}
            GROUP BY ALL
        """,
        "versions": """
            SELECT version AS key, count() AS downloads
            FROM pypi.pypi
            WHERE project = {project:String}
            GROUP BY ALL
        """,
    }

    countries_sql: ClassVar[str] = "SELECT code, name FROM pypi.countries"

    @staticmethod
    def array(items: Iterable[str]) -> str:
        return json.dumps(sorted(items)).replace('"', "'")

    def page(self, sql: str, offset: int) -> list[dict[str, Any]]:
        params = {
            "user": "play",
            "param_project": self.project.pypi,
            "param_installers": self.array(INSTALLERS),
            "param_unnamed": self.array(UNNAMED),
        }
        url = f"{self.endpoint}?{urllib.parse.urlencode(params)}"
        paged = f"{sql} ORDER BY ALL LIMIT {CLICKHOUSE_PAGE} OFFSET {offset} FORMAT JSON"
        body = " ".join(paged.split()).encode("utf-8")

        return self.web.json(url, body=body)["data"]

    def query(self, sql: str) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []

        while True:
            batch = self.page(sql, len(rows))
            rows.extend(batch)

            if len(batch) < CLICKHOUSE_PAGE:
                return rows

    def sweepers(self, rows: list[dict[str, Any]]) -> set[tuple[str, ...]]:
        versions: dict[tuple[str, ...], set[str]] = defaultdict(set)

        for row in rows:
            versions[self.group(row)].add(row["version"])

        return {group for group, found in versions.items() if len(found) >= SWEEP_VERSIONS}

    @staticmethod
    def group(row: dict[str, Any]) -> tuple[str, ...]:
        return (row["installer"], row["place"], row["system"], row["python"])

    def breakdown(self, name: str, people: Counter[str]) -> dict[str, dict[str, int]]:
        rows = self.query(self.breakdown_sql[name])
        totals = {row["key"]: int(row["downloads"]) for row in rows if row["key"]}

        return {
            key: {"total": total, "people": people[key]}
            for key, total in sorted(totals.items(), key=lambda item: (-item[1], item[0]))
        }

    def series(self, metric: str) -> dict[str, dict[str, int]]:
        found: dict[str, dict[str, int]] = defaultdict(dict)

        for row in self.query(self.daily_sql[metric]):
            found[row["key"] or "null"][row["day"]] = int(row["downloads"])

        return found

    def overall(self, agents: list[dict[str, Any]]) -> dict[str, Counter[str]]:
        found = {"with_mirrors": Counter(), "without_mirrors": Counter()}

        for row in agents:
            found["with_mirrors"][row["day"]] += int(row["downloads"])

            if row["installer"] not in UNNAMED:
                found["without_mirrors"][row["day"]] += int(row["downloads"])

        return found

    def splits(self, agents: list[dict[str, Any]]) -> Iterator[Record]:
        found: dict[str, Mapping[str, Mapping[str, int]]] = {
            "pypi.overall": self.overall(agents),
            **{metric: self.series(metric) for metric in self.daily_sql},
        }
        versions = found["pypi.python_minor"]
        majors = {"null": Counter(versions.get("null", {}))}

        for version, counts in versions.items():
            if version != "null":
                majors.setdefault(version.split(".")[0], Counter()).update(counts)

        found["pypi.python_major"] = majors

        for metric, categories in found.items():
            yield Drop(metric=metric)

            for category, counts in categories.items():
                yield Daily(metric=metric, category=category, counts=counts)

    def countries(self) -> dict[str, str]:
        return {row["code"]: row["name"] for row in self.query(self.countries_sql)}

    def records(self) -> Iterator[Record]:
        agents = self.query(self.agents_sql)
        installs = self.query(self.installs_sql)
        sweepers = self.sweepers(installs)
        daily: dict[str, Counter[str]] = {key: Counter() for key in CLIENTS}
        installers: Counter[str] = Counter()

        for row in agents:
            installers[row["installer"] or "none"] += int(row["downloads"])

            if row["installer"] in INSTALLERS and not row["ci"]:
                continue

            client = classify(row["installer"], ci=bool(row["ci"]))
            daily[client][row["day"]] += int(row["downloads"])

        people: dict[str, Counter[str]] = {
            "places": Counter(),
            "versions": Counter(),
            "systems": Counter(),
        }

        for row in installs:
            client = classify(row["installer"], sweep=self.group(row) in sweepers)
            daily[client][row["day"]] += int(row["downloads"])

            if client != "people":
                continue

            people["places"][row["place"]] += int(row["downloads"])
            people["versions"][row["version"]] += int(row["downloads"])
            people["systems"][row["system"] or "unknown"] += int(row["downloads"])

        for client, counts in daily.items():
            yield Daily(metric="pypi.clients", category=client, counts=counts, replace=True)

        yield from self.splits(agents)
        yield Fact(key="pypi.installers", value=dict(installers.most_common()))
        yield Fact(key="pypi.sweep_groups", value=len(sweepers))
        yield Fact(key="pypi.people_systems", value=dict(people["systems"].most_common()))
        yield Fact(key="pypi.versions", value=self.breakdown("versions", people["versions"]))

        names = self.countries()
        places = self.breakdown("places", people["places"])

        yield Fact(
            key="pypi.countries",
            value={names.get(code, code): counts for code, counts in places.items()},
        )


@source
@dataclass(frozen=True, slots=True)
class Npm(Source):
    name: ClassVar[str] = "npm"
    page_url: ClassVar[str] = "https://www.npmjs.com/package/{project.npm}"

    def records(self) -> Iterator[Record]:
        end = date.fromisoformat(self.today)
        start = end - timedelta(days=NPM_WINDOW_DAYS)
        url = f"https://api.npmjs.org/downloads/range/{start}:{end}/{self.project.npm}"
        rows = self.web.json(url)["downloads"]
        first = next((index for index, row in enumerate(rows) if row["downloads"]), len(rows))
        counts = {row["day"]: row["downloads"] for row in rows[first:]}

        yield Daily(metric="npm.daily", category="downloads", counts=counts)


@source
@dataclass(frozen=True, slots=True)
class NuGet(Source):
    name: ClassVar[str] = "nuget"
    page_url: ClassVar[str] = "https://www.nuget.org/packages/{project.nuget}"

    def records(self) -> Iterator[Record]:
        query = urllib.parse.urlencode(
            {
                "q": f"packageid:{self.project.nuget}",
                "prerelease": "true",
            }
        )
        found = self.web.json(f"https://azuresearch-usnc.nuget.org/query?{query}")["data"]
        total = found[0]["totalDownloads"] if found else 0

        yield Snapshot(metric="nuget.total", day=self.today, total=total)


@source
@dataclass(frozen=True, slots=True)
class NuGetClients(Source):
    name: ClassVar[str] = "nuget-clients"
    page_url: ClassVar[str] = (
        "https://www.nuget.org/stats/packages/{project.nuget}?groupby=ClientName"
    )

    report: ClassVar[str] = "https://www.nuget.org/stats/reports/packages/{}?groupby=ClientName"

    def records(self) -> Iterator[Record]:
        found = Counter({"people": 0, "bots": 0})

        for row in self.web.json(self.report.format(self.project.nuget))["Facts"]:
            about = row["Dimensions"]
            found[nuget_client(about["ClientName"], about["ClientVersion"])] += int(row["Amount"])

        for part in ("people", "bots"):
            yield Snapshot(metric=f"{part}.nuget", day=self.today, total=found[part])


@source
@dataclass(frozen=True, slots=True)
class JsDelivr(Source):
    name: ClassVar[str] = "jsdelivr"
    page_url: ClassVar[str] = "https://www.jsdelivr.com/package/npm/{project.npm}"

    def records(self) -> Iterator[Record]:
        url = f"https://data.jsdelivr.com/v1/stats/packages/npm/{self.project.npm}?period=year"
        found = self.web.json(url)["hits"]["dates"]
        counts = {day: hits for day, hits in found.items() if hits}

        yield Daily(metric="jsdelivr.daily", category="hits", counts=counts)


@source
@dataclass(frozen=True, slots=True)
class Maven(Source):
    name: ClassVar[str] = "maven"
    page_url: ClassVar[str] = (
        "https://central.sonatype.com/artifact/{project.maven_group}/{project.maven_artifact}"
    )

    def records(self) -> Iterator[Record]:
        group = self.project.maven_group.replace(".", "/")
        url = (
            "https://repo1.maven.org/maven2/"
            f"{group}/{self.project.maven_artifact}/maven-metadata.xml"
        )
        metadata = ElementTree.fromstring(self.web.text(url))
        versions = [node.text for node in metadata.iter("version") if node.text]

        yield Fact(
            key="maven",
            value={
                "latest": metadata.findtext("versioning/release") or "",
                "versions": len(versions),
                "downloads": None,
            },
        )


@source
@dataclass(frozen=True, slots=True)
class Marketplace(Source):
    name: ClassVar[str] = "marketplace"
    page_url: ClassVar[str] = (
        "https://marketplace.visualstudio.com/items?itemName={project.extension}"
    )

    statistics: ClassVar[dict[str, str]] = {
        "install": "marketplace.installs",
        "downloadCount": "marketplace.downloads",
    }

    def records(self) -> Iterator[Record]:
        query = {
            "filters": [{"criteria": [{"filterType": 7, "value": self.project.extension}]}],
            "flags": 914,
        }
        answer = self.web.json(
            "https://marketplace.visualstudio.com/_apis/public/gallery/extensionquery",
            body=json.dumps(query).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json;api-version=7.2-preview.1",
            },
        )
        extensions = answer["results"][0]["extensions"]
        found = extensions[0]["statistics"] if extensions else []
        values = {item["statisticName"]: item["value"] for item in found}

        for statistic, metric in self.statistics.items():
            yield Snapshot(metric=metric, day=self.today, total=int(values.get(statistic, 0)))


@source
@dataclass(frozen=True, slots=True)
class GitHubReleases(Source):
    name: ClassVar[str] = "github"
    page_url: ClassVar[str] = "https://github.com/{project.repositories[0]}/releases"

    def releases(self, repository: str) -> Iterator[dict[str, Any]]:
        page = 1

        while True:
            url = f"https://api.github.com/repos/{repository}/releases?per_page=100&page={page}"
            batch = self.web.json(url)

            yield from batch

            if len(batch) < 100:
                return

            page += 1

    def records(self) -> Iterator[Record]:
        for repository in self.project.repositories:
            releases = [
                tuple(
                    Asset(name=asset["name"], downloads=int(asset["download_count"]))
                    for asset in release.get("assets", [])
                )
                for release in self.releases(repository)
            ]
            total = sum(asset.downloads for assets in releases for asset in assets)
            name = repository.split("/")[-1]

            yield Snapshot(metric=f"github.{name}", day=self.today, total=total)

            yield Snapshot(
                metric=f"people.github.{name}",
                day=self.today,
                total=busiest_release(releases),
            )


@source
@dataclass(frozen=True, slots=True)
class PypiRelease(Source):
    name: ClassVar[str] = "pypi"
    page_url: ClassVar[str] = "https://pypi.org/project/{project.pypi}/"

    def records(self) -> Iterator[Record]:
        info = self.web.json(f"https://pypi.org/pypi/{self.project.pypi}/json")["info"]

        yield Fact(key="pypi.latest", value=info["version"])
