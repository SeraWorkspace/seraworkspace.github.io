from pathlib import Path
from xml.etree import ElementTree

import pytest

from collect.downloads.history import History
from pages.render import Site
from stats.labels import FLAT, LARGE, STYLES, Label, Style, draw, tagged

NAMESPACE = "{http://www.w3.org/2000/svg}"

README_BADGES = (
    "community",
    "desktop",
    "docs",
    "downloads",
    "engine",
    "license",
    "maven",
    "methods",
    "npm",
    "nuget",
    "platforms",
    "pypi",
    "release",
    "rust",
    "vscode",
    "wasm",
)


@pytest.fixture
def folder(pages: Site, tmp_path: Path) -> Path:
    target = tmp_path / "badges"
    draw(pages.facts, History.load(pages.layout.downloads), target)

    return target


@pytest.mark.parametrize("style", STYLES, ids=("flat", "large"))
@pytest.mark.parametrize("name", README_BADGES)
def test_every_readme_badge_is_a_valid_image(folder: Path, name: str, style: Style) -> None:
    root = ElementTree.parse(folder / style.folder / f"{name}.svg").getroot()
    texts = [node.text for node in root.iter(f"{NAMESPACE}text")]

    assert root.tag == f"{NAMESPACE}svg"
    assert int(root.get("height")) == style.height
    assert len(texts) == 2 and all(texts)


def test_the_package_badges_show_the_collected_versions(folder: Path, pages: Site) -> None:
    versions = {item["id"]: item["version"] for item in pages.facts.value("languages.list")}

    assert f"v{versions['python']}" in (folder / "pypi.svg").read_text(encoding="utf-8")
    assert f"v{versions['java']}" in (folder / "maven.svg").read_text(encoding="utf-8")


def test_a_label_is_escaped() -> None:
    drawn = Label("x", "a<b", 'c"&d', "#000000").svg(FLAT)

    assert ElementTree.fromstring(drawn).get("aria-label") == 'a<b: c"&d'


def test_the_large_style_is_in_capitals() -> None:
    assert ">DOCS<" in Label("x", "docs", "y", "#000000").svg(LARGE)


@pytest.mark.parametrize("version", ["1.2.3", "v1.2.3"])
def test_a_version_has_one_prefix(version: str) -> None:
    assert tagged(version) == "v1.2.3"
