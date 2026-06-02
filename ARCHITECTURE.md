# Architecture

## The approach: discrete-event simulation

The core decision was to model the corridor as a discrete-event simulation rather than generating timelines and patching delays afterwards.

The reason is that the stations are coupled. A bus that waits twenty minutes for a charger at B does not just arrive at B late; it arrives at C late, which changes who it competes with at C, which can change who waits there, and so on down the line. Any approach that computes each bus's timeline independently and then "fixes up" conflicts has to re-derive these knock-on effects by hand, and gets them subtly wrong as soon as the contention is non-trivial. A simulation gets them for free, because it only ever advances real state.

The engine holds one priority queue of events ordered by time. Two event kinds are enough to express the whole system:

- **arrive** — a bus reaches the next node on its route.
- **charge complete** — a charger finishes and can take the next bus.

The loop pops the earliest event, mutates state (battery, charger occupancy, waiting lists, recorded sessions), and schedules whatever new events that produces (a departure becomes a future arrival; starting a charge schedules its completion). When a charge completes and buses are waiting, the scheduler scores the waiting buses and starts the best one. Nothing is precomputed; delays emerge from the order in which events fire. When two buses arrive in the same minute, an `arrive` event is ordered before a `charge complete` event at the same timestamp so simultaneous arrivals compete through the same scoring path rather than through arrival luck.

## Data model

The data model is deliberately the centre of gravity of the design, because the assignment is really a test of whether the world can grow without the code changing.

- **Route** is an ordered tuple of **Segment**`(start, end, distance)`. Nodes and per-leg distances are *derived* from the segments for a given direction. Forward is the segment order; reverse is the segments reversed. There is no `distance_from_previous` field anywhere, which is what lets reverse traffic be physically correct instead of a special case.
- **Station**`(name, chargers)` carries its own charger count. The engine never assumes one charger; it asks the station how many it has.
- **Bus**`(id, operator, direction, departure, priority)` is pure input. `priority` already exists in the model even though no current rule reads it, so a priority-bus rule needs no schema change.
- **Weights** is a thin map with named accessors. Any key can exist; rules look up the key they care about and ignore the rest.
- **Scenario** bundles route, stations, buses, weights, and the physical constants (speed, range, charge time) plus free-text assumptions. Everything the scheduler needs to run is inside one Scenario object loaded from one JSON file.
- **TripState** is the per-bus evolving state: node order, leg distances, remaining range, recorded arrivals and charging sessions. **ChargingSession** keeps arrival, charge start, and charge end as distinct timestamps so wait (`start - arrival`) and departure (`end`) are never conflated.
- **SimResult** is the output: every trip plus the per-station session lists. The UI, the metrics, and the validator all read this one structure.

A scenario file looks like this, and this is the entire contract:

```json
{
  "name": "Scenario 1 - Even spacing",
  "route": { "segments": [ { "start": "Bengaluru", "end": "A", "distance": 100 }, ... ] },
  "stations": [ { "name": "A", "chargers": 1 }, ... ],
  "weights": { "individual": 1.0, "operator": 1.0, "overall": 1.0 },
  "speed_kmph": 60, "battery_range_km": 240, "charge_minutes": 25,
  "buses": [ { "id": "bus-BK-01", "operator": "kpn", "direction": "forward", "departure": "19:00" }, ... ]
}
```

## Changes anticipated, and how the design absorbs them

This is the part the design was built around. For each, "data only" means no change to engine, scoring, or validation code.

| Change | How it is handled | Code change? |
| --- | --- | --- |
| **More buses** | Add bus entries to the scenario file. | Data only |
| **More operators** | Operators are just strings on buses; fairness aggregates by whatever strings appear. | Data only |
| **More chargers at a station** | Set `"chargers": 2`. The station builds a pool and hands out the first free charger; the engine already loops over the pool. | Data only |
| **A new station** | Split a segment into two and add the station to the list. Node order, legs, and forced-charge points all re-derive. | Data only |
| **A different route or a longer corridor** | Replace the segments. Both directions re-derive from the new edge list. | Data only |
| **Different speed / charge time / battery range** | They are scenario fields read at run time, never constants in the logic. | Data only |
| **A second route sharing stations** | Stations are keyed by name. Two scenarios (or an extended bus list carrying a route id) can target the same station names; the per-station charger pool already serialises whoever shows up. The engine schedules by event time, not by route. | Data only / small loader extension |
| **Priority buses** | `Bus.priority` already exists. A `PriorityBusRule` reads it and a `"priority"` weight turns it on. | New rule class |
| **Time-of-day electricity pricing** | A soft rule that scores the projected charge window against a price table carried in the scenario. Cheaper windows score higher. | New rule class (+ data) |
| **Driver shift limits** | A hard rule that flags any trip whose driving time crosses a shift boundary, plus a soft rule that prefers schedules respecting it. | New rule class |
| **A new optimisation goal** | Add a soft rule and a weight key. | New rule class |
| **A new correctness constraint** | Add a hard rule; `validate()` discovers it through the registry. | New rule class |

