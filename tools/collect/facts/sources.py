import csv
import io
import json
import re
import statistics
import subprocess
import sys
import tempfile
import venv
from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, TypeVar

from .model import Fact, Facts, Origin
from .web import SourceError, Web

SourceType = TypeVar("SourceType", bound=type["Source"])

SOURCES: dict[str, type["Source"]] = {}

KINDS = ("2d", "3d", "map")

EXPORT_FORMATS = ("html", "svg", "png", "pdf", "docx", "gif", "mp4", "webm", "mov", "mkv", "avi")

TIERS = ("constrained", "standard", "generous")


def source(cls: SourceType) -> SourceType:
    SOURCES[cls.name] = cls

    return cls


@dataclass(frozen=True, slots=True)
class Context:
    package: str = "seraplot"
    repository: str = "SeraWorkspace/Sera-workspace"
    docs: str = "https://seraworkspace.github.io/Sera-workspace/"

    @property
    def pypi(self) -> str:
        return f"https://pypi.org/project/{self.package}/"

    @property
    def github(self) -> str:
        return f"https://github.com/{self.repository}"

    def raw(self, ref: str, path: str) -> str:
        return f"https://raw.githubusercontent.com/{self.repository}/{ref}/{path}"

    def blob(self, ref: str, path: str) -> str:
        return f"{self.github}/blob/{ref}/{path}"

    def tree(self, ref: str, path: str) -> str:
        return f"{self.github}/tree/{ref}/{path}"


class Source(ABC):
    name: ClassVar[str]

    def __init__(self, *, context: Context, web: Web) -> None:
        self.context = context
        self.web = web

    @abstractmethod
    def collect(self, facts: Facts) -> Iterator[Fact]:
        raise NotImplementedError

    def fact(self, key: str, value: Any, *, label: str, url: str) -> Fact:
        return Fact(key=key, value=value, origin=Origin(label=label, url=url))


@source
class PyPIRelease(Source):
    name: ClassVar[str] = "pypi"

    def collect(self, facts: Facts) -> Iterator[Fact]:
        url = f"https://pypi.org/pypi/{self.context.package}/json"
        payload = self.web.json(url)
        number = payload["info"]["version"]
        files = payload["releases"].get(number) or [{"upload_time_iso_8601": ""}]
        stamp = min(item["upload_time_iso_8601"] for item in files)[:10]
        label = f"{self.context.package} {number} on PyPI"
        page = f"{self.context.pypi}{number}/"

        yield self.fact("release.version", number, label=label, url=page)
        yield self.fact("release.date", stamp, label=label, url=page)
        yield self.fact("release.python", payload["info"]["requires_python"], label=label, url=page)


