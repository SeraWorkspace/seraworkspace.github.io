import io
import subprocess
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
    colors: int = 0

    def reduce(self, image: Image.Image) -> Image.Image:
        if not self.colors:
            return image

        return image.quantize(
            colors=self.colors,
            method=Image.Quantize.MEDIANCUT,
            dither=Image.Dither.NONE,
        )

    def save(self, image: Image.Image, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.reduce(image).save(path, "PNG", optimize=self.optimize)

        return path


@dataclass(frozen=True, slots=True)
class Codec:
    suffix: str
    arguments: tuple[str, ...]


CODECS = (
    Codec(
        suffix="webm",
        arguments=(
            "-c:v",
            "libvpx-vp9",
            "-b:v",
            "0",
            "-crf",
            "40",
            "-row-mt",
            "1",
            "-deadline",
            "good",
            "-cpu-used",
            "2",
        ),
    ),
    Codec(
        suffix="mp4",
        arguments=(
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "28",
            "-profile:v",
            "high",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
        ),
    ),
)


@dataclass(frozen=True, slots=True)
class Video:
    width: int = 1280
    fps: int = 30
    codecs: tuple[Codec, ...] = CODECS

    def command(self, source: Path, target: Path, codec: Codec) -> list[str]:
        return [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(source),
            "-an",
            "-vf",
            f"scale={self.width}:-2:flags=lanczos,fps={self.fps}",
            *codec.arguments,
            str(target),
        ]

    def encode(self, source: Path, stem: Path) -> dict[str, Path]:
        stem.parent.mkdir(parents=True, exist_ok=True)
        written: dict[str, Path] = {}

        for codec in self.codecs:
            target = stem.with_suffix(f".{codec.suffix}")
            subprocess.run(self.command(source, target, codec), check=True)
            written[codec.suffix] = target

        return written

    def poster(self, source: Path, *, at: float) -> Image.Image:
        result = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-ss",
                f"{at:.2f}",
                "-i",
                str(source),
                "-frames:v",
                "1",
                "-f",
                "image2pipe",
                "-c:v",
                "png",
                "-",
            ],
            check=True,
            capture_output=True,
        )

        return Image.open(io.BytesIO(result.stdout)).convert("RGB")

    def length(self, source: Path) -> float:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(source),
            ],
            check=True,
            capture_output=True,
            text=True,
        )

        return float(result.stdout.strip())
