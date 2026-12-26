import re
from collections.abc import Mapping
from typing import Any

TOOLS: frozenset[str] = frozenset(
    {
        "aider",
        "amp",
        "anthropic",
        "bot",
        "chatgpt",
        "claude",
        "codex",
        "coderabbit",
        "copilot",
        "cursor",
        "cursoragent",
        "dependabot",
        "devin",
        "gemini",
        "github-actions",
        "gpt",
        "imgbot",
        "jules",
        "openai",
        "pre-commit-ci",
        "renovate",
        "windsurf",
    }
)

WORDS = re.compile(r"[a-z]+")


def is_person(account: Mapping[str, Any]) -> bool:
    login = account["login"].lower()

    if account.get("type") != "User" or login.endswith("[bot]"):
        return False

    return login not in TOOLS and TOOLS.isdisjoint(WORDS.findall(login))
