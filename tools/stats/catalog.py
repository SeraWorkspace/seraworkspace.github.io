from collect.downloads.history import History

from . import breakdowns
from .figures import FIGURES, Figure

MODULES = (breakdowns,)


def build_all(history: History) -> list[Figure]:
    made = (maker(history) for maker in FIGURES.values())

    return [item for item in made if item is not None]
