from __future__ import annotations

import heapq
import itertools
from dataclasses import dataclass
from typing import Any


@dataclass(order=True)
class _Entry:
    time: float
    rank: int
    seq: int
    payload: Any


ARRIVE = 0
CHARGE_COMPLETE = 1


class EventQueue:
    def __init__(self) -> None:
        self._heap: list[_Entry] = []
        self._seq = itertools.count()

    def push(self, time: float, rank: int, payload: Any) -> None:
        heapq.heappush(self._heap, _Entry(time, rank, next(self._seq), payload))

    def pop(self) -> tuple[float, Any]:
        entry = heapq.heappop(self._heap)
        return entry.time, entry.payload

    def __bool__(self) -> bool:
        return bool(self._heap)
