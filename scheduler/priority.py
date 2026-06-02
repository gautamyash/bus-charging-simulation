from __future__ import annotations

from .scoring import rank_waiting


def choose_next(ctx, station_runtime, weights):
    ordered = rank_waiting(ctx, station_runtime.waiting, weights)
    return ordered[0] if ordered else None
