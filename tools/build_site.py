import argparse
import os
import sys
from pathlib import Path

from sitegen.facts import Collector, Facts, Failure
from sitegen.scene import Paths

ROOT = Path(__file__).resolve().parent.parent

FACTS = ROOT / "data" / "facts.json"


def headline(failure: Failure) -> str:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return f"::error title=Fact source {failure.source} failed::{failure.message}"

    return f"error: fact source {failure}"


def collect(args: argparse.Namespace) -> int:
    collector = Collector()
    facts = collector.run()
    facts.save(FACTS)
    print(f"{len(facts.entries)} facts written to {FACTS.relative_to(ROOT).as_posix()}")

    for failure in collector.failures:
        print(headline(failure), file=sys.stderr)

    return 1 if args.strict and collector.failures else 0


def visuals(args: argparse.Namespace) -> int:
    from sitegen.visuals import Visuals

    runner = Visuals(paths=Paths(root=ROOT), facts=Facts.load(FACTS))
    runner.run(names=tuple(args.names), groups=tuple(args.group))

    return 0


def render(args: argparse.Namespace) -> int:
    from sitegen.render import Site

    for path in Site(root=ROOT, facts=Facts.load(FACTS)).render():
        print(f"rendered {path.relative_to(ROOT).as_posix()}")

    return 0


COMMANDS = {
    "collect": collect,
    "visuals": visuals,
    "render": render,
}


def options(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build seraworkspace.github.io from the latest published SeraPlot release.",
    )
    parser.add_argument("command", choices=[*COMMANDS, "all"])
    parser.add_argument("names", nargs="*", help="scene names for the visuals command")
    parser.add_argument("--group", action="append", default=[], help="render one group of scenes")
    parser.add_argument("--strict", action="store_true", help="fail when a fact source fails")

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
