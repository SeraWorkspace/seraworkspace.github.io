from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, ClassVar, TypeVar

from .encode import Video, WebP
from .facts import Facts
from .studio import Move, Shot, Studio
from .theme import DARK, LIGHT, Theme

SceneType = TypeVar("SceneType", bound=type["Scene"])

SCENES: dict[str, type["Scene"]] = {}

DOCS = "https://seraworkspace.github.io/Sera-workspace/"


def register(cls: SceneType) -> SceneType:
    SCENES[cls.name] = cls

    return cls


@dataclass(frozen=True, slots=True)
class Frame:
    width: int
    height: int
    output: int


@dataclass(frozen=True, slots=True)
class Paths:
    root: Path

    @property
    def scratch(self) -> Path:
        return self.root / ".render"

    @property
    def charts(self) -> Path:
        return self.root / "assets" / "charts"

    @property
    def demos(self) -> Path:
        return self.root / "demos"

    @property
    def videos(self) -> Path:
        return self.root / "assets" / "video"

    @property
    def manifest(self) -> Path:
        return self.root / "data" / "visuals.json"

    @property
    def drawn(self) -> Path:
        return self.root / "data" / "images.json"

    def site(self, path: Path) -> str:
        return "/" + path.relative_to(self.root).as_posix()


@dataclass(frozen=True, slots=True)
class Entry:
    group: str
    name: str
    title: str
    family: str
    kind: str
    docs: str
    alt: str
    code: str
    width: int
    height: int
    images: dict[str, str]
    order: int = 0
    extra: dict[str, Any] = field(default_factory=dict)

    def record(self) -> dict[str, Any]:
        return asdict(self)


def families(facts: Facts) -> dict[str, dict[str, Any]]:
    return {family["name"]: family for family in facts.value("catalog.list")}


class Scene(ABC):
    name: ClassVar[str]
    group: ClassVar[str]
    family: ClassVar[str] = ""
    title: ClassVar[str] = ""
    kind: ClassVar[str] = "2D"
    docs: ClassVar[str] = ""
    alt: ClassVar[str] = ""
    code: ClassVar[str] = ""
    frame: ClassVar[Frame] = Frame(width=720, height=450, output=1040)
    themes: ClassVar[tuple[Theme, ...]] = (LIGHT, DARK)
    selector: ClassVar[str] = "div[role=main] svg"
    settle: ClassVar[int] = 400
    hide: ClassVar[str] = ""
    trim: ClassVar[int] = 0

    @classmethod
    def expand(cls, facts: Facts) -> Iterator["Scene"]:
        if not cls.family or cls.family in families(facts):
            yield cls()

    @property
    def key(self) -> str:
        return self.name

    @abstractmethod
    def build(self, theme: Theme, frame: Frame) -> Any:
        raise NotImplementedError

    def shot(self, path: Path) -> Shot:
        return Shot(
            path=path,
            selector=self.selector,
            width=self.frame.width,
            height=self.frame.height,
            settle=self.settle,
            hide=self.hide,
            trim=self.trim,
        )

    def draft(self, theme: Theme, paths: Paths) -> Path:
        path = paths.scratch / f"{self.key}-{theme.name}.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.build(theme, self.frame).save(str(path))

        return path

    def target(self, theme: Theme, paths: Paths, *, suffix: str = "") -> Path:
        return paths.charts / f"{self.key}-{theme.name}{suffix}.webp"

    def produce(self, studio: Studio, paths: Paths, encoder: WebP) -> dict[str, str]:
        images: dict[str, str] = {}

        for theme in self.themes:
            image = studio.still(self.shot(self.draft(theme, paths)))
            saved = encoder.still(image, self.target(theme, paths), width=self.frame.output)
            images[theme.name] = paths.site(saved)

        return images

    def details(self) -> dict[str, Any]:
        return {}

    def entry(
        self,
        images: dict[str, str],
        *,
        width: int,
        height: int,
        order: int = 0,
    ) -> Entry:
        return Entry(
            group=self.group,
            name=self.key,
            title=self.title,
            family=self.family,
            kind=self.kind,
            docs=DOCS + self.docs if self.docs else "",
            alt=self.alt,
            code=self.code,
            width=width,
            height=height,
            images=images,
            order=order,
            extra=self.details(),
        )


