from __future__ import annotations

from .models import Weights
from .rules import SOFT_RULES


def selection_score(ctx, item, weights: Weights) -> float:
    total = 0.0
    for rule in SOFT_RULES:
        w = weights.get(rule.weight_key)
        if w == 0.0:
            continue
        total += w * rule.value(ctx, item)
    return total


def rank_waiting(ctx, waiting, weights: Weights):
    scored = [
        (selection_score(ctx, item, weights), -item.arrival, item.trip.bus.id, item)
        for item in waiting
    ]
    scored.sort(key=lambda row: (-row[0], -row[1], row[2]))
    return [row[3] for row in scored]
