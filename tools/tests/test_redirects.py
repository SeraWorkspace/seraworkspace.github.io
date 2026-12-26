from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def test_the_old_downloads_page_leads_to_the_home_page_section() -> None:
    html = (ROOT / "downloads.html").read_text(encoding="utf-8")
    home = (ROOT / "index.html").read_text(encoding="utf-8")

    assert 'http-equiv="refresh" content="0; url=/#downloads"' in html
    assert 'content="noindex"' in html
    assert 'id="downloads"' in home
