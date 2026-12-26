import pytest

from sitegen.highlight import colour

SAMPLES = {
    "python": ('sp.bar("Sales", values=[1, 2])', ("nf", "s2", "mi")),
    "javascript": ('const sp = require("seraplot");', ("kd", "nf", "s2")),
    "csharp": ('Api.Call("Bar", """\n{"a": 1}\n""").Save("c.html");', ("nf", "s")),
    "java": ('try (Chart c = Api.call("bar", """\n{}""")) {}', ("k", "nf", "s")),
    "cpp": ('#include "chart.hpp"\nint main() { chart.save("c.html"); }', ("cp", "kt", "nf")),
    "shell": ("pip install seraplot", ("nf",)),
}


@pytest.mark.parametrize("language", SAMPLES)
def test_each_language_gets_token_classes(language: str) -> None:
    code, classes = SAMPLES[language]
    html = colour(code, language)

    for name in classes:
        assert f'class="{name}"' in html


def test_text_blocks_stay_one_string() -> None:
    html = colour('Api.Call("""\n{"a": 1}\n""")', "csharp")

    assert html.count('<span class="s">&#34;&#34;&#34;') == 1


def test_markup_is_escaped() -> None:
    assert "&lt;b&gt;" in colour('"<b>"', "python")
