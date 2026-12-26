import sys
from collections.abc import Iterable
from dataclasses import dataclass, field

from .model import Facts, MissingFact
from .sources import SOURCES, Context, Source
from .web import SourceError, Web

ORDER = ("pypi", "probe", "docs", "packages", "benchmarks", "audit", "companions")


@dataclass(frozen=True, slots=True)
class Failure:
    source: str
    message: str
    detail: str = ""

    def __str__(self) -> str:
        return f"{self.source}: {self.message}"


@dataclass(slots=True)
class Collector:
    context: Context = field(default_factory=Context)
    web: Web = field(default_factory=Web)
    order: tuple[str, ...] = ORDER
    failures: list[Failure] = field(default_factory=list)

    def sources(self) -> Iterable[Source]:
        for name in self.order:
            yield SOURCES[name](context=self.context, web=self.web)

    def run(self) -> Facts:
        facts = Facts()

        for source in self.sources():
            try:
                facts.add(list(source.collect(facts)))
            except (SourceError, MissingFact, KeyError, ValueError, TypeError, OSError) as error:
                failure = Failure(
                    source=source.name,
                    message=str(error),
                    detail=getattr(error, "detail", ""),
                )
                self.failures.append(failure)
                print(f"warning: {failure}", file=sys.stderr)

                if failure.detail:
                    print(failure.detail, file=sys.stderr)

        return facts
