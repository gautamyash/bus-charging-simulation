from __future__ import annotations

from typing import Protocol

from .battery import remaining_distance
from .config import EPS


class SoftRule(Protocol):
    weight_key: str

    def value(self, ctx, item) -> float: ...


SOFT_RULES: list[SoftRule] = []


def soft_rule(cls):
    SOFT_RULES.append(cls())
    return cls


@soft_rule
class IndividualWaitRule:
    weight_key = "individual"

    def value(self, ctx, item) -> float:
        return ctx.now - item.arrival


@soft_rule
class OperatorFairnessRule:
    weight_key = "operator"

    def value(self, ctx, item) -> float:
        op = item.trip.bus.operator
        served = ctx.operator_charges.get(op, 0)
        if not served:
            return 0.0
        return ctx.operator_wait.get(op, 0.0) / served


@soft_rule
class NetworkImpactRule:
    weight_key = "overall"

    def value(self, ctx, item) -> float:
        remaining = remaining_distance(item.trip, item.index)
        total = sum(item.trip.leg_distances)
        if total <= 0:
            return 0.0
        return remaining / total * 100.0


HARD_RULES: list = []


def hard_rule(cls):
    HARD_RULES.append(cls())
    return cls


@hard_rule
class RangeNeverNegative:
    name = "battery range respected"

    def check(self, result) -> list[str]:
        bad = []
        sc = result.scenario
        for trip in result.trips.values():
            rng = sc.battery_range_km
            for i in range(1, len(trip.node_order)):
                rng -= trip.leg_distances[i - 1]
                if rng < -EPS:
                    bad.append(f"{trip.bus.id} ran out of range before {trip.node_order[i]}")
                    break
                if i in trip.sessions:
                    rng = sc.battery_range_km
        return bad


@hard_rule
class ChargerNoOverlap:
    name = "one bus per charger at a time"

    def check(self, result) -> list[str]:
        bad = []
        for station, sessions in result.station_sessions.items():
            by_charger: dict[int, list] = {}
            for s in sessions:
                by_charger.setdefault(s.charger_id, []).append(s)
            for cid, group in by_charger.items():
                group.sort(key=lambda s: s.charge_start)
                for a, b in zip(group, group[1:]):
                    if b.charge_start < a.charge_end - EPS:
                        bad.append(f"{station} charger {cid}: {a.bus_id} overlaps {b.bus_id}")
        return bad


@hard_rule
class ChargeDurationFixed:
    name = "charging duration correct"

    def check(self, result) -> list[str]:
        bad = []
        expected = result.scenario.charge_minutes
        for sessions in result.station_sessions.values():
            for s in sessions:
                if abs((s.charge_end - s.charge_start) - expected) > EPS:
                    bad.append(f"{s.bus_id} charged {s.charge_end - s.charge_start} min at {s.station}")
        return bad


@hard_rule
class MonotonicProgress:
    name = "no backtracking, times move forward"

    def check(self, result) -> list[str]:
        bad = []
        for trip in result.trips.values():
            times = [trip.arrivals[i] for i in sorted(trip.arrivals)]
            for a, b in zip(times, times[1:]):
                if b < a - EPS:
                    bad.append(f"{trip.bus.id} arrival times go backwards")
                    break
        return bad


@hard_rule
class NonNegativeWaits:
    name = "waits are non-negative"

    def check(self, result) -> list[str]:
        bad = []
        for sessions in result.station_sessions.values():
            for s in sessions:
                if s.wait < -EPS:
                    bad.append(f"{s.bus_id} has negative wait at {s.station}")
        return bad


@hard_rule
class AllTripsComplete:
    name = "every bus reaches its destination"

    def check(self, result) -> list[str]:
        return [t.bus.id for t in result.trips.values() if t.arrival_time is None]
