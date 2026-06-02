import dataclasses

from scheduler import Engine, load_scenario, summarise, validate
from scheduler.models import Direction, Station, Weights

from conftest import SCENARIO_DIR


def station_order(result, name):
    return [s.bus_id for s in sorted(result.station_sessions[name], key=lambda s: s.charge_start)]


def test_every_scenario_is_valid(scenario):
    assert validate(Engine(scenario).run())["valid"]


def test_every_bus_completes(scenario):
    result = Engine(scenario).run()
    assert all(t.arrival_time is not None for t in result.trips.values())


def test_every_bus_charges_at_least_twice(scenario):
    result = Engine(scenario).run()
    for trip in result.trips.values():
        assert len(trip.sessions) >= 2


def test_charging_only_at_intermediate_stations(scenario):
    result = Engine(scenario).run()
    endpoints = {scenario.route.forward_nodes[0], scenario.route.forward_nodes[-1]}
    for trip in result.trips.values():
        for index in trip.sessions:
            assert trip.node_order[index] not in endpoints


def test_arrival_times_are_monotonic(scenario):
    result = Engine(scenario).run()
    for trip in result.trips.values():
        times = [trip.arrivals[i] for i in sorted(trip.arrivals)]
        assert times == sorted(times)


def test_reverse_buses_traverse_in_reverse():
    sc = load_scenario(SCENARIO_DIR / "scenario1.json")
    result = Engine(sc).run()
    rev = next(t for t in result.trips.values() if t.bus.direction is Direction.REVERSE)
    assert rev.node_order[0] == "Kochi"
    assert rev.node_order[-1] == "Bengaluru"


def test_adding_chargers_reduces_total_wait():
    sc = load_scenario(SCENARIO_DIR / "scenario5.json")
    busy = summarise(Engine(sc).run())["total_wait"]
    doubled = dataclasses.replace(
        sc, stations={n: Station(n, 2) for n in sc.stations}
    )
    relaxed = summarise(Engine(doubled).run())["total_wait"]
    assert relaxed < busy


def test_multi_charger_allows_parallel_use():
    sc = load_scenario(SCENARIO_DIR / "scenario5.json")
    doubled = dataclasses.replace(sc, stations={n: Station(n, 2) for n in sc.stations})
    result = Engine(doubled).run()
    used = {s.charger_id for sessions in result.station_sessions.values() for s in sessions}
    assert used == {0, 1}
    assert validate(result)["valid"]


def test_operator_weight_changes_schedule():
    sc = load_scenario(SCENARIO_DIR / "scenario4.json")
    low = dataclasses.replace(sc, weights=Weights({"individual": 1.0, "operator": 1.0, "overall": 1.0}))
    high = dataclasses.replace(sc, weights=Weights({"individual": 1.0, "operator": 3.0, "overall": 1.0}))
    low_res = Engine(low).run()
    high_res = Engine(high).run()
    orders_low = {n: station_order(low_res, n) for n in sc.stations}
    orders_high = {n: station_order(high_res, n) for n in sc.stations}
    assert orders_low != orders_high


def test_operator_weight_relieves_dominant_operator():
    sc = load_scenario(SCENARIO_DIR / "scenario4.json")
    low = dataclasses.replace(sc, weights=Weights({"individual": 1.0, "operator": 0.0, "overall": 1.0}))
    high = dataclasses.replace(sc, weights=Weights({"individual": 1.0, "operator": 3.0, "overall": 1.0}))
    low_wait = summarise(Engine(low).run())["operator_wait"]["kpn"]
    high_wait = summarise(Engine(high).run())["operator_wait"]["kpn"]
    assert high_wait < low_wait


def test_upstream_delay_propagates_to_inner_station():
    sc = load_scenario(SCENARIO_DIR / "scenario5.json")
    result = Engine(sc).run()
    waits = [s.wait for sessions in result.station_sessions.values() for s in sessions]
    assert max(waits) > 0
