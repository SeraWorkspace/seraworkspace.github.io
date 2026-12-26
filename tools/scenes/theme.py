from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Theme:
    name: str
    surface: str
    ink: str
    muted: str
    rule: str
    accent: int
    palette: tuple[int, ...]

    @property
    def accent_hex(self) -> str:
        return f"#{self.accent:06x}"

    def series(self, count: int) -> list[int]:
        return list(self.palette[:count])


LIGHT = Theme(
    name="light",
    surface="#fdf7f5",
    ink="#262625",
    muted="#5f5a55",
    rule="#e6dcd6",
    accent=0xD0602C,
    palette=(0x2B5FAF, 0xD0602C, 0x0F9A83, 0xB8860B, 0x9B4DCA),
)

DARK = Theme(
    name="dark",
    surface="#1d2130",
    ink="#d4d5e2",
    muted="#9a9cb3",
    rule="#2c3246",
    accent=0xE2733D,
    palette=(0x5B8FE0, 0xE2733D, 0x1FB092, 0xC4900F, 0xA978DC),
)

PLATE = Theme(
    name="plate",
    surface="#141826",
    ink="#c9cbe0",
    muted="#8e92ad",
    rule="#262b3d",
    accent=0xE2733D,
    palette=(0x5B8FE0, 0xE2733D, 0x1FB092, 0xC4900F, 0xA978DC),
)
