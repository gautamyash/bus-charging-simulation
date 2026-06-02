from scheduler.models import Bus, Direction, TripState, Waiting, Weights
from scheduler.scoring import rank_waiting, selection_score


class Ctx:
    def __init__(self, now):
        self.now = now
        self.operator_wait = {}
        self.operator_charges = {}

    def travel_minutes(self, distance):
        return distance


def trip(operator, legs=(100, 120, 100, 120, 100)):
    bus = Bus("b-" + operator, operator, Direction.FORWARD, 0)
    order = ["Bengaluru", "A", "B", "C", "D", "Kochi"]
    return TripState(bus=bus, node_order=order, leg_distances=list(legs), remaining_range=240.0)


def waiting(operator, index=2, arrival=0):
    return Waiting(trip=trip(operator), index=index, arrival=arrival)


def test_longer_wait_scores_higher_on_individual():
    ctx = Ctx(now=60)
    early = waiting("kpn", arrival=0)
    late = waiting("flixbus", arrival=50)
    w = Weights({"individual": 1.0, "operator": 0.0, "overall": 0.0})
    assert selection_score(ctx, early, w) > selection_score(ctx, late, w)


def test_operator_backlog_lifts_score_only_when_weighted():
    ctx = Ctx(now=30)
    ctx.operator_wait = {"kpn": 200.0, "flixbus": 0.0}
    ctx.operator_charges = {"kpn": 2, "flixbus": 1}
    a = waiting("kpn", arrival=10)
    b = waiting("flixbus", arrival=10)
    off = Weights({"individual": 1.0, "operator": 0.0, "overall": 0.0})
    on = Weights({"individual": 1.0, "operator": 2.0, "overall": 0.0})
    assert selection_score(ctx, a, off) == selection_score(ctx, b, off)
    assert selection_score(ctx, a, on) > selection_score(ctx, b, on)


def test_operator_weight_can_reorder_queue():
    ctx = Ctx(now=40)
    ctx.operator_wait = {"kpn": 300.0, "flixbus": 0.0}
    ctx.operator_charges = {"kpn": 3, "flixbus": 1}
    waited_longer = waiting("flixbus", arrival=0)
    starved_operator = waiting("kpn", arrival=20)
    queue = [waited_longer, starved_operator]
    indiv = Weights({"individual": 1.0, "operator": 0.0, "overall": 0.0})
    operator = Weights({"individual": 1.0, "operator": 3.0, "overall": 0.0})
    assert rank_waiting(ctx, queue, indiv)[0] is waited_longer
    assert rank_waiting(ctx, queue, operator)[0] is starved_operator


def test_tie_breaks_by_arrival_then_id():
    ctx = Ctx(now=10)
    first = waiting("kpn", arrival=0)
    second = waiting("kpn", arrival=5)
    w = Weights({"individual": 0.0, "operator": 0.0, "overall": 0.0})
    order = rank_waiting(ctx, [second, first], w)
    assert order[0] is first
