import ast
import math
import random
from dataclasses import dataclass
from functools import cache

MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

HUBS = ("US", "BR", "GB", "FR", "DE", "ZA", "IN", "CN", "JP", "SG", "AU", "AE")

ROUTES = (
    ("US", "GB", 420),
    ("US", "DE", 310),
    ("US", "JP", 280),
    ("US", "BR", 190),
    ("CN", "US", 460),
    ("CN", "DE", 300),
    ("CN", "AU", 210),
    ("CN", "SG", 240),
    ("JP", "SG", 120),
    ("DE", "FR", 170),
    ("GB", "IN", 150),
    ("AE", "IN", 230),
    ("AE", "GB", 160),
    ("SG", "AU", 140),
    ("ZA", "GB", 110),
    ("BR", "FR", 90),
    ("IN", "SG", 130),
)


@dataclass(frozen=True, slots=True)
class Flows:
    labels: tuple[str, ...]
    sources: tuple[int, ...]
    targets: tuple[int, ...]
    weights: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Candles:
    labels: tuple[str, ...]
    open: tuple[float, ...]
    high: tuple[float, ...]
    low: tuple[float, ...]
    close: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Grid:
    x: tuple[float, ...]
    y: tuple[float, ...]
    z: tuple[tuple[float, ...], ...]


@dataclass(frozen=True, slots=True)
class Samples:
    categories: tuple[str, ...]
    values: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Tree:
    labels: tuple[str, ...]
    parents: tuple[str, ...]
    values: tuple[float, ...]


def seeded(seed: int) -> random.Random:
    return random.Random(seed)


def demo(params: dict[str, str], variant: str, *, drop: tuple[str, ...] = ("title",)) -> dict:
    call = ast.parse(f"demo({params[variant]})", mode="eval").body

    return {
        keyword.arg: ast.literal_eval(keyword.value)
        for keyword in call.keywords
        if keyword.arg not in drop
    }


@cache
def trade_routes() -> Flows:
    index = {code: position for position, code in enumerate(HUBS)}

    return Flows(
        labels=HUBS,
        sources=tuple(index[source] for source, _, _ in ROUTES),
        targets=tuple(index[target] for _, target, _ in ROUTES),
        weights=tuple(float(weight) for _, _, weight in ROUTES),
    )


@cache
def ripple(size: int = 46) -> Grid:
    axis = tuple(step / (size - 1) * 8 - 4 for step in range(size))

    def height(x: float, y: float) -> float:
        radius = math.hypot(x, y)
        wave = math.cos(radius * 1.6) * math.exp(-0.18 * radius)
        ridge = 0.35 * math.exp(-((x - 1.6) ** 2 + (y + 1.2) ** 2) / 1.4)

        return round(wave * 2.4 + ridge * 2.0, 4)

    return Grid(
        x=axis,
        y=axis,
        z=tuple(tuple(height(x, y) for x in axis) for y in axis),
    )


@cache
def channel_streams(weeks: int = 30) -> tuple[tuple[str, ...], tuple[tuple[float, ...], ...]]:
    rng = seeded(11)
    phases = (0.0, 1.3, 2.4, 3.6, 4.4)
    bases = (26, 20, 15, 12, 9)

    series = tuple(
        tuple(
            round(
                base + base * 0.45 * math.sin(week / 4.2 + phase) + rng.uniform(0, base * 0.18), 2
            )
            for week in range(weeks)
        )
        for base, phase in zip(bases, phases)
    )

    return tuple(f"W{week + 1}" for week in range(weeks)), series


@cache
def latency_by_day(per_day: int = 220) -> Samples:
    rng = seeded(5)
    categories: list[str] = []
    values: list[float] = []

    for position, day in enumerate(WEEKDAYS):
        weekend = position >= 5
        centre = 120 + position * 6 + (38 if weekend else 0)
        spread = 16 + position * 1.5

        for _ in range(per_day):
            categories.append(day)
            values.append(round(rng.gauss(centre, spread), 2))

    return Samples(categories=tuple(categories), values=tuple(values))


