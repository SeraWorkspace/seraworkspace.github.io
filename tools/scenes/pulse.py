from pathlib import Path
from typing import Any, ClassVar

import seraplot as sp

from . import samples
from .scene import Clip, Frame, register
from .theme import LIGHT, Theme

PULSE = "pulse"


@register
class RevenueStream(Clip):
    name: ClassVar[str] = "pulse-revenue"
    group: ClassVar[str] = PULSE
    family: ClassVar[str] = "line"
    title: ClassVar[str] = "Weekly revenue, streamed and replayed"
    docs: ClassVar[str] = "seraplot/pulse.html"
    alt: ClassVar[str] = (
        "Sera Pulse replay: weekly revenue for three regions drawn week by week, "
        "pausing on the campaign spike in Europe"
    )
    code: ClassVar[str] = 'chart.export_video("revenue.mp4", "session.spls", reveal=True)'
    frame: ClassVar[Frame] = Frame(width=1280, height=720, output=1280)
    themes: ClassVar[tuple[Theme, ...]] = (LIGHT,)
    fps: ClassVar[int] = 30
    steps: ClassVar[int] = 720
    pause: ClassVar[int] = 1800

    def build(self, theme: Theme, frame: Frame) -> Any:
        stream = samples.region_revenue()

        return (
            sp.line(
                "Weekly revenue by region, thousands",
                x=list(stream.weeks),
                series=[list(values) for values in stream.series],
                series_names=list(stream.regions),
                variant="multi",
            )
            .show_grid()
            .despine()
            .show_legend()
        )

    def feed(self, chart: Any) -> None:
        stream = samples.region_revenue()
        chart.push_vector(
            list(range(len(stream.weeks))),
            [list(values) for values in stream.series],
        )

    def moment(self, week: int) -> int:
        weeks = len(samples.region_revenue().weeks)

        return round(1000 * self.steps * week / weeks / self.fps)

    def breakpoints(self) -> list[int]:
        return [self.moment(week) for week in samples.region_revenue().events]

    def details(self) -> dict[str, Any]:
        return {"breakpoints": self.breakpoints()}

    def export(self, chart: Any, recording: Path) -> dict[str, Any]:

        return {
            "format": "mp4",
            "fps": self.fps,
            "width": self.frame.width,
            "height": self.frame.height,
            "max_frames": chart.gif_frame_count(str(recording)) + 20,
            "reveal": True,
            "reveal_steps": self.steps,
            "breakpoint_at_ms": self.breakpoints(),
            "breakpoint_pause_ms": self.pause,
        }