The pattern is that the *world* (sizes, distances, counts, constants, fleets) is data, and *policy* (what to optimise, what counts as illegal) is a registry of small classes. Neither touches the event loop.

## The rule engine

Rules are registered with decorators into two lists. Soft rules influence ordering; hard rules define legality.

```python
SOFT_RULES = []
def soft_rule(cls):
    SOFT_RULES.append(cls())
    return cls
```

`selection_score` walks `SOFT_RULES`, multiplies each rule's value by its weight, and sums. `validate` walks `HARD_RULES` and collects violations. Adding a rule is adding a class; the engine never learns its name.

The three soft rules are kept on comparable per-bus scales so the weights genuinely trade off rather than one term dominating by raw magnitude:

- **individual** — how long *this* bus has waited.
- **operator** — the average wait already absorbed by *this operator's* fleet, independent of this bus's own wait, so it is an orthogonal fairness signal.
- **overall** — the share of the journey still ahead, favouring throughput by moving the buses with the most distance left.

Higher score is served first; ties break by earliest arrival, then bus id, which keeps every run deterministic.

### Changing a weight

One value in the scenario file:

```json
"weights": { "individual": 1.0, "operator": 2.0, "overall": 1.0 }
```

Scenario 4 demonstrates the effect. With `operator` at 0 the dominant operator (kpn) absorbs the most waiting; raising the operator weight reorders contended chargers so kpn's total wait drops (430 → 405 → 380 minutes as the weight goes 0 → 1 → 2) while the network's total wait is unchanged — the scheduler is reallocating who waits, not inventing free capacity.

### Adding a rule

```python
@soft_rule
class ElectricityPriceRule:
    weight_key = "price"

    def value(self, ctx, item):
        return -price_at(ctx.now)
```

Add `"price"` to the weights of any scenario that should care, and the engine starts taking it into account with no other change. A hard rule is the same shape with a `check(result)` method returning violation strings.

## Station selection

Two charges are mandatory for a 540 km trip on a 240 km range. The scheduler charges as late as range allows, which is always feasible, and only pulls a charge forward opportunistically: when the current charger is free, no one is waiting, and the next required station is currently busy. This trades a guaranteed-feasible baseline for measurably less waiting (for example Scenario 1 drops from 900 to 750 total wait) without ever risking an illegal schedule, and it remains deterministic and easy to explain.

## Validation

Validation is independent of the engine. It recomputes each bus's range leg by leg from the route data rather than trusting the simulation, checks charger timelines for overlap, confirms charge durations and non-negative waits, checks that arrivals only move forward, and that every trip completes. The UI surfaces the result as a banner, so an invalid schedule fails loudly instead of looking fine.

## Tradeoffs

- **Greedy, not globally optimal.** Station choice and queue order are local decisions. A global optimiser could shave more waiting but would be harder to explain, harder to keep deterministic, and harder to extend rule by rule — which are the properties this problem actually rewards.
- **Deterministic by construction.** All ties resolve through fixed keys, so a scenario always produces the same schedule. That makes the tests meaningful and the behaviour defensible.
- **Two event types.** Departure and charge-start are modelled as immediate transitions rather than their own events, which keeps the loop small. They can be promoted to first-class events if a future rule needs to hook them.
- **Integer-minute timestamps.** Fine at this resolution; the model would move to floats if sub-minute precision ever mattered.

## Assumptions

Constant speed, full charge to a fixed duration, endpoints charge for free and are not scheduled, late arrivals never jump an existing queue, and clock times are a single evening with a `+1d` marker past midnight. These are recorded in each scenario file and in the README so they travel with the data.
