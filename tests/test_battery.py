from scheduler.battery import distance_to_next_stop, next_station, remaining_distance
from scheduler.models import Direction, Route, Segment, Station, Scenario, Weights, Bus, TripState

SEGMENTS = (
    Segment("Bengaluru", "A", 100),
    Segment("A", "B", 120),
    Segment("B", "C", 100),
    Segment("C", "D", 120),
    Segment("D", "Kochi", 100),
)


def make_scenario():
    route = Route(SEGMENTS)
    stations = {n: Station(n) for n in ("A", "B", "C", "D")}
    return Scenario("t", route, stations, (), Weights())


def make_trip(direction):
    sc = make_scenario()
    bus = Bus("x", "kpn", direction, 0)
    order = sc.route.nodes(direction)
    legs = sc.route.legs(direction)
    return TripState(bus=bus, node_order=order, leg_distances=legs, remaining_range=240.0), sc


def test_forward_order_and_legs():
    sc = make_scenario()
    assert sc.route.nodes(Direction.FORWARD) == ["Bengaluru", "A", "B", "C", "D", "Kochi"]
    assert sc.route.legs(Direction.FORWARD) == [100, 120, 100, 120, 100]


def test_reverse_order_and_legs():
    sc = make_scenario()
    assert sc.route.nodes(Direction.REVERSE) == ["Kochi", "D", "C", "B", "A", "Bengaluru"]
    assert sc.route.legs(Direction.REVERSE) == [100, 120, 100, 120, 100]


def test_distance_to_next_stop_endpoint_counts_as_stop():
    trip, sc = make_trip(Direction.FORWARD)
    assert distance_to_next_stop(trip, 0, sc) == 100
    last = trip.last_index
    assert distance_to_next_stop(trip, last - 1, sc) == 100


def test_next_station_skips_endpoint():
    trip, sc = make_trip(Direction.FORWARD)
    assert next_station(trip, 1, sc) == "B"
    assert next_station(trip, trip.last_index - 1, sc) is None


def test_remaining_distance_decreases():
    trip, _ = make_trip(Direction.REVERSE)
    assert remaining_distance(trip, 0) == 540
    assert remaining_distance(trip, 2) == 320


def test_range_forces_at_least_two_charges_forward():
    trip, sc = make_trip(Direction.FORWARD)
    rng = sc.battery_range_km
    forced = 0
    for i in range(trip.last_index):
        need = distance_to_next_stop(trip, i, sc)
        if rng < need:
            forced += 1
            rng = sc.battery_range_km
        rng -= trip.leg_distances[i]
    assert forced >= 2
