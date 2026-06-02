from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .config import EPS
from .models import ChargingSession, Station, Waiting


@dataclass
class Charger:
    id: int
    busy_until: float = float("-inf")
    occupant: Optional[str] = None

    def is_free(self, now: float) -> bool:
        return self.busy_until <= now + EPS


@dataclass
class StationRuntime:
    name: str
    chargers: list[Charger]
    waiting: list[Waiting] = field(default_factory=list)
    sessions: list[ChargingSession] = field(default_factory=list)

    @classmethod
    def build(cls, station: Station) -> "StationRuntime":
        return cls(name=station.name, chargers=[Charger(i) for i in range(station.chargers)])

    def free_charger(self, now: float):
        for charger in self.chargers:
            if charger.is_free(now):
                return charger
        return None

    def has_free(self, now: float) -> bool:
        return self.free_charger(now) is not None
