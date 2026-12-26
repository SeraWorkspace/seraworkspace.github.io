from dataclasses import dataclass, field

from collect.web import FetchError, Web

from .history import Checked, History, Stamp
from .sources import SOURCES, Project

FAILURES = (FetchError, KeyError, IndexError, TypeError, ValueError, SyntaxError)


@dataclass(slots=True)
class Collection:
    today: str
    web: Web = field(default_factory=Web)
    project: Project = field(default_factory=Project)
    failures: list[str] = field(default_factory=list)

    def run(self, history: History) -> History:
        for name, kind in SOURCES.items():
            source = kind(project=self.project, web=self.web, today=self.today)

            try:
                records = list(source.records())
            except FAILURES as failure:
                self.failures.append(f"{name}: {failure}")
                continue

            stamp = Stamp(updated=self.today, url=source.home)
            history.apply([*records, Checked(source=name, stamp=stamp)])
            history.updated = self.today

        for name in history.sources.keys() - SOURCES.keys():
            history.sources.pop(name)

        return history
