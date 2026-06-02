from __future__ import annotations

from .battery import distance_to_next_stop, next_station
from .config import EPS
from .models import ChargingSession, Scenario, SimResult, TripState, Waiting
from .priority import choose_next
from .queue import ARRIVE, CHARGE_COMPLETE, EventQueue
from .station_queue import StationRuntime


class Engine:
    def __init__(self, scenario: Scenario):
        self.scenario = scenario
        self.now = 0.0
        self.operator_wait: dict[str, float] = {}
        self.operator_charges: dict[str, int] = {}
        self.events = EventQueue()
        self.station_rt = {
            name: StationRuntime.build(station) for name, station in scenario.stations.items()
        }
        self.trips: dict[str, TripState] = {}

    def travel_minutes(self, distance: float) -> float:
        return self.scenario.travel_minutes(distance)

    def run(self) -> SimResult:
        for bus in self.scenario.buses:
            order = self.scenario.route.nodes(bus.direction)
            legs = self.scenario.route.legs(bus.direction)
            trip = TripState(
                bus=bus,
                node_order=order,
                leg_distances=legs,
                remaining_range=self.scenario.battery_range_km,
            )
            trip.arrivals[0] = bus.departure
            self.trips[bus.id] = trip
            first_arrival = bus.departure + self.travel_minutes(legs[0])
            self.events.push(first_arrival, ARRIVE, ("arrive", trip, 1))

        while self.events:
            time, payload = self.events.pop()
            self.now = time
            tag = payload[0]
            if tag == "arrive":
                self._on_arrive(time, payload[1], payload[2])
            else:
                self._on_complete(time, payload[1], payload[2], payload[3], payload[4])

        station_sessions = {name: rt.sessions for name, rt in self.station_rt.items()}
        return SimResult(self.scenario, self.trips, station_sessions)

    def _on_arrive(self, now: float, trip: TripState, index: int) -> None:
        trip.remaining_range -= trip.leg_distances[index - 1]
        trip.arrivals[index] = now
        node = trip.node_order[index]

        if index == trip.last_index:
            trip.arrival_time = now
            return

        if node not in self.scenario.stations:
            self._depart(trip, index, now)
            return

        rt = self.station_rt[node]
        if self._should_charge(trip, index, rt, now):
            self._request_charge(trip, index, rt, now)
        else:
            self._depart(trip, index, now)

    def _should_charge(self, trip, index, rt, now) -> bool:
        needed = distance_to_next_stop(trip, index, self.scenario)
        if trip.remaining_range < needed - EPS:
            return True
        if rt.waiting or not rt.has_free(now):
            return False
        nxt = next_station(trip, index, self.scenario)
        if nxt is None:
            return False
        return not self.station_rt[nxt].has_free(now)

    def _request_charge(self, trip, index, rt, now) -> None:
        charger = rt.free_charger(now)
        if charger is not None and not rt.waiting:
            self._start_charge(trip, index, rt, charger, now, now)
        else:
            rt.waiting.append(Waiting(trip=trip, index=index, arrival=now))

    def _start_charge(self, trip, index, rt, charger, arrival, start) -> None:
        end = start + self.scenario.charge_minutes
        charger.busy_until = end
        charger.occupant = trip.bus.id
        session = ChargingSession(
            bus_id=trip.bus.id,
            station=rt.name,
            charger_id=charger.id,
            arrival=int(round(arrival)),
            charge_start=int(round(start)),
            charge_end=int(round(end)),
        )
        trip.sessions[index] = session
        rt.sessions.append(session)
        operator = trip.bus.operator
        self.operator_wait[operator] = self.operator_wait.get(operator, 0.0) + (start - arrival)
        self.operator_charges[operator] = self.operator_charges.get(operator, 0) + 1
        trip.remaining_range = self.scenario.battery_range_km
        self.events.push(end, CHARGE_COMPLETE, ("complete", trip, index, rt.name, charger.id))

    def _on_complete(self, now, trip, index, station_name, charger_id) -> None:
        rt = self.station_rt[station_name]
        charger = next(c for c in rt.chargers if c.id == charger_id)
        self._depart(trip, index, now)
        if charger.occupant == trip.bus.id:
            charger.occupant = None
            charger.busy_until = now
            self._serve_waiting(rt, now)

    def _serve_waiting(self, rt, now) -> None:
        while rt.waiting and rt.has_free(now):
            picked = choose_next(self, rt, self.scenario.weights)
            rt.waiting.remove(picked)
            charger = rt.free_charger(now)
            self._start_charge(picked.trip, picked.index, rt, charger, picked.arrival, now)

    def _depart(self, trip, index, depart_time) -> None:
        leg = trip.leg_distances[index]
        arrival = depart_time + self.travel_minutes(leg)
        self.events.push(arrival, ARRIVE, ("arrive", trip, index + 1))
