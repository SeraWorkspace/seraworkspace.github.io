import argparse
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from downloads.badges import publish
from downloads.charts import MissingFeature, Renderer
from downloads.figures import build_all
from downloads.history import History
from downloads.page import Page
from downloads.sources import SOURCES, Project
from downloads.web import FetchError, Web

ROOT = Path(__file__).resolve().parent.parent

DATA = ROOT / "data" / "downloads.json"

CHARTS = ROOT / "assets" / "downloads"

BADGES = ROOT / "badges"


@dataclass(slots=True)
class Collection:
    today: str
    failures: list[str] = field(default_factory=list)

    def run(self, history: History) -> History:
        web = Web()
        project = Project()

        for name, kind in SOURCES.items():
            try:
                history.apply(kind(project=project, web=web, today=self.today).records())
            except (FetchError, KeyError, IndexError, ValueError) as failure:
                self.failures.append(f"{name}: {failure}")

        history.updated = self.today

        return history


def report(failure: str) -> str:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return f"::error title=Download source failed::{failure}"

    return f"error: {failure}"


def warning(message: str) -> str:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return f"::warning title=Downloads charts::{message}"

    return f"warning: {message}"


def collect(args: argparse.Namespace) -> int:
    today = datetime.now(timezone.utc).date().isoformat()
    collection = Collection(today=today)
    collection.run(History.load(DATA)).save(DATA)
    print(f"downloads written to {DATA.relative_to(ROOT).as_posix()}")

    for failure in collection.failures:
        print(report(failure), file=sys.stderr)

    return 1 if args.strict and collection.failures else 0


def render(args: argparse.Namespace) -> int:
    import seraplot

    history = History.load(DATA)
    figures = build_all(history)

    try:
        written = Renderer(folder=CHARTS, sp=seraplot).render(figures)
    except MissingFeature as missing:
        print(warning(f"charts kept as they are: {missing}"), file=sys.stderr)

        if not args.if_supported:
            return 1

        written = []

    page = Page(root=ROOT, history=history, figures=figures).render()
    badges = publish(history, BADGES)

    for path in [*written, page, *badges]:
        print(f"rendered {path.relative_to(ROOT).as_posix()}")

    return 0


COMMANDS = {
    "collect": collect,
    "render": render,
}


def options(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Collect SeraPlot download counts, draw the page and write the badges.",
    )
    parser.add_argument("command", choices=[*COMMANDS, "all"])
    parser.add_argument("--strict", action="store_true", help="fail when a source fails")
    parser.add_argument(
        "--if-supported",
        action="store_true",
        help="skip the charts quietly when the installed seraplot lacks a feature they need",
    )

    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = options(argv)
    steps = list(COMMANDS) if args.command == "all" else [args.command]

    for step in steps:
        status = COMMANDS[step](args)

        if status:
            return status

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
