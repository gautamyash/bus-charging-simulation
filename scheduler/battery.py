from __future__ import annotations

from .models import Scenario, TripState


def distance_to_next_stop(trip: TripState, index: int, scenario: Scenario) -> float:
    total = 0.0
    i = index
    last = trip.last_index
    while i < last:
        total += trip.leg_distances[i]
        i += 1
        if i == last or trip.node_order[i] in scenario.stations:
            return total
    return total


def next_station(trip: TripState, index: int, scenario: Scenario):
    i = index
    last = trip.last_index
    while i < last:
        i += 1
        if i == last:
            return None
        if trip.node_order[i] in scenario.stations:
            return trip.node_order[i]
    return None


def remaining_distance(trip: TripState, index: int) -> float:
    return sum(trip.leg_distances[index:])
