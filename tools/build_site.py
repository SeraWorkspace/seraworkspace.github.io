import argparse
import os
import sys
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from sitegen.facts import Collector, Facts
from sitegen.scene import Paths

ROOT = Path(__file__).resolve().parent.parent

FACTS = ROOT / "data" / "facts.json"

DOWNLOADS = ROOT / "data" / "downloads.json"

COMMUNITY = ROOT / "data" / "community.json"

DRAWN = ROOT / "data" / "charts.json"

CHARTS = ROOT / "assets" / "downloads"

BADGES = ROOT / "badges"

Command = Callable[[argparse.Namespace], int]

COMMANDS: dict[str, Command] = {}


def command(function: Command) -> Command:
    COMMANDS[function.__name__] = function

    return function


def shown(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def report(failures: list[str], *, strict: bool) -> int:
    for failure in failures:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=Source failed, last value kept::{failure}")
        else:
            print(f"warning: last value kept: {failure}", file=sys.stderr)

    return 1 if strict and failures else 0


@command
def collect(args: argparse.Namespace) -> int:
    collector = Collector()
    facts = collector.run()
    failures = [str(failure) for failure in collector.failures]

    if failures and FACTS.exists():
        print(f"{shown(FACTS)} kept as it is")

        return report(failures, strict=args.strict)

    print(f"{len(facts.entries)} facts written to {shown(facts.save(FACTS))}")

    return report(failures, strict=args.strict)


@command
def counts(args: argparse.Namespace) -> int:
    from downloads.badges import publish
    from downloads.collection import Collection
    from downloads.history import History

    collection = Collection(today=today())
    history = collection.run(History.load(DOWNLOADS))

    for path in (history.save(DOWNLOADS), *publish(history, BADGES)):
        print(f"wrote {shown(path)}")

    return report(collection.failures, strict=args.strict)


@command
def community(args: argparse.Namespace) -> int:
    from community.collection import Collection
    from community.model import Community

    collection = Collection(today=today(), assets=ROOT)
    path = collection.run(Community.load(COMMUNITY)).save(COMMUNITY)
    print(f"wrote {shown(path)}")

    return report(collection.failures, strict=args.strict)


@command
def charts(args: argparse.Namespace) -> int:
    import seraplot
    from downloads.catalog import build_all
    from downloads.charts import MissingFeature, Renderer
    from downloads.history import History

    history = History.load(DOWNLOADS)
    renderer = Renderer(folder=CHARTS, sp=seraplot, day=history.updated, record=DRAWN)

    try:
        written = renderer.render(build_all(history))
    except MissingFeature as missing:
        return report([str(missing)], strict=not args.if_supported)

    print(f"{len(written)} charts drawn by seraplot {seraplot.__version__}")

    return 0


@command
def visuals(args: argparse.Namespace) -> int:
    from sitegen.visuals import Visuals

    runner = Visuals(paths=Paths(root=ROOT), facts=Facts.load(FACTS), today=today())

    if args.if_newer and not runner.outdated():
        print(f"images kept: drawn by {runner.last}, {runner.installed} is not newer")

        return 0

    runner.run(names=tuple(args.names), groups=tuple(args.group))

    return 0


@command
def render(args: argparse.Namespace) -> int:
    from sitegen.render import Site

    for path in Site(root=ROOT, facts=Facts.load(FACTS)).render():
        print(f"rendered {shown(path)}")

    return 0


def options(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build seraworkspace.github.io from the latest SeraPlot release and counts.",
    )
    parser.add_argument("command", choices=[*COMMANDS, "all"])
    parser.add_argument("names", nargs="*", help="scene names for the visuals command")
    parser.add_argument("--group", action="append", default=[], help="render one group of scenes")
    parser.add_argument("--strict", action="store_true", help="fail when a source fails")

    parser.add_argument(
        "--if-newer",
        action="store_true",
        help="keep the last images unless the installed seraplot is newer than theirs",
    )
    parser.add_argument(
        "--if-supported",
        action="store_true",
        help="keep the last charts when the installed seraplot cannot draw them",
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
