from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image


@dataclass(frozen=True, slots=True)
class WebP:
    quality: int = 80
    method: int = 6

    def fit(self, image: Image.Image, width: int) -> Image.Image:
        if image.width <= width:
            return image

        height = round(image.height * width / image.width)

        return image.resize((width, height), Image.Resampling.LANCZOS)

    def still(self, image: Image.Image, path: Path, *, width: int) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.fit(image, width).save(path, "WEBP", quality=self.quality, method=self.method)

        return path

    def loop(
        self,
        frames: Iterable[tuple[Image.Image, int]],
        path: Path,
        *,
        width: int,
    ) -> Path:
        images: list[Image.Image] = []
        durations: list[int] = []

        for image, hold in frames:
            images.append(self.fit(image, width))
            durations.append(hold)

        path.parent.mkdir(parents=True, exist_ok=True)
        images[0].save(
            path,
            "WEBP",
            save_all=True,
            append_images=images[1:],
            duration=durations,
            loop=0,
            quality=self.quality - 8,
            method=self.method,
        )

        return path


@dataclass(frozen=True, slots=True)
class Png:
    optimize: bool = True

    def save(self, image: Image.Image, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path, "PNG", optimize=self.optimize)

        return path
