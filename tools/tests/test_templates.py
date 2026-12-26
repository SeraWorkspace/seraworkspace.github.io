import re
from collections.abc import Iterator
from pathlib import Path

import pytest

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"

PAGES = sorted(TEMPLATES.rglob("*.html.j2"))

HIDDEN = re.compile(r"<(script|style|pre|code)\b.*?</\1>", re.DOTALL)

EXPRESSION = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.DOTALL)

TAG = re.compile(r"<[^>]*>")

LITERAL = re.compile(r"\"([^\"]*)\"|'([^']*)'")

NAMES = re.compile(r"\b(?:[23]D|PyO3|MP4)\b")

NOT_PROSE = ("/", "(", "<", "=", "_", "#")


def prose(expression: str) -> Iterator[str]:
    for double, single in LITERAL.findall(expression):
        text = double or single

        if " " in text and not any(mark in text for mark in NOT_PROSE):
            yield text


def visible(source: str) -> Iterator[str]:
    shown = HIDDEN.sub(" ", source)

    for expression in EXPRESSION.findall(shown):
        yield from prose(expression)

    yield from TAG.sub("\n", EXPRESSION.sub(" ", shown)).splitlines()


def typed_numbers(source: str) -> list[str]:
    return [line.strip() for line in visible(source) if re.search(r"\d", NAMES.sub("", line))]


@pytest.mark.parametrize("path", PAGES, ids=lambda path: path.name)
def test_no_number_is_typed_in_a_template(path: Path) -> None:
    assert typed_numbers(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    "source",
    [
        "<p>107 families</p>",
        '{{ ui.heading("a", "Downloads", "The last 90 days") }}',
        '{% set note = "released in 2026" %}',
    ],
)
def test_a_typed_number_is_caught(source: str) -> None:
    assert typed_numbers(source)


@pytest.mark.parametrize(
    "source",
    [
        "<p>{{ facts.catalog.families }} families in 2D and 3D</p>",
        '<img width="72" height="72">',
        "<pre><code>values=[24, 38]</code></pre>",
    ],
)
def test_facts_and_code_samples_pass(source: str) -> None:
    assert typed_numbers(source) == []
