from pathlib import Path

import pytest

from pages.assemble import Assembly
from pages.render import Site

PUBLIC = (
    "index.html",
    "404.html",
    "downloads.html",
    "robots.txt",
    "sitemap.xml",
    "sitemap-root.xml",
    "favicon.ico",
    "badges/downloads.json",
    "badges/installs.json",
    "badges/pypi.svg",
    "badges/large/release.svg",
    "assets/404.css",
    "assets/site.css",
    "assets/site.js",
    "assets/logo.png",
    "fonts/sera-display.woff2",
)


@pytest.fixture
def dist(pages: Site) -> Path:
    Assembly(layout=pages.layout, settings=pages.settings, site=pages).run()

    return pages.layout.dist


@pytest.mark.parametrize("path", PUBLIC)
def test_every_public_url_is_built(dist: Path, path: str) -> None:
    assert (dist / path).is_file()


def test_the_indexnow_key_comes_from_the_settings(dist: Path, pages: Site) -> None:
    key = pages.settings.indexnow_key

    assert (dist / f"{key}.txt").read_text(encoding="utf-8") == key


def test_the_old_downloads_page_leads_to_the_home_page_section(dist: Path) -> None:
    html = (dist / "downloads.html").read_text(encoding="utf-8")
    home = (dist / "index.html").read_text(encoding="utf-8")

    assert 'http-equiv="refresh" content="0; url=/#downloads"' in html
    assert 'content="noindex"' in html
    assert 'id="downloads"' in home


def test_stale_files_leave_the_build(dist: Path, pages: Site) -> None:
    (dist / "old.html").write_text("old", encoding="utf-8")
    Assembly(layout=pages.layout, settings=pages.settings, site=pages).run()

    assert not (dist / "old.html").exists()


def test_templates_and_settings_are_not_published(dist: Path) -> None:
    assert not list(dist.rglob("*.j2"))
    assert not (dist / "settings.json").exists()
