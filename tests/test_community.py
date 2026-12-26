import io
import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from collect.community.collection import Collection
from collect.community.model import Community
from collect.community.people import is_person
from collect.web import FetchError


@pytest.mark.parametrize(
    ("login", "kind", "person"),
    [
        ("ada", "User", True),
        ("abbot", "User", True),
        ("claudette", "User", True),
        ("codex", "User", False),
        ("Claude", "User", False),
        ("Copilot", "User", False),
        ("copilot-swe-agent", "User", False),
        ("github-actions[bot]", "Bot", False),
        ("renovate[bot]", "User", False),
    ],
)
def test_only_people_join_the_team(login: str, kind: str, person: bool) -> None:
    assert is_person({"login": login, "type": kind}) is person


def picture() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), "navy").save(buffer, format="PNG")

    return buffer.getvalue()


def issue(number: int, repository: str, **extra: Any) -> dict[str, Any]:
    return {
        "title": f"Issue {number}",
        "html_url": f"https://github.com/o/{repository}/issues/{number}",
        "updated_at": f"2026-12-{number:02}T00:00:00Z",
        "labels": [],
        **extra,
    }


class FakeWeb:
    def read(self, url: str, **options: Any) -> bytes:
        return picture()

    def json(self, url: str, *, body: bytes | None = None) -> Any:
        if body is not None:
            return {"data": {"repository": {"discussions": {"totalCount": 0, "nodes": []}}}}

        if "/repos?" in url:
            return [
                {"name": "one", "private": False, "archived": False},
                {"name": "two", "private": False, "archived": False},
                {"name": "hidden", "private": True, "archived": False},
            ]

        assert "/hidden/" not in url

        if "/contributors?" in url:
            return [
                {"login": "ada", "type": "User", "contributions": 3},
                {"login": "codex", "type": "User", "contributions": 1},
            ]

        if "/issues?" in url:
            repository = "one" if "/one/" in url else "two"

            return [
                issue(1, repository),
                issue(2, repository),
                issue(3, repository, pull_request={}),
                issue(4, repository, labels=[{"name": "Bug"}]),
            ]

        return {
            "name": None,
            "html_url": "https://github.com/ada",
            "avatar_url": "https://example.org/ada.png",
        }


def test_the_team_and_the_issues_come_from_github(tmp_path: Path) -> None:
    collection = Collection(today="2026-12-26", assets=tmp_path, web=FakeWeb())
    community = collection.run(Community())
    people = community.value("contributors")
    boards = community.value("issues")
    shown = [entry["url"] for board in boards for entry in board["shown"]]

    assert collection.failures == []
    assert [(person["login"], person["commits"]) for person in people] == [("ada", 6)]
    assert (tmp_path / "assets" / "team" / "ada.webp").exists()
    assert [board["total"] for board in boards] == [4, 4]
    assert len(shown) == len(set(shown))
    assert not any(url.endswith("/4") for url in shown)
    assert all("-label%3Abug" in board["url"] for board in boards)


def test_a_github_failure_keeps_the_last_section(tmp_path: Path) -> None:
    class Offline(FakeWeb):
        def json(self, url: str, **options: Any) -> Any:
            raise FetchError(url)

    known = Collection(today="2026-12-01", assets=tmp_path, web=FakeWeb()).run(Community())
    before = json.dumps(known.tree())
    later = Collection(today="2026-12-26", assets=tmp_path, web=Offline())

    assert json.dumps(later.run(known).tree()) == before
    assert len(later.failures) == len(known.sections)
