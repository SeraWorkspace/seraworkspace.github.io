from dataclasses import dataclass, field
from pathlib import Path

from downloads.web import FetchError, Web

from .model import Community, Section
from .sources import SOURCES, GitHub

FAILURES = (FetchError, KeyError, IndexError, TypeError, ValueError, OSError)

ORGANIZATION = "SeraWorkspace"


@dataclass(slots=True)
class Collection:
    today: str
    assets: Path
    web: Web = field(default_factory=Web)
    organization: str = ORGANIZATION
    failures: list[str] = field(default_factory=list)

    def run(self, community: Community) -> Community:
        github = GitHub(web=self.web, organization=self.organization)

        for name, kind in SOURCES.items():
            source = kind(github=github, assets=self.assets)

            try:
                value = source.value()
            except FAILURES as failure:
                self.failures.append(f"{name}: {failure}")
                continue

            community.sections[name] = Section(
                updated=self.today,
                url=source.home,
                value=value,
            )

        return community
