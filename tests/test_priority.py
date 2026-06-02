from scheduler.models import Weights
from scheduler.priority import choose_next

from test_scoring import Ctx, waiting


class Runtime:
    def __init__(self, waiting):
        self.waiting = waiting


def test_choose_next_returns_highest_score():
    ctx = Ctx(now=60)
    a = waiting("kpn", arrival=0)
    b = waiting("flixbus", arrival=40)
    rt = Runtime([b, a])
    w = Weights({"individual": 1.0, "operator": 0.0, "overall": 0.0})
    assert choose_next(ctx, rt, w) is a


def test_choose_next_empty_returns_none():
    ctx = Ctx(now=0)
    rt = Runtime([])
    assert choose_next(ctx, rt, Weights()) is None
