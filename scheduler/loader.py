from __future__ import annotations

import json
from pathlib import Path

from .config import (
    DEFAULT_BATTERY_RANGE_KM,
    DEFAULT_CHARGE_MINUTES,
    DEFAULT_CHARGERS_PER_STATION,
    DEFAULT_SPEED_KMPH,
)
from .models import Bus, Direction, Route, Scenario, Segment, Station, Weights


def _parse_time(value) -> int:
    if isinstance(value, (int, float)):
        return int(value)
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def _parse_direction(value: str) -> Direction:
    token = value.strip().lower()
    if token in ("forward", "bk", "bengaluru->kochi", "bengaluru→kochi"):
        return Direction.FORWARD
    if token in ("reverse", "kb", "kochi->bengaluru", "kochi→bengaluru"):
        return Direction.REVERSE
    return Direction(token)


def load_scenario(path: str | Path) -> Scenario:
    data = json.loads(Path(path).read_text())

    segments = tuple(
        Segment(seg["start"], seg["end"], float(seg["distance"]))
        for seg in data["route"]["segments"]
    )
    route = Route(segments)

    stations = {
        item["name"]: Station(item["name"], int(item.get("chargers", DEFAULT_CHARGERS_PER_STATION)))
        for item in data["stations"]
    }

    buses = tuple(
        Bus(
            id=item["id"],
            operator=item["operator"],
            direction=_parse_direction(item["direction"]),
            departure=_parse_time(item["departure"]),
            priority=int(item.get("priority", 0)),
        )
        for item in data["buses"]
    )

    weights = Weights(data.get("weights"))

    return Scenario(
        name=data.get("name", Path(path).stem),
        route=route,
        stations=stations,
        buses=buses,
        weights=weights,
        speed_kmph=float(data.get("speed_kmph", DEFAULT_SPEED_KMPH)),
        battery_range_km=float(data.get("battery_range_km", DEFAULT_BATTERY_RANGE_KM)),
        charge_minutes=float(data.get("charge_minutes", DEFAULT_CHARGE_MINUTES)),
        assumptions=tuple(data.get("assumptions", ())),
    )


def discover_scenarios(folder: str | Path) -> list[Path]:
    return sorted(Path(folder).glob("*.json"))
