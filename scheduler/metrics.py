from __future__ import annotations

from .delay import delay
from .models import SimResult
from .rules import HARD_RULES


def validate(result: SimResult) -> dict:
    violations = {}
    for rule in HARD_RULES:
        found = rule.check(result)
        if found:
            violations[rule.name] = found
    return {"valid": not violations, "violations": violations}


def summarise(result: SimResult) -> dict:
    waits = []
    operator_wait: dict[str, float] = {}
    for trip in result.trips.values():
        bus_wait = sum(s.wait for s in trip.sessions.values())
        waits.append(bus_wait)
        operator_wait[trip.bus.operator] = operator_wait.get(trip.bus.operator, 0.0) + bus_wait

    arrivals = [t.arrival_time for t in result.trips.values() if t.arrival_time is not None]
    departures = [t.bus.departure for t in result.trips.values()]
    delays = {t.bus.id: delay(result.scenario, t) for t in result.trips.values()}

    return {
        "buses": len(result.trips),
        "total_wait": sum(waits),
        "max_wait": max(waits) if waits else 0,
        "avg_wait": sum(waits) / len(waits) if waits else 0,
        "operator_wait": operator_wait,
        "max_delay": max(delays.values()) if delays else 0,
        "makespan": (max(arrivals) - min(departures)) if arrivals else 0,
    }
