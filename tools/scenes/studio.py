import io
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image
from playwright.sync_api import Page, sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: object, roots: tuple[Path, ...], **options: object) -> None:
        self.roots = roots
        super().__init__(*args, **options)

    def log_message(self, format: str, *args: object) -> None:
        return None

    def translate_path(self, path: str) -> str:
        for root in self.roots:
            self.directory = str(root)
            found = super().translate_path(path)

            if Path(found).is_file():
                return found

        return found


@dataclass(frozen=True, slots=True)
class Shot:
    path: Path
    selector: str
    width: int
    height: int
    settle: int = 400
    hide: str = ""
    trim: int = 0


@dataclass(frozen=True, slots=True)
class Move:
    x: float
    y: float
    wheel: float = 0.0
    hold: int = 90


class Studio:
    def __init__(self, roots: tuple[Path, ...], *, scale: int = 2) -> None:
        self.roots = roots
        self.scale = scale
        self.server: ThreadingHTTPServer | None = None
        self.playwright = None
        self.browser = None

    def __enter__(self) -> "Studio":
        handler = partial(QuietHandler, roots=self.roots)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch()

        return self

    def __exit__(self, *exc: object) -> None:
        self.browser.close()
        self.playwright.stop()
        self.server.shutdown()
        self.server.server_close()

    def url(self, path: Path) -> str:
        host, port = self.server.server_address
        home = next(root for root in self.roots if path.is_relative_to(root))
        relative = path.relative_to(home).as_posix()

        return f"http://{host}:{port}/{relative}"

    def page(self, *, width: int, height: int, scheme: str = "light") -> Page:
        context = self.browser.new_context(
            viewport={"width": width, "height": height},
            device_scale_factor=self.scale,
            color_scheme=scheme,
        )

        return context.new_page()

    def open(self, shot: Shot) -> Page:
        page = self.page(width=shot.width + 80, height=shot.height + 80)
        page.goto(self.url(shot.path), wait_until="networkidle")

        if shot.hide:
            page.add_style_tag(content=f"{shot.hide}{{display:none!important}}")

        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(shot.settle)

        return page

    def capture(self, page: Page, shot: Shot) -> Image.Image:
        png = page.locator(shot.selector).first.screenshot()
        image = Image.open(io.BytesIO(png)).convert("RGB")

        if not shot.trim:
            return image

        return image.crop((0, 0, image.width, image.height - shot.trim * self.scale))

    def still(self, shot: Shot) -> Image.Image:
        page = self.open(shot)
        image = self.capture(page, shot)
        page.context.close()

        return image

    def frames(self, shot: Shot, moves: tuple[Move, ...]) -> Iterator[tuple[Image.Image, int]]:
        page = self.open(shot)
        target = page.locator(shot.selector).first
        box = target.bounding_box()

        for move in moves:
            page.mouse.move(
                box["x"] + box["width"] * move.x,
                box["y"] + box["height"] * move.y,
                steps=4,
            )

            if move.wheel:
                page.mouse.wheel(0, move.wheel)

            page.wait_for_timeout(140)

            yield self.capture(page, shot), move.hold

        page.context.close()

    def document(self, path: Path, *, width: int, height: int) -> Image.Image:
        page = self.page(width=width, height=height)
        page.goto(self.url(path), wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(300)
        png = page.screenshot()
        page.context.close()

        return Image.open(io.BytesIO(png)).convert("RGB")
