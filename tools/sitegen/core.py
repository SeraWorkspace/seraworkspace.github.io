from collections.abc import Iterator
from typing import Any, ClassVar

import seraplot as sp

from .facts import Facts
from .scene import Frame, Scene, register
from .style import house, keep_inside
from .theme import Theme

CORE = "Rust core"

SHOWN_FORMATS = ("html", "svg", "png", "pdf", "gif", "mp4")


@register
class Pipeline(Scene):
    name: ClassVar[str] = "pipeline"
    group: ClassVar[str] = "core"
    family: ClassVar[str] = "sankey"
    title: ClassVar[str] = "From your language to a finished chart"
    docs: ClassVar[str] = "getting-started/intro-seraplot.html"
    code: ClassVar[str] = "sp.sankey()"
    frame: ClassVar[Frame] = Frame(width=900, height=420, output=1200)

    def __init__(self, languages: tuple[str, ...] = (), formats: tuple[str, ...] = ()) -> None:
        self.languages = languages
        self.formats = formats
        self.alt = (
            "Sankey diagram drawn with SeraPlot: "
            + ", ".join(languages)
            + f" flow into one {CORE}, which writes "
            + ", ".join(fmt.upper() for fmt in formats)
            + " and notebook output"
        )

    @classmethod
    def expand(cls, facts: Facts) -> Iterator["Pipeline"]:
        languages = tuple(entry["name"] for entry in facts.value("languages.list"))
        formats = tuple(fmt for fmt in facts.value("output.formats") if fmt in SHOWN_FORMATS)

        yield cls(languages, formats)

    def outputs(self) -> tuple[str, ...]:
        return (*(fmt.upper() for fmt in self.formats), "Notebook")

    def build(self, theme: Theme, frame: Frame) -> Any:
        outputs = self.outputs()
        labels = [*self.languages, CORE, *outputs]
        hub = len(self.languages)
        sources = [*range(hub), *([hub] * len(outputs))]
        targets = [*([hub] * hub), *range(hub + 1, hub + 1 + len(outputs))]
        weights = [*([6.0] * hub), *([30.0 / len(outputs)] * len(outputs))]
        chart = sp.sankey(
            "Pipeline",
            labels=labels,
            edges_i=sources,
            edges_j=targets,
            edges_w=weights,
            width=frame.width,
            height=frame.height,
        )
        styled = house(chart, theme)

        return styled.inject_css(keep_inside(styled.html, frame.width))
