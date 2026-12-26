from collect.downloads.history import History

from . import breakdowns, growth
from .figures import FIGURES, Figure

MODULES = (breakdowns, growth)


def build_all(history: History) -> list[Figure]:
    made = (maker(history) for maker in FIGURES.values())

    return [item for item in made if item is not None]