class Spatial(Scene):
    kind: ClassVar[str] = "3D"
    selector: ClassVar[str] = ".c3w"
    settle: ClassVar[int] = 2600
    hide: ClassVar[str] = ".c3x,.c3z"
    trim: ClassVar[int] = 22


class Loop(Scene):
    moves: ClassVar[tuple[Move, ...]] = ()
    still_at: ClassVar[int] = 0

    def route(self, html: str) -> tuple[Move, ...]:
        return self.moves

    def produce(self, studio: Studio, paths: Paths, encoder: WebP) -> dict[str, str]:
        images: dict[str, str] = {}

        for theme in self.themes:
            draft = self.draft(theme, paths)
            moves = self.route(draft.read_text(encoding="utf-8"))
            frames = list(studio.frames(self.shot(draft), moves))
            poster, _ = frames[self.still_at]
            moving = encoder.loop(frames, self.target(theme, paths), width=self.frame.output)
            still = encoder.still(
                poster,
                self.target(theme, paths, suffix="-still"),
                width=self.frame.output,
            )
            images[theme.name] = paths.site(moving)
            images[f"{theme.name}-still"] = paths.site(still)

        return images


class Clip(Scene):
    video: ClassVar[Video] = Video()
    poster_from_end: ClassVar[float] = 0.4
    poster_width: ClassVar[int] = 800
    poster: ClassVar[WebP] = WebP(quality=64)

    @abstractmethod
    def feed(self, chart: Any) -> None:
        raise NotImplementedError

    @abstractmethod
    def export(self, chart: Any, recording: Path) -> dict[str, Any]:
        raise NotImplementedError

    def record(self, theme: Theme, paths: Paths) -> Path:
        recording = paths.scratch / f"{self.key}.spls"
        raw = paths.scratch / f"{self.key}-raw.mp4"
        recording.parent.mkdir(parents=True, exist_ok=True)
        recording.unlink(missing_ok=True)

        chart = self.build(theme, self.frame)
        chart.record(str(recording))
        self.feed(chart)
        chart.stop_record()
        chart.export_video(str(raw), str(recording), **self.export(chart, recording))

        return raw

    def produce(self, studio: Studio, paths: Paths, encoder: WebP) -> dict[str, str]:
        theme = self.themes[0]
        raw = self.record(theme, paths)
        stem = paths.videos / self.key
        clips = self.video.encode(raw, stem)
        moment = max(0.0, self.video.length(raw) - self.poster_from_end)
        poster = self.poster.still(
            self.video.poster(raw, at=moment),
            stem.with_suffix(".webp"),
            width=self.poster_width,
        )

        return {
            **{suffix: paths.site(path) for suffix, path in clips.items()},
            "poster": paths.site(poster),
        }


class Page(Scene):
    themes: ClassVar[tuple[Theme, ...]] = (LIGHT,)

    def produce(self, studio: Studio, paths: Paths, encoder: WebP) -> dict[str, str]:
        path = paths.demos / f"{self.key}.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.build(self.themes[0], self.frame).save(str(path))

        return {"page": paths.site(path)}


def chosen(
    facts: Facts,
    *,
    names: tuple[str, ...] = (),
    groups: tuple[str, ...] = (),
) -> Iterator[tuple[int, Scene]]:
    everything = not names and not groups

    for rank, (name, cls) in enumerate(SCENES.items()):
        wanted = everything or name in names or cls.group in groups

        if not wanted:
            continue

        for position, scene in enumerate(cls.expand(facts)):
            yield rank * 100 + position, scene
