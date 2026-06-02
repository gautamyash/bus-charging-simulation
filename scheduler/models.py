from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Direction(Enum):
    FORWARD = "forward"
    REVERSE = "reverse"


@dataclass(frozen=True)
class Segment:
    start: str
    end: str
    distance: float


@dataclass(frozen=True)
class Route:
    segments: tuple[Segment, ...]

    @property
    def forward_nodes(self) -> list[str]:
        order = [self.segments[0].start]
        for seg in self.segments:
            order.append(seg.end)
        return order

    def nodes(self, direction: Direction) -> list[str]:
        order = self.forward_nodes
        return order if direction is Direction.FORWARD else list(reversed(order))

    def legs(self, direction: Direction) -> list[float]:
        dists = [seg.distance for seg in self.segments]
        return dists if direction is Direction.FORWARD else list(reversed(dists))

    @property
    def total(self) -> float:
        return sum(seg.distance for seg in self.segments)


@dataclass(frozen=True)
class Station:
    name: str
    chargers: int = 1


@dataclass(frozen=True)
class Bus:
    id: str
    operator: str
    direction: Direction
    departure: int
    priority: int = 0


class Weights:
    def __init__(self, values: Optional[dict[str, float]] = None):
        base = {"individual": 1.0, "operator": 1.0, "overall": 1.0}
        if values:
            base.update(values)
        self._values = base

    def get(self, key: str) -> float:
        return self._values.get(key, 0.0)

    def as_dict(self) -> dict[str, float]:
        return dict(self._values)

    @property
    def individual(self) -> float:
        return self.get("individual")

    @property
    def operator(self) -> float:
        return self.get("operator")

    @property
    def overall(self) -> float:
        return self.get("overall")


@dataclass(frozen=True)
class Scenario:
    name: str
    route: Route
    stations: dict[str, Station]
    buses: tuple[Bus, ...]
    weights: Weights
    speed_kmph: float = 60.0
    battery_range_km: float = 240.0
    charge_minutes: float = 25.0
    assumptions: tuple[str, ...] = ()

    def travel_minutes(self, distance: float) -> float:
        return distance / self.speed_kmph * 60.0


@dataclass
class ChargingSession:
    bus_id: str
    station: str
    charger_id: int
    arrival: int
    charge_start: int
    charge_end: int

    @property
    def wait(self) -> int:
        return self.charge_start - self.arrival

    @property
    def departure(self) -> int:
        return self.charge_end


@dataclass
class TripState:
    bus: Bus
    node_order: list[str]
    leg_distances: list[float]
    remaining_range: float
    arrivals: dict[int, int] = field(default_factory=dict)
    sessions: dict[int, ChargingSession] = field(default_factory=dict)
    arrival_time: Optional[int] = None

    @property
    def last_index(self) -> int:
        return len(self.node_order) - 1

    def ordered_sessions(self) -> list[ChargingSession]:
        return [self.sessions[i] for i in sorted(self.sessions)]


@dataclass
class Waiting:
    trip: TripState
    index: int
    arrival: int


@dataclass
class SimResult:
    scenario: Scenario
    trips: dict[str, TripState]
    station_sessions: dict[str, list[ChargingSession]]
