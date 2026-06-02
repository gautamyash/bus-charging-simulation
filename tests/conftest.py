import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scheduler import discover_scenarios, load_scenario  # noqa: E402

SCENARIO_DIR = ROOT / "scenarios"


@pytest.fixture
def scenario_paths():
    return discover_scenarios(SCENARIO_DIR)


@pytest.fixture(params=discover_scenarios(SCENARIO_DIR), ids=lambda p: p.stem)
def scenario(request):
    return load_scenario(request.param)
