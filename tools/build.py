import argparse
import os
import sys
from collections.abc import Callable
from datetime import datetime, timezone

from collect.facts import Collector, Facts
from layout import HERE, Settings

PAGES = ("", "sitemap.xml", "sitemap-root.xml")

Command = Callable[[argparse.Namespace], int]

COMMANDS: dict[str, Command] = {}


def command(function: Command) -> Command:
    COMMANDS[function.__name__] = function

    return function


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
def facts(args: argparse.Namespace) -> int:
    collector = Collector()
    found = collector.run()
    failures = [str(failure) for failure in collector.failures]

    if failures and HERE.facts.exists():
        print(f"{HERE.shown(HERE.facts)} kept as it is")

        return report(failures, strict=args.strict)

    print(f"{len(found.entries)} facts written to {HERE.shown(found.save(HERE.facts))}")

    return report(failures, strict=args.strict)


@command
def counts(args: argparse.Namespace) -> int:
    from collect.downloads.collection import Collection
    from collect.downloads.history import History

    collection = Collection(today=today())
    path = collection.run(History.load(HERE.downloads)).save(HERE.downloads)
    print(f"wrote {HERE.shown(path)}")

    return report(collection.failures, strict=args.strict)


@command
def community(args: argparse.Namespace) -> int:
    from collect.community.collection import Collection
    from collect.community.model import Community

    collection = Collection(today=today(), assets=HERE.rendered)
    path = collection.run(Community.load(HERE.community)).save(HERE.community)
    print(f"wrote {HERE.shown(path)}")

    return report(collection.failures, strict=args.strict)


@command
def charts(args: argparse.Namespace) -> int:
    import seraplot

    from collect.downloads.history import History
    from stats.catalog import build_all
    from stats.charts import MissingFeature, Renderer

    history = History.load(HERE.downloads)
    renderer = Renderer(
        folder=HERE.download_charts,
        sp=seraplot,
        day=history.updated,
        record=HERE.drawn,
    )

    try:
        written = renderer.render(build_all(history))
    except MissingFeature as missing:
        return report([str(missing)], strict=not args.if_supported)

    print(f"{len(written)} charts drawn by seraplot {seraplot.__version__}")

    return 0


@command
def visuals(args: argparse.Namespace) -> int:
    from scenes.visuals import Visuals

    runner = Visuals(layout=HERE, facts=Facts.load(HERE.facts), today=today())

    if args.if_newer and not runner.outdated():
        print(f"images kept: drawn by {runner.last}, {runner.installed} is not newer")

        return 0

    runner.run(names=tuple(args.names), groups=tuple(args.group))

    return 0


@command
def site(args: argparse.Namespace) -> int:
    from pages.assemble import Assembly
    from pages.render import Site

    settings = Settings.load(HERE.settings)
    pages = Site(layout=HERE, settings=settings, facts=Facts.load(HERE.facts))

    for path in Assembly(layout=HERE, settings=settings, site=pages).run():
        print(f"built {HERE.shown(path)}")

    return 0


@command
def ping(args: argparse.Namespace) -> int:
    from pages.assemble import ping as announce

    status = announce(Settings.load(HERE.settings), pages=PAGES)
    print(f"IndexNow answered {status}")

    return 0


@command
def version(args: argparse.Namespace) -> int:
    print(Facts.load(HERE.facts).value("release.version"))

    return 0


def options(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read the sources, draw the charts and build the site into dist.",
    )
    parser.add_argument("command", choices=list(COMMANDS))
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

    return COMMANDS[args.command](args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
