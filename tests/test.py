from scheduler import Engine, discover_scenarios, load_scenario, validate

from conftest import SCENARIO_DIR


def test_all_scenarios_discovered_and_valid():
    paths = discover_scenarios(SCENARIO_DIR)
    assert len(paths) == 5
    for path in paths:
        scenario = load_scenario(path)
        assert validate(Engine(scenario).run())["valid"]
