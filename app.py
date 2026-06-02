from pathlib import Path

import pandas as pd
import streamlit as st

from scheduler import (
    Engine,
    bus_timeline,
    charging_plan,
    discover_scenarios,
    fmt_time,
    load_scenario,
    station_order,
    summarise,
    validate,
)
from scheduler.models import Direction

SCENARIO_DIR = Path(__file__).parent / "scenarios"

st.set_page_config(page_title="Bus Charging Scheduler", layout="wide")


@st.cache_data
def run_scenario(path_str: str):
    scenario = load_scenario(path_str)
    result = Engine(scenario).run()
    return scenario, result


def direction_label(direction: Direction) -> str:
    return "Bengaluru -> Kochi" if direction is Direction.FORWARD else "Kochi -> Bengaluru"


paths = discover_scenarios(SCENARIO_DIR)
if not paths:
    st.error("No scenario files found in scenarios/.")
    st.stop()

st.title("Bus Charging Scheduler")

labels = {load_scenario(p).name: str(p) for p in paths}
choice = st.selectbox("Scenario", list(labels.keys()))
scenario, result = run_scenario(labels[choice])

stats = summarise(result)
report = validate(result)

top = st.columns(4)
top[0].metric("Buses", stats["buses"])
top[1].metric("Total wait (min)", int(stats["total_wait"]))
top[2].metric("Max wait (min)", int(stats["max_wait"]))
top[3].metric("Schedule valid", "yes" if report["valid"] else "no")

if report["valid"]:
    st.success("All hard rules pass: range respected, one bus per charger, fixed charge time, no backtracking, every trip completes.")
else:
    st.error("Hard rule violations detected.")
    for rule, items in report["violations"].items():
        st.write(f"**{rule}**")
        for item in items:
            st.write(f"- {item}")

scenario_tab, bus_tab, station_tab = st.tabs(["Scenario", "Per-bus timetable", "Per-station order"])

with scenario_tab:
    left, right = st.columns(2)
    with left:
        st.subheader("Route")
        st.dataframe(
            pd.DataFrame(
                [(s.start, s.end, int(s.distance)) for s in scenario.route.segments],
                columns=["from", "to", "km"],
            ),
            hide_index=True,
            width='stretch',
        )
        st.subheader("Stations")
        st.dataframe(
            pd.DataFrame(
                [(name, station.chargers) for name, station in scenario.stations.items()],
                columns=["station", "chargers"],
            ),
            hide_index=True,
            width='stretch',
        )
    with right:
        st.subheader("Physical settings")
        st.dataframe(
            pd.DataFrame(
                [
                    ("speed", f"{scenario.speed_kmph:g} km/h"),
                    ("battery range", f"{scenario.battery_range_km:g} km"),
                    ("charge time", f"{scenario.charge_minutes:g} min"),
                ],
                columns=["setting", "value"],
            ),
            hide_index=True,
            width='stretch',
        )
        st.subheader("Weights")
        st.dataframe(
            pd.DataFrame(
                sorted(scenario.weights.as_dict().items()),
                columns=["weight", "value"],
            ),
            hide_index=True,
            width='stretch',
        )

    st.subheader("Buses")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "bus": b.id,
                    "operator": b.operator,
                    "direction": direction_label(b.direction),
                    "departure": fmt_time(b.departure),
                }
                for b in scenario.buses
            ]
        ),
        hide_index=True,
        width='stretch',
    )

    if scenario.assumptions:
        st.subheader("Assumptions")
        for note in scenario.assumptions:
            st.write(f"- {note}")

with bus_tab:
    for bus in scenario.buses:
        trip = result.trips[bus.id]
        plan = charging_plan(trip)
        header = f"{bus.id} | {bus.operator} | {direction_label(bus.direction)}"
        subtitle = f"charges at {', '.join(plan)}" if plan else "no charge scheduled"
        arrival = fmt_time(trip.arrival_time)
        with st.expander(f"{header}  —  {subtitle}  —  arrives {arrival}"):
            st.dataframe(
                pd.DataFrame(bus_timeline(trip)),
                hide_index=True,
                width='stretch',
            )

with station_tab:
    for name in scenario.stations:
        st.subheader(f"Station {name}")
        rows = station_order(result, name)
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch')
        else:
            st.write("No buses charged here.")