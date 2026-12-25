import json
import urllib.parse
import xml.etree.ElementTree as ElementTree
from abc import ABC, abstractmethod
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, ClassVar, TypeVar

from .clients import CLIENTS, INSTALLERS, SWEEP_VERSIONS, classify
from .history import Daily, Fact, Record, Snapshot
from .web import Web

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
    )


@dataclass(frozen=True, slots=True)
class Source(ABC):
    name: ClassVar[str]

    project: Project
    web: Web
    today: str

    @abstractmethod
    def records(self) -> Iterator[Record]: ...


@source
@dataclass(frozen=True, slots=True)
class PypiStats(Source):
    name: ClassVar[str] = "pypistats"

    endpoints: ClassVar[dict[str, str]] = {
        "pypi.overall": "overall",
        "pypi.python_major": "python_major",
        "pypi.python_minor": "python_minor",
        "pypi.system": "system",
    }

    def url(self, endpoint: str) -> str:
        return f"https://pypistats.org/api/packages/{self.project.pypi}/{endpoint}"

    def records(self) -> Iterator[Record]:
        for metric, endpoint in self.endpoints.items():
            grouped: dict[str, dict[str, int]] = defaultdict(dict)

            for row in self.web.json(self.url(endpoint))["data"]:
                grouped[row["category"]][row["date"]] = row["downloads"]

            for category, counts in grouped.items():
                yield Daily(metric=metric, category=category, counts=counts)


@source
@dataclass(frozen=True, slots=True)
class ClickPy(Source):
    name: ClassVar[str] = "clickpy"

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

    def page(self, sql: str, offset: int) -> list[dict[str, Any]]:
        params = {
            "user": "play",
            "param_project": self.project.pypi,
            "param_installers": json.dumps(sorted(INSTALLERS)).replace('"', "'"),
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

        for row in installs:
            client = classify(row["installer"], sweep=self.group(row) in sweepers)
            daily[client][row["day"]] += int(row["downloads"])

        for client, counts in daily.items():
            yield Daily(metric="pypi.clients", category=client, counts=counts, replace=True)

        yield Fact(key="pypi.installers", value=dict(installers.most_common()))
        yield Fact(key="pypi.sweep_groups", value=len(sweepers))


@source
@dataclass(frozen=True, slots=True)
class Npm(Source):
    name: ClassVar[str] = "npm"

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
class Maven(Source):
    name: ClassVar[str] = "maven"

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
            total = sum(
                asset["download_count"]
                for release in self.releases(repository)
                for asset in release.get("assets", [])
            )
            metric = f"github.{repository.split('/')[-1]}"

            yield Snapshot(metric=metric, day=self.today, total=total)
