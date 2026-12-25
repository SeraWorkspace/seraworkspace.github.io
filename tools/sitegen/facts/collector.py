import sys
from collections.abc import Iterable
from dataclasses import dataclass, field

from .model import Facts, MissingFact
from .sources import SOURCES, Context, Source
from .web import SourceError, Web

ORDER = ("pypi", "probe", "docs", "packages", "benchmarks", "audit", "companions")


@dataclass(slots=True)
class Collector:
    context: Context = field(default_factory=Context)
    web: Web = field(default_factory=Web)
    order: tuple[str, ...] = ORDER
    failures: list[str] = field(default_factory=list)

    def sources(self) -> Iterable[Source]:
        for name in self.order:
            yield SOURCES[name](context=self.context, web=self.web)

    def run(self) -> Facts:
        facts = Facts()

        for source in self.sources():
            try:
                facts.add(list(source.collect(facts)))
            except (SourceError, MissingFact, KeyError, ValueError, TypeError, OSError) as failure:
                message = f"{source.name}: {failure}"
                self.failures.append(message)
                print(f"warning: {message}", file=sys.stderr)

        return facts
