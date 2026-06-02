# Bus Charging Scheduler

Electric buses run a fixed corridor (Bengaluru ↔ Kochi) with four charging stations (A, B, C, D) in between. Buses travel in both directions and share the same chargers. This app decides, for every bus, which stations it charges at and the order in which buses use each charger, then shows the resulting timetable.

The scheduler is a discrete-event simulation. Buses move through a priority queue of events, and when several buses contend for the same charger the order is settled by a weighted score. Because state evolves as the simulation runs, a wait at one station naturally pushes back every downstream arrival for that bus and reshapes the queues it meets later.

## Run it locally

```
pip install -r requirements.txt
streamlit run app.py
```

The dropdown is populated by scanning the `scenarios/` folder, so dropping a new JSON file in there makes it show up with no code change. Pick a scenario to see the input data, the per-bus timetable, and the per-station charging order, along with a validation banner.

## Run the tests

```
pytest
```

The suite covers battery legality, forward and reverse traversal, charger non-overlap, the event queue, the scoring and priority logic, delay propagation, multi-charger behaviour, and validity of all five scenarios.

## Project layout

```
app.py                Streamlit UI
scheduler/            simulation engine and rules
  models.py           data classes for route, bus, trip, session, result
  loader.py           reads a scenario JSON into the data model
  queue.py            event priority queue
  engine.py           the event loop and state transitions
  battery.py          range and next-stop math
  station_queue.py    chargers and waiting lists per station
  rules.py            soft rules (scoring) and hard rules (validation)
  scoring.py          turns soft rules + weights into a priority order
  priority.py         picks the next bus to charge
  delay.py            ideal vs actual trip time
  metrics.py          validate() and summarise()
  timeline.py         shapes results into tables for the UI
scenarios/            the five scenarios as data files
tests/                pytest suite
```

## Changing a weight

Weights live in the scenario file, nowhere else:

```json
"weights": { "individual": 1.0, "operator": 2.0, "overall": 1.0 }
```

`individual` favours the bus that has waited longest, `operator` favours operators whose fleet has absorbed the most waiting so far, and `overall` favours buses with the most journey still ahead of them. Edit the value, reload the scenario, and the charger ordering changes. Scenario 4 is set up to show this: raising `operator` pulls the dominant operator's total wait down while leaving the network's total wait unchanged.

## Adding a new rule

A rule is a small class registered with a decorator. To add a soft rule that nudges scheduling, drop this into `scheduler/rules.py`:

```python
@soft_rule
class PriorityBusRule:
    weight_key = "priority"

    def value(self, ctx, item):
        return 100.0 if item.trip.bus.priority else 0.0
```

Add a `"priority"` entry to the weights block in the scenarios that should use it. The engine does not change. Hard rules work the same way with `@hard_rule` and a `check(result)` method that returns a list of violation messages; `validate()` runs every registered hard rule automatically.

## Assumptions

- Speed is constant (60 km/h by default), so a 100 km leg takes 100 minutes.
- The endpoints fully charge every bus before departure and are not part of the scheduling problem.
- Buses charge as late as range allows, and pull a charge earlier only when the next required station is busy and the current one is free. This keeps every schedule feasible while trimming avoidable waiting.
- A charge always fills to full and takes a fixed 25 minutes.
- A bus that arrives at a free charger still joins the back of any existing queue, so no late arrival jumps ahead of buses already waiting.
- Departure times are clock times on one evening; arrivals after midnight are shown with a `+1d` marker.

## Limitations

- Travel time is deterministic; there is no traffic or speed variation.
- Charging is modelled as a fixed block, not a state-of-charge curve.
- The station-selection heuristic is greedy and feasibility-first rather than a global optimum; it is deterministic and explainable, which matters more here than squeezing out the last minute of wait.
