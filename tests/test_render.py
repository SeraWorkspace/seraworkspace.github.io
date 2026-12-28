import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from jinja2 import UndefinedError

from collect.facts import Facts
from layout import HERE, Settings
from pages.render import MissingVisual, Site

FIXTURES = Path(__file__).parent / "fixtures"

BANNED = ("SeraML", "SeraDFrame", "DFrame", "seraml")


class Outline(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.headings: list[int] = []
        self.ld: list[str] = []
        self.inside_ld = False
        self.meta: dict[str, str] = {}
        self.links: dict[str, str] = {}
        self.images: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}

        if re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))

        if tag == "script" and values.get("type") == "application/ld+json":
            self.inside_ld = True

        if tag == "meta" and "name" in values:
            self.meta[values["name"]] = values.get("content", "")

        if tag == "link" and values.get("rel") == "canonical":
            self.links["canonical"] = values["href"]

        if tag == "img":
            self.images.append(values)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self.inside_ld = False

    def handle_data(self, data: str) -> None:
        if self.inside_ld:
            self.ld.append(data)


def build(pages: Site) -> Path:
    pages.render(pages.layout.dist)

    return pages.layout.dist / "index.html"


def parse(path: Path) -> Outline:
    outline = Outline()
    outline.feed(path.read_text(encoding="utf-8"))

    return outline


def test_fixture_renders_the_facts(pages: Site) -> None:
    html = build(pages).read_text(encoding="utf-8")
    facts = Facts.load(FIXTURES / "facts.json")

    assert "{{" not in html
    assert "{%" not in html
    assert f"{facts.value('catalog.families')} chart families" in html
    assert f"seraplot {facts.value('release.version')}" in html
    assert "the development version of seraplot, build abc1234" in html
    assert "pip install seraplot" in html
    assert "npm install seraplot" in html


def test_seo_basics(pages: Site) -> None:
    outline = parse(build(pages))
    title = re.search(
        r"<title>(.*?)</title>", (pages.layout.dist / "index.html").read_text(encoding="utf-8")
    ).group(1)

    assert outline.headings.count(1) == 1
    assert outline.headings[0] == 1
    assert all(
        later - earlier <= 1 for earlier, later in zip(outline.headings, outline.headings[1:])
    )
    assert len(title) <= 60
    assert len(outline.meta["description"]) <= 155
    assert outline.links["canonical"] == "https://seraworkspace.github.io/"
    assert all(image.get("alt") is not None for image in outline.images)


def test_structured_data(pages: Site) -> None:
    outline = parse(build(pages))
    graph = json.loads("".join(outline.ld))["@graph"]
    kinds = {node["@type"]: node for node in graph}
    application = kinds["SoftwareApplication"]
    facts = Facts.load(FIXTURES / "facts.json")

    assert {"Organization", "WebSite", "SoftwareApplication"} <= set(kinds)
    assert application["softwareVersion"] == facts.value("release.version")
    assert application["offers"]["price"] == "0"
    assert application["operatingSystem"]
    assert application["applicationCategory"] == "DeveloperApplication"
    assert application["downloadUrl"].startswith("https://pypi.org/")


def test_sitemap_has_lastmod(pages: Site) -> None:
    build(pages)
    sitemap = (pages.layout.dist / "sitemap-root.xml").read_text(encoding="utf-8")

    assert re.search(r"<lastmod>\d{4}-\d{2}-\d{2}</lastmod>", sitemap)


def test_unfinished_products_stay_off_the_page(pages: Site) -> None:
    build(pages)

    for name in ("index.html", "sitemap-root.xml", "sitemap.xml"):
        text = (pages.layout.dist / name).read_text(encoding="utf-8")

        assert not any(word in text for word in BANNED)


def test_missing_fact_fails_loudly(pages: Site) -> None:
    pages.facts.entries.pop("catalog.families")

    with pytest.raises(UndefinedError):
        build(pages)


def test_missing_visual_group_fails_loudly(pages: Site) -> None:
    manifest = json.loads(pages.layout.visuals.read_text(encoding="utf-8"))
    trimmed = {name: entry for name, entry in manifest.items() if entry["group"] != "gallery"}
    pages.layout.visuals.write_text(json.dumps(trimmed), encoding="utf-8")

    with pytest.raises(MissingVisual):
        build(pages)


def test_rendering_is_stable(pages: Site) -> None:
    first = build(pages).read_text(encoding="utf-8")

    assert build(pages).read_text(encoding="utf-8") == first


def test_pulse_video_loads_on_demand(pages: Site) -> None:
    html = build(pages).read_text(encoding="utf-8")
    video = re.search(r"<video[^>]*>", html).group()

    for attribute in ("controls", "muted", "playsinline", 'preload="none"', "poster="):
        assert attribute in video

    assert "autoplay" not in video
    assert 'type="video/webm"' in html
    assert 'type="video/mp4"' in html


def test_code_is_highlighted_at_build_time(pages: Site) -> None:
    html = build(pages).read_text(encoding="utf-8")

    assert '<span class="kn">import</span>' in html
    assert '<span class="nf">bar</span>' in html
    assert "Count them yourself" not in html


def test_the_downloads_live_in_the_home_page(pages: Site) -> None:
    html = build(pages).read_text(encoding="utf-8")

    assert '<section class="section downloads" id="downloads"' in html
    assert 'href="https://seraworkspace.github.io/#downloads"' in html
    assert "downloads.html" not in html.replace("/assets/downloads", "")
    assert "pypistats" not in html
    assert "Maps, from a country" not in html


def test_the_community_shows_people_and_open_issues(pages: Site) -> None:
    html = build(pages).read_text(encoding="utf-8")
    community = json.loads((FIXTURES / "community.json").read_text(encoding="utf-8"))

    for person in community["contributors"]["value"]:
        assert person["name"] in html

    for board in community["issues"]["value"]:
        assert f"{board['total']} open" in html
        assert all(issue["url"] in html for issue in board["shown"])


def test_charts_older_than_the_counts_say_so(pages: Site) -> None:
    assert "last drawn on" not in build(pages).read_text(encoding="utf-8")

    pages.layout.drawn.write_text('{"updated": "2026-11-30", "version": "2.8.9"}')

    assert "last drawn on" in build(pages).read_text(encoding="utf-8")


def test_the_weight_of_a_page_is_the_size_of_its_file() -> None:
    site = Site(layout=HERE, settings=Settings.load(HERE.settings), facts=Facts.load(HERE.facts))
    page = HERE.demos / "explore-a-trace.html"

    assert site.weight("/demos/explore-a-trace.html") == f"{page.stat().st_size / 1024:.1f}"


def test_the_demo_offered_for_download_needs_no_network() -> None:
    page = (HERE.demos / "explore-a-trace.html").read_text(encoding="utf-8")

    assert not re.search(r"""(?:src|href)=["']?https?://|fetch\(|@import|url\(["']?https?:""", page)
