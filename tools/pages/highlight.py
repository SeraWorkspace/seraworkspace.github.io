import re
from collections.abc import Iterator
from functools import cache

from markupsafe import Markup, escape
from pygments import highlight
from pygments.filter import Filter
from pygments.formatters import HtmlFormatter
from pygments.lexer import Lexer
from pygments.lexers import get_lexer_by_name
from pygments.token import Name, Punctuation, Text, Whitespace, _TokenType

LEXERS = {
    "python": "python",
    "javascript": "javascript",
    "csharp": "csharp",
    "java": "java",
    "cpp": "cpp",
    "shell": "bash",
    "text": "text",
}

TEXT_BLOCK = re.compile(r'"""[\s\S]*?"""')

BLOCKS = {
    "csharp": TEXT_BLOCK,
    "java": TEXT_BLOCK,
}

CALLABLE = (Name, Name.Other, Name.Attribute, Name.Builtin)

GAPS = (Text, Whitespace)

Token = tuple[_TokenType, str]


class CallNames(Filter):
    def filter(self, lexer: Lexer, stream: Iterator[Token]) -> Iterator[Token]:
        pending: list[Token] = []

        for token in stream:
            pending.append(token)

            if token[0] in GAPS:
                continue

            yield from self.settle(pending)
            pending = [pending[-1]]

        yield from pending

    def settle(self, pending: list[Token]) -> Iterator[Token]:
        kind, value = pending[-1]
        name, text = pending[0]
        opens = kind in Punctuation and value.startswith("(")

        if len(pending) > 1 and opens and name in CALLABLE:
            yield Name.Function, text
        elif len(pending) > 1:
            yield name, text

        yield from pending[1:-1]


class CommandNames(Filter):
    def filter(self, lexer: Lexer, stream: Iterator[Token]) -> Iterator[Token]:
        leading = True

        for kind, value in stream:
            if leading and kind is Text and value.strip():
                yield Name.Function, value
                leading = False
                continue

            leading = leading or "\n" in value

            yield kind, value


FILTERS: dict[str, tuple[type[Filter], ...]] = {
    "shell": (CommandNames,),
}


@cache
def formatter() -> HtmlFormatter:
    return HtmlFormatter(nowrap=True)


@cache
def lexer(language: str) -> Lexer:
    found = get_lexer_by_name(LEXERS.get(language, "text"), stripnl=False, ensurenl=False)

    for kind in FILTERS.get(language, (CallNames,)):
        found.add_filter(kind())

    return found


def tokens(code: str, language: str) -> str:
    html = highlight(code, lexer(language), formatter())

    return html if code.endswith("\n") else html.rstrip("\n")


def pieces(code: str, language: str) -> Iterator[str]:
    block = BLOCKS.get(language)
    cursor = 0

    for match in block.finditer(code) if block else ():
        yield tokens(code[cursor : match.start()], language)
        yield f'<span class="s">{escape(match.group())}</span>'
        cursor = match.end()

    yield tokens(code[cursor:], language)


def colour(code: str, language: str = "python") -> Markup:
    return Markup("".join(pieces(str(code), language)))
