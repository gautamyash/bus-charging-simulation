from scheduler import Engine, load_scenario, summarise, validate
from scheduler.models import (
    Bus,
    ChargingSession,
    Direction,
    Route,
    Scenario,
    Segment,
    SimResult,
    Station,
    TripState,
    Weights,
)

from conftest import SCENARIO_DIR

SEGMENTS = (
    Segment("Bengaluru", "A", 100),
    Segment("A", "B", 120),
    Segment("B", "C", 100),
    Segment("C", "D", 120),
    Segment("D", "Kochi", 100),
)


def base_scenario():
    route = Route(SEGMENTS)
    stations = {n: Station(n) for n in ("A", "B", "C", "D")}
    return Scenario("t", route, stations, (), Weights())


def test_summarise_reports_expected_fields():
    sc = load_scenario(SCENARIO_DIR / "scenario1.json")
    stats = summarise(Engine(sc).run())
    assert stats["buses"] == len(sc.buses)
    assert stats["total_wait"] >= 0
    assert stats["max_wait"] <= stats["total_wait"]
    assert set(stats["operator_wait"]) == {b.operator for b in sc.buses}


def test_clean_run_validates():
    sc = load_scenario(SCENARIO_DIR / "scenario1.json")
    assert validate(Engine(sc).run())["valid"]


def test_overlap_is_caught():
    sc = base_scenario()
    a = ChargingSession("bus-1", "B", 0, arrival=0, charge_start=0, charge_end=25)
    b = ChargingSession("bus-2", "B", 0, arrival=10, charge_start=10, charge_end=35)
    result = SimResult(sc, {}, {"A": [], "B": [a, b], "C": [], "D": []})
    report = validate(result)
    assert not report["valid"]
    assert "one bus per charger at a time" in report["violations"]


def test_range_violation_is_caught():
    sc = base_scenario()
    bus = Bus("runner", "kpn", Direction.FORWARD, 0)
    order = sc.route.nodes(Direction.FORWARD)
    legs = sc.route.legs(Direction.FORWARD)
    trip = TripState(bus=bus, node_order=order, leg_distances=legs, remaining_range=240.0)
    trip.arrivals = {i: 0 for i in range(len(order))}
    trip.arrival_time = 0
    result = SimResult(sc, {"runner": trip}, {n: [] for n in sc.stations})
    report = validate(result)
    assert not report["valid"]
    assert "battery range respected" in report["violations"]
