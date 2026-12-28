import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from collect.facts import Facts
from layout import HERE, Layout, Settings
from pages.render import Site

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def layout(tmp_path: Path) -> Iterator[Layout]:
    shutil.copytree(HERE.root / "site", tmp_path / "site")
    shutil.copytree(FIXTURES, tmp_path / "data")

    shutil.copytree(HERE.demos, tmp_path / "rendered" / "demos")
    (tmp_path / "rendered" / "assets").mkdir()
    (tmp_path / "dist").mkdir()

    yield Layout(root=tmp_path)


@pytest.fixture
def pages(layout: Layout) -> Iterator[Site]:
    yield Site(
        layout=layout,
        settings=Settings.load(layout.settings),
        facts=Facts.load(layout.facts),
    )
