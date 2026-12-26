from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, ClassVar

import seraplot as sp

from collect.facts import Facts

from . import samples
from .scene import Frame, Scene, register
from .style import house
from .theme import Theme

PANEL = Frame(width=560, height=340, output=760)


@dataclass(frozen=True, slots=True)
class Spec:
    method: str
    topic: str
    options: dict[str, Any] = field(default_factory=dict)
    accent: str = "color"

    def call(self, theme: Theme) -> dict[str, Any]:
        if not self.accent:
            return dict(self.options)

        return {**self.options, self.accent: theme.accent_hex}

    def snippet(self) -> str:
        arguments = ", ".join(f"{name}={value!r}" for name, value in self.options.items())

        return f".{self.method}({arguments})".replace("'", '"')


SPECS = (
    Spec("annotate_max", "Annotations", {"label": "best month"}),
    Spec("trendline", "Trends"),
    Spec("reference_band", "Statistics", {"low": 350, "high": 450}),
    Spec("moving_average", "Statistics", {"window": 3}),
    Spec("highlight", "Emphasis", {"index": 6}),
    Spec("callout", "Labels", {"index": 3, "text": "spring promo"}),
)


def base(theme: Theme, frame: Frame) -> Any:
    months, orders = samples.monthly_orders()
    chart = sp.bar(
        "Orders per month",
        labels=list(months),
        values=list(orders),
        width=frame.width,
        height=frame.height,
    )

    return house(chart, theme, colors=[theme.palette[0]])


@register
class MethodBefore(Scene):
    name: ClassVar[str] = "method-before"
    group: ClassVar[str] = "methods"
    family: ClassVar[str] = "bar"
    title: ClassVar[str] = "Before"
    docs: ClassVar[str] = "getting-started/chart-methods.html"
    alt: ClassVar[str] = "Plain bar chart of orders per month"
    code: ClassVar[str] = 'chart = sp.bar("Orders per month", labels=months, values=orders)'
    frame: ClassVar[Frame] = PANEL

    def build(self, theme: Theme, frame: Frame) -> Any:
        return base(theme, frame)


@register
class MethodAfter(Scene):
    name: ClassVar[str] = "method"
    group: ClassVar[str] = "methods"
    family: ClassVar[str] = "bar"
    docs: ClassVar[str] = "getting-started/chart-methods.html"
    frame: ClassVar[Frame] = PANEL

    def __init__(self, spec: Spec = SPECS[0]) -> None:
        self.spec = spec
        self.title = spec.method
        self.alt = f"The same bar chart after chart{spec.snippet()}"
        self.code = f"chart{spec.snippet()}"

    @classmethod
    def expand(cls, facts: Facts) -> Iterator["MethodAfter"]:
        available = set(facts.value("methods.list"))

        for spec in SPECS:
            if spec.method in available:
                yield cls(spec)

    @property
    def key(self) -> str:
        return f"method-{self.spec.method.replace('_', '-')}"

    def build(self, theme: Theme, frame: Frame) -> Any:
        chart = base(theme, frame)

        return getattr(chart, self.spec.method)(**self.spec.call(theme))

    def details(self) -> dict[str, Any]:
        return {"method": self.spec.method, "topic": self.spec.topic}
