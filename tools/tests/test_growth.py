import math
import re

import pytest
from test_downloads import history

from downloads import dress
from downloads.breakdowns import MOST_BLOCKS, block_for
from downloads.catalog import build_all
from downloads.figures import Figure, Line
from downloads.history import Snapshot


def drawn(name: str, *readings: Snapshot) -> Figure:
    figures = {figure.name: figure for figure in build_all(history().apply(readings))}

    return figures[name]


def test_every_registry_has_a_line() -> None:
    figure = drawn("growth-everyone")

    assert [line.key for line in figure.lines] == [
        "pypi",
        "npm",
        "jsdelivr",
        "github",
        "marketplace",
        "nuget",
    ]


def test_a_running_total_starts_at_the_first_reading() -> None:
    figure = drawn("growth-everyone", Snapshot("nuget.total", "2026-12-04", 38))
    nuget = figure.lines[-1]

    assert nuget.values == (None, None, None, 38, 40)
    assert nuget.known == (3, 4)
    assert "first reading, 2026-12-04" in figure.caption


def test_a_missing_reading_is_not_filled_in_the_table_or_the_tooltip() -> None:
    line = Line(key="a", name="A", values=(None, 2, None, 5, None))

    assert [math.isnan(value) for value in line.readings] == [True, False, True, False, True]
    assert line.filled == [2, 2, 2, 5, 5]


def test_people_are_drawn_only_where_a_registry_names_them() -> None:
    figure = drawn("growth-people")

    assert [line.key for line in figure.lines] == ["people-pypi", "people-marketplace"]
    silent, partial = figure.caption.split(" never say who downloads")

    for name in ("npm", "jsDelivr"):
        assert name in silent

    for name in ("NuGet", "GitHub"):
        assert name in partial


def test_the_drawn_line_is_cut_to_the_known_days() -> None:
    html = (
        '<polyline data-series="0" fill="none" points="1,1 2,2 3,3 4,4"/>'
        '<polyline data-series="1" fill="none" points="1,9 2,9 3,9 4,8"/>'
    )

    points = re.findall(r'points="([^"]*)"', dress.trim(html, [(0, 3), (2, 3)]))

    assert points == ["1,1 2,2 3,3 4,4", "3,9 4,8"]


@pytest.mark.parametrize(
    ("highest", "block"),
    [(3, 1), (12, 1), (13, 2), (240, 20), (397, 50), (3110, 500), (0, 1)],
)
def test_a_block_is_a_round_number(highest: int, block: int) -> None:
    assert block_for([highest]) == block
    assert highest / block <= MOST_BLOCKS


def test_a_block_is_as_long_as_its_count() -> None:
    html = '<svg data-sp="132,36,400,96">'

    assert dress.block_length(html, series=[[200, 50]], block=50, across=True) == 100
    assert dress.block_length(html, series=[[10, 2], [86, 9]], block=48, across=False) == 48