@cache
def market_walk(days: int = 48) -> Candles:
    rng = seeded(21)
    price = 100.0
    rows: list[tuple[float, float, float, float]] = []

    for _ in range(days):
        opening = price
        closing = opening + rng.gauss(0.35, 2.1)
        high = max(opening, closing) + abs(rng.gauss(0, 1.1))
        low = min(opening, closing) - abs(rng.gauss(0, 1.1))
        rows.append((opening, high, low, closing))
        price = closing

    return Candles(
        labels=tuple(f"D{day + 1}" for day in range(days)),
        open=tuple(round(row[0], 2) for row in rows),
        high=tuple(round(row[1], 2) for row in rows),
        low=tuple(round(row[2], 2) for row in rows),
        close=tuple(round(row[3], 2) for row in rows),
    )


@cache
def correlated_cloud(points: int = 4000) -> tuple[tuple[float, ...], tuple[float, ...]]:
    rng = seeded(3)
    xs = tuple(round(rng.gauss(0, 1), 4) for _ in range(points))
    ys = tuple(round(x * 0.62 + rng.gauss(0, 0.75), 4) for x in xs)

    return xs, ys


@cache
def clusters_3d(per_cluster: int = 260) -> tuple[tuple[float, ...], ...]:
    rng = seeded(9)
    centres = ((-1.6, -0.6, 0.4), (1.4, 1.1, -0.2), (0.2, -1.4, 1.6))
    xs: list[float] = []
    ys: list[float] = []
    zs: list[float] = []
    groups: list[float] = []

    for group, (cx, cy, cz) in enumerate(centres):
        for _ in range(per_cluster):
            xs.append(round(rng.gauss(cx, 0.55), 3))
            ys.append(round(rng.gauss(cy, 0.55), 3))
            zs.append(round(rng.gauss(cz, 0.55), 3))
            groups.append(float(group))

    return tuple(xs), tuple(ys), tuple(zs), tuple(groups)


@cache
def funnel_flows() -> Flows:
    labels = ("Search", "Social", "Email", "Direct", "Sign-up", "Trial", "Paid", "Left")
    edges = (
        (0, 4, 42),
        (1, 4, 26),
        (2, 4, 18),
        (3, 4, 22),
        (4, 5, 74),
        (4, 7, 34),
        (5, 6, 46),
        (5, 7, 28),
    )

    return Flows(
        labels=labels,
        sources=tuple(edge[0] for edge in edges),
        targets=tuple(edge[1] for edge in edges),
        weights=tuple(float(edge[2]) for edge in edges),
    )


@cache
def region_exchange() -> tuple[tuple[str, ...], tuple[tuple[int, ...], ...]]:
    labels = ("Europe", "Americas", "Asia", "Africa", "Oceania")
    matrix = (
        (0, 34, 28, 16, 8),
        (34, 0, 31, 9, 12),
        (28, 31, 0, 14, 19),
        (16, 9, 14, 0, 5),
        (8, 12, 19, 5, 0),
    )

    return labels, matrix


@cache
def budget_tree() -> Tree:
    rows = (
        ("Budget", "", 0),
        ("Product", "Budget", 0),
        ("Growth", "Budget", 0),
        ("Operations", "Budget", 0),
        ("Engine", "Product", 34),
        ("Bindings", "Product", 21),
        ("Docs", "Product", 12),
        ("Events", "Growth", 9),
        ("Content", "Growth", 14),
        ("Partners", "Growth", 7),
        ("CI", "Operations", 11),
        ("Hosting", "Operations", 6),
        ("Support", "Operations", 8),
    )

    return Tree(
        labels=tuple(row[0] for row in rows),
        parents=tuple(row[1] for row in rows),
        values=tuple(float(row[2]) for row in rows),
    )


@cache
def monthly_orders() -> tuple[tuple[str, ...], tuple[float, ...]]:
    return MONTHS, (310, 296, 342, 361, 352, 398, 421, 404, 389, 433, 471, 512)


@cache
def sensor_trace(points: int = 240) -> tuple[tuple[str, ...], tuple[float, ...]]:
    rng = seeded(17)
    level = 50.0
    values: list[float] = []

    for step in range(points):
        level += rng.gauss(0, 1.3) + 0.9 * math.sin(step / 18)
        values.append(round(level, 2))

    return tuple(f"t{step}" for step in range(points)), tuple(values)


