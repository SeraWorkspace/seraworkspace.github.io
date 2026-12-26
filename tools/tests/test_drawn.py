from pathlib import Path

import pytest

from sitegen.drawn import Drawn


@pytest.mark.parametrize(
    ("version", "released", "label"),
    [
        ("2.8.9.post5", True, "seraplot 2.8.9.post5"),
        ("2.9.0.dev1+g106cdd52", False, "the development version of seraplot, build 106cdd52"),
        ("2.9.0-dev.1+g106cdd52", False, "the development version of seraplot, build 106cdd52"),
        ("2.9.0.dev1", False, "the development version of seraplot"),
    ],
)
def test_the_page_names_the_version_that_drew_it(
    version: str,
    released: bool,
    label: str,
) -> None:
    drawn = Drawn(updated="2026-12-26", version=version)

    assert drawn.released is released
    assert drawn.label == label


def test_the_record_survives_a_round_trip(tmp_path: Path) -> None:
    drawn = Drawn(updated="2026-12-26", version="2.9.0")

    assert Drawn.load(drawn.save(tmp_path / "images.json")) == drawn
