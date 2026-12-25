from pathlib import Path
from typing import Any, ClassVar

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .encode import Png, WebP
from .facts import Facts
from .scene import Frame, Paths, Scene, register
from .studio import Studio
from .theme import PLATE, Theme

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


@register
class ShareCard(Scene):
    name: ClassVar[str] = "share"
    group: ClassVar[str] = "share"
    title: ClassVar[str] = "Share image"
    alt: ClassVar[str] = "SeraPlot: interactive charts for Python, JavaScript, C#, Java and C++"
    frame: ClassVar[Frame] = Frame(width=1280, height=640, output=1280)
    themes: ClassVar[tuple[Theme, ...]] = (PLATE,)

    def __init__(self, facts: Facts | None = None) -> None:
        self.facts = facts

    @classmethod
    def expand(cls, facts: Facts):
        yield cls(facts)

    def build(self, theme: Theme, frame: Frame) -> Any:
        raise NotImplementedError

    def page(self, paths: Paths) -> Path:
        environment = Environment(
            loader=FileSystemLoader(TEMPLATES),
            undefined=StrictUndefined,
            autoescape=True,
        )
        html = environment.get_template("share.html.j2").render(
            facts=self.facts.tree(),
            theme=PLATE,
        )
        path = paths.scratch / "share.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")

        return path

    def produce(self, studio: Studio, paths: Paths, encoder: WebP) -> dict[str, str]:
        image = studio.document(self.page(paths), width=self.frame.width, height=self.frame.height)
        image = encoder.fit(image, self.frame.output)
        saved = Png().save(image, paths.root / "assets" / "og.png")

        return {"png": paths.site(saved)}