@cache
def pulse_beat(points: int = 60) -> tuple[tuple[str, ...], tuple[float, ...]]:
    rng = seeded(29)
    values = tuple(
        round(0.55 + 0.3 * math.sin(step / 5) + rng.uniform(-0.08, 0.08), 3)
        for step in range(points)
    )

    return tuple(f"{step}s" for step in range(points)), values


CHANNELS = ("Search", "Social", "Email", "Direct", "Partners")


@cache
def channel_signups(weeks: int = 26) -> tuple[tuple[str, ...], tuple[tuple[float, ...], ...]]:
    rng = seeded(13)
    bases = (420, 260, 180, 150, 90)
    growth = (0.018, 0.032, 0.006, 0.011, 0.024)

    series = tuple(
        tuple(
            round(
                (
                    base * (1 + rate) ** week * (1 + 0.08 * math.sin(week / 3.1 + base))
                    + rng.uniform(-base * 0.04, base * 0.04)
                )
                / 1000,
                3,
            )
            for week in range(weeks)
        )
        for base, rate in zip(bases, growth)
    )

    return tuple(f"W{week + 1}" for week in range(weeks)), series


@cache
def channel_share() -> Samples:
    _, series = channel_signups()

    return Samples(
        categories=CHANNELS,
        values=tuple(round(sum(values), 2) for values in series),
    )


@cache
def channel_growth(span: int = 4) -> Samples:
    _, series = channel_signups()
    growth = (round(100 * (sum(values[-span:]) / sum(values[:span]) - 1)) for values in series)

    return Samples(categories=CHANNELS, values=tuple(growth))


@cache
def channel_months(span: int = 4) -> tuple[tuple[str, ...], tuple[tuple[float, ...], ...]]:
    _, series = channel_signups()
    count = len(series[0]) // span

    months = tuple(
        tuple(round(sum(values[month * span : (month + 1) * span]), 2) for month in range(count))
        for values in series
    )

    return MONTHS[:count], months


CONTINENTS = {
    "Europe": (78, 9),
    "Americas": (61, 14),
    "Asia": (52, 18),
    "Oceania": (66, 16),
    "Africa": (31, 12),
    "Territories": (64, 14),
}


@cache
def world_index(continents: tuple[tuple[str, tuple[str, ...]], ...]) -> Samples:
    rng = seeded(29)
    scores: dict[str, float] = {}

    for continent, codes in continents:
        centre, spread = CONTINENTS[continent]

        for code in codes:
            score = rng.gauss(centre, spread)
            scores.setdefault(code, round(min(98.0, max(6.0, score)), 1))

    return Samples(
        categories=tuple(scores),
        values=tuple(scores.values()),
    )


@dataclass(frozen=True, slots=True)
class Stream:
    weeks: tuple[float, ...]
    regions: tuple[str, ...]
    series: tuple[tuple[float, ...], ...]
    events: tuple[int, ...]


REGIONS = {
    "Europe": (40.0, 0.22, 5.0, 0.0),
    "Americas": (28.0, 0.12, 3.0, 1.3),
    "Asia": (18.0, 0.28, 4.0, 2.1),
}

CAMPAIGN = (96, 104, 14.0)

DIP = (52, 56, -9.0)


@cache
def region_revenue(weeks: int = 156) -> Stream:
    rng = seeded(5)

    def lift(week: int, region: str) -> float:
        start, end, size = CAMPAIGN

        if region == "Europe" and start <= week < end:
            return size

        start, end, size = DIP

        if region == "Americas" and start <= week < end:
            return size

        return 0.0

    series = tuple(
        tuple(
            round(
                base
                + growth * week
                + swing * math.sin(week / 8.0 + phase)
                + rng.gauss(0, 1.2)
                + lift(week, region),
                2,
            )
            for week in range(weeks)
        )
        for region, (base, growth, swing, phase) in REGIONS.items()
    )

    return Stream(
        weeks=tuple(float(week + 1) for week in range(weeks)),
        regions=tuple(REGIONS),
        series=series,
        events=(DIP[0], CAMPAIGN[0]),
    )
