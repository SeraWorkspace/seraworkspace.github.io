from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date

BY_HAND: tuple[str, ...] = (
    ".appimage",
    ".deb",
    ".dmg",
    ".exe",
    ".flatpak",
    ".msi",
    ".rpm",
    ".tar.gz",
    ".vsix",
    ".zip",
)


@dataclass(frozen=True, slots=True)
class Asset:
    name: str
    downloads: int

    @property
    def by_hand(self) -> bool:
        return self.name.lower().endswith(BY_HAND)


def background(counts: Iterable[int]) -> int:
    found = Counter(counts)

    return max(found, key=lambda count: (found[count], count), default=0)


def beyond_background(assets: Iterable[Asset]) -> int:
    files = tuple(assets)
    floor = background(asset.downloads for asset in files)

    return sum(max(0, asset.downloads - floor) for asset in files if asset.by_hand)


def busiest_release(releases: Iterable[Iterable[Asset]]) -> int:
    return max(map(beyond_background, releases), default=0)


def apart(readings: Mapping[str, int], *, days: int) -> int:
    reached: list[tuple[date, int]] = []

    for stamp in sorted(readings):
        day = date.fromisoformat(stamp)

        before = max(
            (total for past, total in reached if (day - past).days >= days),
            default=0,
        )
        latest = reached[-1][1] if reached else 0

        reached.append((day, max(latest, before + readings[stamp])))

    return reached[-1][1] if reached else 0
