import io
import json
from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any, ClassVar, TypeVar

from downloads.web import Web
from PIL import Image

from .people import is_person

SourceType = TypeVar("SourceType", bound=type["Source"])

SOURCES: dict[str, type["Source"]] = {}

API = "https://api.github.com"

PAGE = 100

SHOWN_ISSUES = 4

SHOWN_DISCUSSIONS = 3

AVATAR = 192


def source(cls: SourceType) -> SourceType:
    SOURCES[cls.name] = cls

    return cls


class GitHub:
    def __init__(self, *, web: Web, organization: str) -> None:
        self.web = web
        self.organization = organization

    @property
    def home(self) -> str:
        return f"https://github.com/{self.organization}"

    def pages(self, path: str, **query: str) -> Iterator[dict[str, Any]]:
        number = 1

        while True:
            pairs = {**query, "per_page": str(PAGE), "page": str(number)}
            tail = "&".join(f"{key}={value}" for key, value in pairs.items())
            batch = self.web.json(f"{API}/{path}?{tail}")

            yield from batch

            if len(batch) < PAGE:
                return

            number += 1

    @cached_property
    def repositories(self) -> tuple[str, ...]:
        found = self.pages(f"orgs/{self.organization}/repos", type="public")

        return tuple(
            sorted(
                repository["name"]
                for repository in found
                if not repository["private"] and not repository["archived"]
            )
        )

    def graph(self, query: str, **variables: Any) -> dict[str, Any]:
        body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
        answer = self.web.json(f"{API}/graphql", body=body)

        return answer["data"]


@dataclass(frozen=True, slots=True)
class Source(ABC):
    name: ClassVar[str]

    github: GitHub
    assets: Path

    @property
    def home(self) -> str:
        return self.github.home

    @abstractmethod
    def value(self) -> Any: ...


@source
@dataclass(frozen=True, slots=True)
class Contributors(Source):
    name: ClassVar[str] = "contributors"

    folder: ClassVar[str] = "assets/team"

    def commits(self) -> dict[str, dict[str, int]]:
        found: dict[str, dict[str, int]] = defaultdict(dict)

        for repository in self.github.repositories:
            path = f"repos/{self.github.organization}/{repository}/contributors"

            for account in self.github.pages(path):
                if is_person(account):
                    found[account["login"]][repository] = account["contributions"]

        return found

    def avatar(self, login: str, url: str) -> str:
        path = self.assets / self.folder / f"{login}.webp"
        path.parent.mkdir(parents=True, exist_ok=True)

        with Image.open(io.BytesIO(self.github.web.read(url))) as picture:
            picture.convert("RGB").resize((AVATAR, AVATAR)).save(path, quality=82)

        return f"/{self.folder}/{login}.webp"

    def person(self, login: str, commits: dict[str, int]) -> dict[str, Any]:
        profile = self.github.web.json(f"{API}/users/{login}")
        ranked = sorted(commits, key=lambda name: -commits[name])

        return {
            "login": login,
            "name": profile["name"] or login,
            "url": profile["html_url"],
            "avatar": self.avatar(login, profile["avatar_url"]),
            "commits": sum(commits.values()),
            "repositories": ranked,
        }

    def value(self) -> list[dict[str, Any]]:
        people = [self.person(login, commits) for login, commits in self.commits().items()]

        return sorted(people, key=lambda person: (-person["commits"], person["login"]))


@source
@dataclass(frozen=True, slots=True)
class OpenIssues(Source):
    name: ClassVar[str] = "issues"

    labels: ClassVar[tuple[str, ...]] = ("good first issue", "help wanted")

    excluded: ClassVar[frozenset[str]] = frozenset({"bug"})

    def is_idea(self, issue: dict[str, Any]) -> bool:
        if "pull_request" in issue:
            return False

        return not any(label["name"].lower() in self.excluded for label in issue["labels"])

    def found(self, label: str) -> list[dict[str, Any]]:
        quoted = label.replace(" ", "%20")
        issues = [
            {
                "title": issue["title"],
                "url": issue["html_url"],
                "repository": repository,
                "updated": issue["updated_at"][:10],
            }
            for repository in self.github.repositories
            for issue in self.github.pages(
                f"repos/{self.github.organization}/{repository}/issues",
                labels=quoted,
                state="open",
            )
            if self.is_idea(issue)
        ]

        return sorted(issues, key=lambda issue: (issue["updated"], issue["url"]), reverse=True)

    def spread(self, issues: list[dict[str, Any]], taken: set[str]) -> list[dict[str, Any]]:
        fresh = [issue for issue in issues if issue["url"] not in taken]
        queues: dict[str, list[dict[str, Any]]] = defaultdict(list)

        for issue in fresh:
            queues[issue["repository"]].append(issue)

        picked: list[dict[str, Any]] = []

        while len(picked) < SHOWN_ISSUES and any(queues.values()):
            for queue in queues.values():
                if queue and len(picked) < SHOWN_ISSUES:
                    picked.append(queue.pop(0))

        return picked

    def value(self) -> list[dict[str, Any]]:
        taken: set[str] = set()
        boards: list[dict[str, Any]] = []

        for label in self.labels:
            issues = self.found(label)
            shown = self.spread(issues, taken)
            taken.update(issue["url"] for issue in shown)
            search = "+".join(
                (
                    f"org%3A{self.github.organization}",
                    f"label%3A%22{label.replace(' ', '+')}%22",
                    *(f"-label%3A{name}" for name in sorted(self.excluded)),
                )
            )

            boards.append(
                {
                    "label": label,
                    "total": len(issues),
                    "url": f"https://github.com/issues?q=is%3Aopen+is%3Aissue+{search}",
                    "shown": shown,
                }
            )

        return boards


@source
@dataclass(frozen=True, slots=True)
class Discussions(Source):
    name: ClassVar[str] = "discussions"

    repository: ClassVar[str] = "Sera-workspace"

    query: ClassVar[str] = """
        query($owner: String!, $name: String!, $first: Int!) {
          repository(owner: $owner, name: $name) {
            discussions(first: $first, orderBy: {field: UPDATED_AT, direction: DESC}) {
              totalCount
              nodes { title url updatedAt }
            }
          }
        }
    """

    @property
    def home(self) -> str:
        return f"{self.github.home}/{self.repository}/discussions"

    def value(self) -> dict[str, Any]:
        answer = self.github.graph(
            self.query,
            owner=self.github.organization,
            name=self.repository,
            first=SHOWN_DISCUSSIONS,
        )
        found = answer["repository"]["discussions"]

        return {
            "total": found["totalCount"],
            "shown": [
                {
                    "title": node["title"],
                    "url": node["url"],
                    "updated": node["updatedAt"][:10],
                }
                for node in found["nodes"]
            ],
        }
