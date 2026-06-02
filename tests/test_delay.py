from scheduler import Engine, load_scenario
from scheduler.delay import actual_minutes, delay, ideal_minutes

from conftest import SCENARIO_DIR


def test_ideal_minutes_counts_drive_plus_forced_charges():
    sc = load_scenario(SCENARIO_DIR / "scenario1.json")
    res = Engine(sc).run()
    trip = next(iter(res.trips.values()))
    drive = sc.travel_minutes(sum(trip.leg_distances))
    ideal = ideal_minutes(sc, trip)
    assert ideal >= drive + 2 * sc.charge_minutes


def test_actual_never_below_ideal():
    sc = load_scenario(SCENARIO_DIR / "scenario2.json")
    res = Engine(sc).run()
    for trip in res.trips.values():
        assert actual_minutes(trip) >= ideal_minutes(sc, trip) - 1e-6
        assert delay(sc, trip) >= -1e-6


def test_waiting_pushes_arrival_later():
    quiet = load_scenario(SCENARIO_DIR / "scenario3.json")
    busy = load_scenario(SCENARIO_DIR / "scenario5.json")
    quiet_delay = max(delay(quiet, t) for t in Engine(quiet).run().trips.values())
    busy_delay = max(delay(busy, t) for t in Engine(busy).run().trips.values())
    assert busy_delay > quiet_delay
