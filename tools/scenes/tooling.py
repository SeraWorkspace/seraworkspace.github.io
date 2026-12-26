import io
from typing import Any, ClassVar

from PIL import Image

from collect.facts.web import Web
from layout import Layout

from .encode import WebP
from .scene import Frame, Scene, register
from .studio import Studio
from .theme import LIGHT, Theme

DESKTOP = (
    "https://raw.githubusercontent.com/SeraWorkspace/sera-desktop/main/docs/screenshots/features"
)

VSCODE = "https://raw.githubusercontent.com/feur25/seraplot-documentation/main/seraplot-demo.gif"


class Screenshot(Scene):
    group: ClassVar[str] = "tooling"
    url: ClassVar[str] = ""
    still_frame: ClassVar[int] = 0
    themes: ClassVar[tuple[Theme, ...]] = (LIGHT,)

    def build(self, theme: Theme, frame: Frame) -> Any:
        raise NotImplementedError

    def download(self) -> Image.Image:
        image = Image.open(io.BytesIO(Web(timeout=60).read(self.url)))

        if getattr(image, "n_frames", 1) > 1:
            image.seek(min(self.still_frame, image.n_frames - 1))

        return image.convert("RGB")

    def produce(self, studio: Studio, layout: Layout, encoder: WebP) -> dict[str, str]:
        saved = encoder.still(self.download(), self.target(LIGHT, layout), width=self.frame.output)

        return {"light": layout.site(saved)}


@register
class DesktopChart(Screenshot):
    name: ClassVar[str] = "desktop-chart"
    title: ClassVar[str] = "Sera Desktop"
    docs: ClassVar[str] = "tooling/desktop.html"
    alt: ClassVar[str] = (
        "Sera Desktop in its dark theme: a 3D bar chart of revenue by region, with the datasets, "
        "processes and scripts on the left and the chart catalog on the right"
    )
    url: ClassVar[str] = f"{DESKTOP}/00-hero.png"
    frame: ClassVar[Frame] = Frame(width=1440, height=824, output=1280)


@register
class DesktopDashboard(Screenshot):
    name: ClassVar[str] = "desktop-dashboard"
    title: ClassVar[str] = "Linked dashboard"
    docs: ClassVar[str] = "tooling/desktop.html"
    alt: ClassVar[str] = (
        "Sera Desktop dashboard where selecting East in the bar chart highlights it in the pie "
        "and line charts"
    )
    url: ClassVar[str] = f"{DESKTOP}/33-linked-selection.png"
    frame: ClassVar[Frame] = Frame(width=1440, height=824, output=960)


@register
class DesktopNotebook(Screenshot):
    name: ClassVar[str] = "desktop-notebook"
    title: ClassVar[str] = "Notebooks"
    docs: ClassVar[str] = "tooling/desktop.html"
    alt: ClassVar[str] = (
        "Sera Desktop notebook running Python cells that end in a SeraPlot bar chart"
    )
    url: ClassVar[str] = f"{DESKTOP}/21-notebook.png"
    frame: ClassVar[Frame] = Frame(width=1440, height=824, output=960)


@register
class VSCodePreview(Screenshot):
    name: ClassVar[str] = "vscode-preview"
    title: ClassVar[str] = "VS Code extension"
    docs: ClassVar[str] = "tooling/vscode.html"
    alt: ClassVar[str] = (
        "VS Code with the SeraPlot quick actions panel and a live preview of the chart "
        "defined in the open Python file"
    )
    url: ClassVar[str] = VSCODE
    still_frame: ClassVar[int] = 345
    frame: ClassVar[Frame] = Frame(width=1080, height=574, output=1080)
