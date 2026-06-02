from scheduler.queue import ARRIVE, CHARGE_COMPLETE, EventQueue


def test_pops_in_time_order():
    q = EventQueue()
    q.push(30, ARRIVE, "c")
    q.push(10, ARRIVE, "a")
    q.push(20, ARRIVE, "b")
    assert [q.pop()[1] for _ in range(3)] == ["a", "b", "c"]


def test_arrive_before_complete_at_same_time():
    q = EventQueue()
    q.push(100, CHARGE_COMPLETE, "complete")
    q.push(100, ARRIVE, "arrive")
    assert q.pop()[1] == "arrive"
    assert q.pop()[1] == "complete"


def test_stable_within_same_time_and_rank():
    q = EventQueue()
    q.push(5, ARRIVE, "first")
    q.push(5, ARRIVE, "second")
    assert q.pop()[1] == "first"
    assert q.pop()[1] == "second"


def test_truthiness():
    q = EventQueue()
    assert not q
    q.push(1, ARRIVE, "x")
    assert q
    q.pop()
    assert not q
