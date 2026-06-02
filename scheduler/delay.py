from __future__ import annotations

from .battery import distance_to_next_stop
from .models import Scenario, TripState


def ideal_minutes(scenario: Scenario, trip: TripState) -> float:
    stops = 0
    rng = scenario.battery_range_km
    for i in range(trip.last_index):
        node = trip.node_order[i]
        if node in scenario.stations and rng < distance_to_next_stop(trip, i, scenario):
            stops += 1
            rng = scenario.battery_range_km
        rng -= trip.leg_distances[i]
    drive = scenario.travel_minutes(sum(trip.leg_distances))
    return drive + stops * scenario.charge_minutes


def actual_minutes(trip: TripState) -> float:
    if trip.arrival_time is None:
        return float("inf")
    return trip.arrival_time - trip.bus.departure


def delay(scenario: Scenario, trip: TripState) -> float:
    return actual_minutes(trip) - ideal_minutes(scenario, trip)
