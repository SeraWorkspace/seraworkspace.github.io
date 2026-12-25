import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import ClassVar

import pytest

from sitegen.facts import Collector, Context, Fact, Facts, MissingFact, Origin
from sitegen.facts.sources import SOURCES, Benchmarks, Catalog, Methods, PackageProbe, Source
from sitegen.facts.web import SourceError, Web

FIXTURES = Path(__file__).parent / "fixtures"

ORIGIN = Origin(label="test", url="https://example.org/")

REGISTRY = {
    "bar": {
        "kind": "2d",
        "variants": [{"key": "basic", "aliases": ["default"]}, {"key": "stacked", "aliases": []}],
    },
    "bar_3d": {"kind": "3d", "variants": [{"key": "basic", "aliases": ["a", "b"]}]},
    "joint": {"kind": "2d", "variants": [{"key": "basic", "aliases": []}]},
    "choropleth": {"kind": "map", "variants": [{"key": "binned", "aliases": []}]},
}


class StubWeb(Web):
    def __init__(self, pages: dict[str, str]) -> None:
        object.__setattr__(self, "pages", pages)

    def text(self, url: str) -> str:
        for fragment, body in self.pages.items():
            if fragment in url:
                return body

        raise SourceError(f"no page for {url}")


def facts_with(**values: object) -> Facts:
    return Facts().add(
        Fact(key=key.replace("__", "."), value=value, origin=ORIGIN)
        for key, value in values.items()
    )


def collect(generator: Iterator[Fact]) -> dict[str, object]:
    return {fact.key: fact.value for fact in generator}


def test_missing_fact_fails_loudly() -> None:
    with pytest.raises(MissingFact):
        Facts().value("catalog.families")


def test_facts_round_trip(tmp_path: Path) -> None:
    facts = facts_with(catalog__families=107, release__version="2.8.9")
    path = facts.save(tmp_path / "facts.json")
    loaded = Facts.load(path)

    assert loaded.value("catalog.families") == 107
    assert loaded.origin("release.version") == ORIGIN
    assert loaded.tree() == {"catalog": {"families": 107}, "release": {"version": "2.8.9"}}


def test_first_source_wins() -> None:
    facts = facts_with(methods__documented=160)
    facts.add([Fact(key="methods.documented", value=1, origin=ORIGIN)])

    assert facts.value("methods.documented") == 160


def test_catalog_counts() -> None:
    def fact(key: str, value: object, call: str) -> Fact:
        return Fact(key=key, value=value, origin=ORIGIN)

    values = collect(Catalog(REGISTRY).facts(fact))

    assert values["catalog.families"] == 4
    assert values["catalog.variants"] == 5
    assert values["catalog.aliases"] == 3
    assert values["catalog.twins"] == 1
    assert values["catalog.kinds.2d"] == 2
    assert values["catalog.kinds.map"] == 1
    assert values["catalog.kind_variants.2d"] == 3


def test_export_formats_follow_the_release() -> None:
    methods = Methods(
        {"names": [], "documented": [], "attributes": ["export_svg", "export_pdf", "save"]}
    )

    assert methods.formats() == ["svg", "pdf"]


def test_benchmarks_take_medians() -> None:
    delivery = "\n".join(
        (
            "tool,env,chart_type,n,k,trial,success,error,import_ms,total_delivery_ms,ms_per_chart,total_output_bytes,avg_output_bytes,peak_mem_mb",
            "seraplot,standard,bar,8,1000,0,True,,7,200,0.2,1,35840,28",
            "seraplot,standard,bar,8,1000,1,True,,7,200,0.18,1,35840,28",
            "seraplot,standard,bar,8,1000,2,False,boom,7,200,9.0,1,1,28",
        )
    )
    cold = "\n".join(
        (
            "tool,env,chart_type,n,trial,success,error,import_ms,data_gen_ms,build_ms,render_ms,total_ms,file_size_bytes,peak_mem_mb",
            "seraplot,standard,bar,10,0,True,,8,0,1,0,9,36000,27.5",
            "seraplot,standard,bar,1000000,1,True,,8,0,1,0,9,36000,28.5",
        )
    )
    web = StubWeb({"README.md": "suite", "delivery_seraplot": delivery, "/seraplot_": cold})
    source = Benchmarks(context=Context(), web=web)
    values = collect(source.collect(facts_with(release__version="2.8.9")))

    assert values["bench.ref"] == "v2.8.9"
    assert values["bench.file_ms"] == 0.19
    assert values["bench.file_kb"] == 35.0
    assert values["bench.peak_mb"] == 28
    assert values["bench.max_points"] == 1000000


def test_collector_keeps_going_when_a_source_fails() -> None:
    class Broken(Source):
        name: ClassVar[str] = "broken"

        def collect(self, facts: Facts) -> Iterator[Fact]:
            raise SourceError("offline")

    class Steady(Source):
        name: ClassVar[str] = "steady"

        def collect(self, facts: Facts) -> Iterator[Fact]:
            yield Fact(key="release.version", value="2.8.9", origin=ORIGIN)

    SOURCES.update({"broken": Broken, "steady": Steady})

    try:
        collector = Collector(order=("broken", "steady"))
        facts = collector.run()
    finally:
        SOURCES.pop("broken")
        SOURCES.pop("steady")

    assert facts.value("release.version") == "2.8.9"
    assert [str(failure) for failure in collector.failures] == ["broken: offline"]


def test_fixture_is_complete() -> None:
    facts = Facts.load(FIXTURES / "facts.json")

    for key in ("release.version", "catalog.families", "methods.documented", "maps.region_sets"):
        assert key in facts


def test_probe_failure_leads_with_the_import_error() -> None:
    stderr = "\n".join(
        (
            "Traceback (most recent call last):",
            '  File "probe.py", line 5, in <module>',
            "    import seraplot as sp",
            "ImportError: seraplot.so: cannot allocate memory in static TLS block",
            "",
        )
    )
    result = subprocess.CompletedProcess(args=["python"], returncode=1, stdout="", stderr=stderr)
    error = PackageProbe(context=Context(), web=Web()).failed(
        result, "seraplot==2.8.9 could not be imported"
    )

    assert str(error) == (
        "seraplot==2.8.9 could not be imported: "
        "ImportError: seraplot.so: cannot allocate memory in static TLS block"
    )
    assert "Traceback" in error.detail