@source
class PackageProbe(Source):
    name: ClassVar[str] = "probe"

    def interpreter(self, home: Path) -> Path:
        folder = "Scripts" if sys.platform == "win32" else "bin"

        return home / folder / "python"

    def run(self, *command: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            list(command),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def failed(self, result: subprocess.CompletedProcess, what: str) -> SourceError:
        lines = [line for line in result.stderr.strip().splitlines() if line.strip()]
        headline = lines[-1].strip() if lines else f"exit code {result.returncode}"

        return SourceError(f"{what}: {headline}", detail=result.stderr.strip())

    def report(self, number: str) -> dict[str, Any]:
        with tempfile.TemporaryDirectory(prefix="seraplot-facts-") as folder:
            home = Path(folder)
            venv.EnvBuilder(with_pip=True).create(home)
            python = str(self.interpreter(home))
            package = f"{self.context.package}=={number}"

            install = self.run(python, "-m", "pip", "install", "--quiet", package)

            if install.returncode:
                raise self.failed(install, f"{package} could not be installed")

            probe = Path(__file__).with_name("probe.py")
            result = self.run(python, "-I", str(probe))

            if result.returncode:
                raise self.failed(result, f"{package} could not be imported")

            return json.loads(result.stdout)

    def collect(self, facts: Facts) -> Iterator[Fact]:
        number = facts.value("release.version")
        report = self.report(number)
        label = f"{self.context.package} {number} registries"
        page = f"{self.context.pypi}{number}/"

        def fact(key: str, value: Any, call: str) -> Fact:
            return self.fact(key, value, label=f"{label}: {call}", url=page)

        yield from Catalog(report["catalog"]).facts(fact)
        yield from Methods(report["methods"]).facts(fact)

        regions = report["regions"]["regions"]
        themes = [theme["key"] for theme in report["themes"]["themes"]]

        yield fact("maps.region_sets", len(regions), "sp.map_regions()")
        yield fact("maps.regions", sum(region["count"] for region in regions), "sp.map_regions()")
        yield fact("themes.count", len(themes), "sp.chart_themes()")
        yield fact("themes.names", themes, "sp.chart_themes()")
        yield fact("release.engine", report["release"]["engine"], "sp.__version__")


@dataclass(frozen=True, slots=True)
class Catalog:
    registry: dict[str, Any]

    def kind(self, name: str) -> str:
        return self.registry[name].get("kind", "2d")

    def names(self, kind: str) -> list[str]:
        return sorted(name for name in self.registry if self.kind(name) == kind)

    def variants(self, name: str) -> list[str]:
        return [variant["key"] for variant in self.registry[name]["variants"]]

    def aliases(self) -> int:
        return sum(
            len(variant.get("aliases", []))
            for entry in self.registry.values()
            for variant in entry["variants"]
        )

    def twins(self) -> int:
        spatial = set(self.names("3d"))

        return sum(1 for name in self.names("2d") if {f"{name}3d", f"{name}_3d"} & spatial)

    def families(self) -> list[dict[str, Any]]:
        return [
            {"name": name, "kind": self.kind(name), "variants": self.variants(name)}
            for name in sorted(self.registry)
        ]

    def facts(self, fact) -> Iterator[Fact]:
        call = "sp.chart_variants()"

        yield fact("catalog.families", len(self.registry), call)
        yield fact("catalog.variants", sum(len(self.variants(n)) for n in self.registry), call)
        yield fact("catalog.aliases", self.aliases(), call)
        yield fact("catalog.twins", self.twins(), call)
        yield fact("catalog.list", self.families(), call)

        for kind in KINDS:
            names = self.names(kind)

            yield fact(f"catalog.kinds.{kind}", len(names), call)
            yield fact(
                f"catalog.kind_variants.{kind}", sum(len(self.variants(n)) for n in names), call
            )


@dataclass(frozen=True, slots=True)
class Methods:
    registry: dict[str, list[str]]

    def formats(self) -> list[str]:
        names = set(self.registry["attributes"])

        return [fmt for fmt in EXPORT_FORMATS if f"export_{fmt}" in names]

    def facts(self, fact) -> Iterator[Fact]:
        yield fact("methods.documented", len(self.registry["documented"]), "sp.docs()")
        yield fact("methods.names", len(self.registry["names"]), "sp.chart_methods()")
        yield fact("methods.list", self.registry["documented"], "sp.docs()")
        yield fact("output.formats", self.formats(), "dir(sp.Chart)")


@source
class DeployedDocs(Source):
    name: ClassVar[str] = "docs"

    def registry(self, page: str, stem: str) -> str:
        match = re.search(rf'src="([^"]*{stem}[^"]*\.js)"', page)
        path = match.group(1) if match else f"theme/js/{stem}.js"

        return self.context.docs + path.lstrip("/")

    def payload(self, script: str) -> Any:
        start = script.index("{")

        return json.JSONDecoder().raw_decode(script[start:])[0]

    def collect(self, facts: Facts) -> Iterator[Fact]:
        page = self.web.text(self.context.docs)
        url = self.registry(page, "method-registry")
        documented = sorted(
            entry["name"]
            for entry in self.payload(self.web.text(url))["docs"]
            if entry["category"] == "chart_method"
            and entry.get("file") in ("charts/chart.md", "charts/export.md")
        )
        label = "Method registry published with the docs"

        yield self.fact("methods.documented", len(documented), label=label, url=url)
        yield self.fact("methods.list", documented, label=label, url=url)


@source
class Packages(Source):
    name: ClassVar[str] = "packages"

    def npm(self) -> str:
        return self.web.json(f"https://registry.npmjs.org/{self.context.package}/latest")["version"]

    def nuget(self) -> str:
        url = "https://api.nuget.org/v3-flatcontainer/seraplot/index.json"

        return self.web.json(url)["versions"][-1]

    def maven(self) -> str:
        url = "https://repo1.maven.org/maven2/io/github/feur25/seraplot/maven-metadata.xml"
        match = re.search(r"<release>([^<]+)</release>", self.web.text(url))

        if not match:
            raise SourceError("no release in the Maven metadata")

        return match.group(1)

    def collect(self, facts: Facts) -> Iterator[Fact]:
        python = facts.value("release.version")
        rows = (
            (
                "python",
                "Python",
                "PyPI",
                "seraplot",
                "pip install seraplot",
                self.context.pypi,
                python,
            ),
            (
                "javascript",
                "JavaScript",
                "npm",
                "seraplot",
                "npm install seraplot",
                "https://www.npmjs.com/package/seraplot",
                self.npm(),
            ),
            (
                "csharp",
                "C#",
                "NuGet",
                "SeraPlot",
                "dotnet add package SeraPlot",
                "https://www.nuget.org/packages/SeraPlot",
                self.nuget(),
            ),
            (
                "java",
                "Java",
                "Maven Central",
                "io.github.feur25:seraplot",
                "io.github.feur25:seraplot",
                "https://central.sonatype.com/artifact/io.github.feur25/seraplot",
                self.maven(),
            ),
            (
                "cpp",
                "C++",
                "GitHub",
                "seraplot.g.h",
                '#include "chart.hpp"',
                self.context.tree("main", "v2/cpp"),
                python,
            ),
        )
        languages = [
            dict(zip(("id", "name", "registry", "package", "install", "url", "version"), row))
            for row in rows
        ]
        label = "PyPI, npm, NuGet and Maven Central"

        yield self.fact("languages.list", languages, label=label, url=self.context.github)
        yield self.fact("languages.count", len(languages), label=label, url=self.context.github)


@source
class Benchmarks(Source):
    name: ClassVar[str] = "benchmarks"

    def table(self, ref: str, name: str) -> list[dict[str, str]]:
        url = self.context.raw(ref, f"tools/benchmarks/results/{name}")
        rows = csv.DictReader(io.StringIO(self.web.text(url)))

        return [row for row in rows if row.get("success") == "True"]

    def ref(self, number: str) -> str:
        for ref in (f"v{number}", f"v{number.split('.post')[0]}"):
            try:
                self.web.text(self.context.raw(ref, "tools/benchmarks/README.md"))
                return ref
            except SourceError:
                continue

        raise SourceError(f"no benchmark suite at the tag of {number}")

    def collect(self, facts: Facts) -> Iterator[Fact]:
        ref = self.ref(facts.value("release.version"))
        delivery = [
            row for tier in TIERS for row in self.table(ref, f"delivery_seraplot_{tier}.csv")
        ]
        cold = [row for tier in TIERS for row in self.table(ref, f"seraplot_{tier}.csv")]

        def median(rows: list[dict[str, str]], column: str) -> float:
            return statistics.median(float(row[column]) for row in rows)

        label = f"tools/benchmarks/results at {ref}"
        url = self.context.tree(ref, "tools/benchmarks/results")

        yield self.fact("bench.ref", ref, label=label, url=url)
        yield self.fact(
            "bench.file_ms", round(median(delivery, "ms_per_chart"), 2), label=label, url=url
        )
        yield self.fact(
            "bench.file_kb",
            round(median(delivery, "avg_output_bytes") / 1024, 1),
            label=label,
            url=url,
        )
        yield self.fact("bench.peak_mb", round(median(cold, "peak_mem_mb")), label=label, url=url)
        yield self.fact("bench.import_ms", round(median(cold, "import_ms")), label=label, url=url)
        yield self.fact("bench.cold_trials", len(cold), label=label, url=url)
        yield self.fact(
            "bench.max_points",
            max(int(row["n"]) for row in cold),
            label=label,
            url=url,
        )


@source
class ChartAudit(Source):
    name: ClassVar[str] = "audit"

    def collect(self, facts: Facts) -> Iterator[Fact]:
        metrics_path = "core/audit/metric.rs"
        metrics = self.web.text(self.context.raw("main", metrics_path))
        runner = self.web.text(self.context.raw("main", "core/audit/runner.rs"))
        workflow = self.web.text(self.context.raw("main", ".github/workflows/audit.yml"))

        claims = re.findall(r'^claim!\("([^"]+)"', metrics, flags=re.MULTILINE)
        tiers = [
            {"name": name, "points": int(points.replace("_", ""))}
            for name, points in re.findall(r'Tier\("([^"]+)",\s*([\d_]+)', runner)
        ]
        systems = re.search(r"os:\s*\[([^\]]+)\]", workflow)
        platforms = [
            item.strip().split("-")[0].replace("ubuntu", "Linux").capitalize()
            for item in (systems.group(1).split(",") if systems else ())
        ]
        label = "Chart audit on Sera-workspace main"
        url = self.context.blob("main", metrics_path)

        yield self.fact("audit.claims", len(claims), label=label, url=url)
        yield self.fact(
            "audit.tiers", tiers, label=label, url=self.context.blob("main", "core/audit/runner.rs")
        )
        yield self.fact(
            "audit.platforms",
            platforms,
            label=label,
            url=self.context.blob("main", ".github/workflows/audit.yml"),
        )


@source
class Companions(Source):
    name: ClassVar[str] = "companions"

    notebooks: ClassVar[str] = "SeraWorkspace/notebook-sera"

    products: ClassVar[dict[str, str]] = {
        "desktop": "SeraWorkspace/sera-desktop",
        "vscode": "SeraWorkspace/seraplot-extention-vsce",
    }

    def releases(self) -> Iterator[Fact]:
        for name, repository in self.products.items():
            listing = self.web.json(f"https://api.github.com/repos/{repository}/releases")
            published = [item for item in listing if not item["draft"]]

            if not published:
                continue

            latest = max(published, key=lambda item: item["published_at"])

            yield self.fact(
                f"companions.{name}",
                latest["tag_name"],
                label=f"{repository} releases",
                url=latest["html_url"],
            )

    def collect(self, facts: Facts) -> Iterator[Fact]:
        listing = self.web.json(f"https://api.github.com/repos/{self.notebooks}/contents/methods")
        notebooks = [
            item["name"]
            for item in listing
            if item["name"].startswith("notebook_") and item["name"].endswith(".ipynb")
        ]
        folder = f"https://github.com/{self.notebooks}/tree/main/methods"

        yield self.fact(
            "notebooks.methods", len(notebooks), label="notebook-sera/methods", url=folder
        )
        yield from self.releases()
