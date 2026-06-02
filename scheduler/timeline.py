from __future__ import annotations

from .models import SimResult, TripState


def fmt_time(minutes) -> str:
    if minutes is None:
        return "-"
    total = int(round(minutes))
    day = total // 1440
    hh = (total % 1440) // 60
    mm = total % 60
    label = f"{hh:02d}:{mm:02d}"
    return label if day == 0 else f"{label} +{day}d"


def bus_timeline(trip: TripState) -> list[dict]:
    rows = []
    for index, node in enumerate(trip.node_order):
        arrival = trip.arrivals.get(index)
        session = trip.sessions.get(index)
        if index == 0:
            rows.append({
                "node": node,
                "event": "depart origin",
                "arrival": fmt_time(arrival),
                "wait": "",
                "charge_start": "",
                "charge_end": "",
                "depart": fmt_time(arrival),
            })
        elif index == trip.last_index:
            rows.append({
                "node": node,
                "event": "arrive destination",
                "arrival": fmt_time(arrival),
                "wait": "",
                "charge_start": "",
                "charge_end": "",
                "depart": "",
            })
        elif session is not None:
            rows.append({
                "node": node,
                "event": "charge",
                "arrival": fmt_time(arrival),
                "wait": str(int(session.wait)),
                "charge_start": fmt_time(session.charge_start),
                "charge_end": fmt_time(session.charge_end),
                "depart": fmt_time(session.departure),
            })
        else:
            rows.append({
                "node": node,
                "event": "pass through",
                "arrival": fmt_time(arrival),
                "wait": "",
                "charge_start": "",
                "charge_end": "",
                "depart": fmt_time(arrival),
            })
    return rows


def station_order(result: SimResult, station: str) -> list[dict]:
    sessions = sorted(result.station_sessions.get(station, []), key=lambda s: s.charge_start)
    rows = []
    for position, s in enumerate(sessions, start=1):
        rows.append({
            "order": position,
            "bus": s.bus_id,
            "charger": s.charger_id,
            "arrival": fmt_time(s.arrival),
            "wait": str(int(s.wait)),
            "charge_start": fmt_time(s.charge_start),
            "charge_end": fmt_time(s.charge_end),
        })
    return rows


def charging_plan(trip: TripState) -> list[str]:
    return [trip.node_order[i] for i in sorted(trip.sessions)]