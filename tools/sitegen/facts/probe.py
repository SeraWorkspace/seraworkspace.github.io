import json
import sys
from importlib.metadata import version

import seraplot as sp

DOCUMENTED_METHODS = ("charts/chart.md", "charts/export.md")


def catalog() -> dict:
    return sp.chart_variants()


def methods() -> dict:
    documented = [
        entry["name"]
        for entry in sp.docs()
        if entry["category"] == "chart_method" and entry.get("file") in DOCUMENTED_METHODS
    ]

    attributes = sorted(name for name in dir(sp.Chart) if not name.startswith("_"))

    return {
        "names": sorted(sp.chart_methods()),
        "documented": sorted(documented),
        "attributes": attributes,
    }


def regions() -> dict:
    return sp.map_regions()


def themes() -> dict:
    return sp.chart_themes()


def release() -> dict:
    return {"package": version("seraplot"), "engine": sp.__version__}


PROBES = {
    "catalog": catalog,
    "methods": methods,
    "regions": regions,
    "themes": themes,
    "release": release,
}


def main() -> int:
    report = {name: probe() for name, probe in PROBES.items()}
    json.dump(report, sys.stdout)

    return 0


if __name__ == "__main__":
    sys.exit(main())
