import page_builders as build
import pytest

from napkinstack.status_page.model import LotState, MergeStep, State
from napkinstack.status_page.state import Facts, count, deliverable_state, depths, lot_states, merge_order


def deliverable(ident, state, pull_request=None):
    return build.deliverable(ident, state, module="widgets", pull_request=pull_request)


def lot(ident, deliverables, after=()):
    return build.lot(ident, deliverables, after, name=f"Lot {ident}")


def states_of(*states):
    """Deliverables D1, D2... in the given states."""
    return [deliverable(f"D{n}", state) for n, state in enumerate(states, 1)]


def one_lot(*states):
    deliverables = states_of(*states)
    return lot_states(deliverables, [lot("L1", [d.id for d in deliverables])])["L1"]


def facts(verdict=None, delivered=False, open_pr=False, held=False):
    return Facts(None if verdict is None else State(verdict), delivered, open_pr, held)


@pytest.mark.parametrize(
    ("known", "state"),
    [
        (facts(), "free"),
        (facts(held=True), "progress"),
        (facts(open_pr=True, held=True), "review"),
        (facts(delivered=True, open_pr=True, held=True), "done"),
        (facts("accepted", delivered=True), "accepted"),
        (facts("deferred", held=True), "deferred"),
        (facts("dropped", delivered=True), "dropped"),
    ],
)
def test_each_deliverable_state(known, state):
    assert deliverable_state(known) == State(state)


@pytest.mark.parametrize(
    "known",
    [
        facts(delivered=None),
        facts(delivered=None, open_pr=True),
        facts(held=None),
        facts(open_pr=None, held=None),
    ],
)
def test_an_unread_fact_gives_unknown_never_free(known):
    assert deliverable_state(known) == State.UNKNOWN


@pytest.mark.parametrize(
    ("known", "state"),
    [
        (facts("accepted", delivered=None, open_pr=None, held=None), "accepted"),
        (facts(delivered=True, open_pr=None, held=None), "done"),
        (facts(open_pr=True, held=None), "review"),
    ],
)
def test_an_unread_fact_that_could_not_change_the_state_is_ignored(known, state):
    assert deliverable_state(known) == State(state)


@pytest.mark.parametrize(("held", "state"), [(True, "progress"), (False, "free")])
def test_with_no_forge_the_hold_decides(held, state):
    assert deliverable_state(facts(open_pr=None, held=held)) == State(state)


@pytest.mark.parametrize(
    ("states", "state"),
    [
        (("accepted", "accepted"), "accepted"),
        (("accepted", "done"), "done"),
        (("review", "done"), "review"),
        (("review", "accepted"), "review"),
        (("done", "free"), "progress"),
        (("progress", "free"), "progress"),
        (("review", "progress"), "progress"),
        (("free", "free"), "free"),
        (("unknown", "done"), "unknown"),
        (("unknown", "free"), "unknown"),
    ],
)
def test_each_lot_state(states, state):
    assert one_lot(*states) == LotState(State(state), (), False)


@pytest.mark.parametrize(
    ("states", "state"),
    [
        (("done", "deferred"), "done"),
        (("accepted", "dropped"), "accepted"),
        (("free", "deferred"), "free"),
    ],
)
def test_a_deferred_or_dropped_deliverable_does_not_hold_its_lot_back(states, state):
    assert one_lot(*states).state == State(state)


@pytest.mark.parametrize(
    ("states", "state"),
    [
        (("deferred", "deferred"), "deferred"),
        (("deferred", "dropped"), "deferred"),
        (("dropped", "dropped"), "dropped"),
    ],
)
def test_a_lot_all_deferred_or_dropped_is_shown_as_such_and_holds_nothing_back(states, state):
    deliverables = states_of(*states, "free")
    found = lot_states(deliverables, [lot("L1", ["D1", "D2"]), lot("L2", ["D3"], ["L1"])])
    assert found["L1"] == LotState(State(state), (), False)
    assert found["L2"] == LotState(State.FREE, (), False)


def two_lots(first, second):
    """L2 comes after L1, each of one deliverable."""
    return lot_states(states_of(first, second), [lot("L1", ["D1"]), lot("L2", ["D2"], ["L1"])])["L2"]


@pytest.mark.parametrize("first", ["free", "progress", "review"])
def test_a_lot_waits_for_the_one_before_until_it_is_wholly_delivered(first):
    assert two_lots(first, "free") == LotState(State.WAITING, ("L1",), False)


@pytest.mark.parametrize("first", ["done", "accepted"])
def test_a_lot_after_a_delivered_one_does_not_wait(first):
    assert two_lots(first, "free") == LotState(State.FREE, (), False)


def test_a_lot_started_while_it_waits_is_early():
    assert two_lots("progress", "progress") == LotState(State.WAITING, ("L1",), True)


def test_an_early_lot_all_in_review_is_shown_in_review():
    assert two_lots("progress", "review") == LotState(State.REVIEW, ("L1",), True)


def test_a_delivered_lot_waits_for_nothing_and_is_not_early():
    assert two_lots("free", "done") == LotState(State.DONE, (), False)


@pytest.mark.parametrize("second", ["free", "progress"])
def test_after_an_unknown_lot_a_lot_is_unknown(second):
    assert two_lots("unknown", second) == LotState(State.UNKNOWN, (), False)


def test_after_an_unknown_lot_a_delivered_lot_stays_delivered():
    assert two_lots("unknown", "done") == LotState(State.DONE, (), False)


def test_a_lot_known_to_be_waiting_waits_whatever_else_is_unknown():
    deliverables = states_of("free", "unknown", "free")
    lots = [lot("L1", ["D1"]), lot("L2", ["D2"]), lot("L3", ["D3"], ["L1", "L2"])]
    assert lot_states(deliverables, lots)["L3"] == LotState(State.WAITING, ("L1",), False)


def test_no_lots():
    deliverables = [deliverable("D1", "review", 7), deliverable("D2", "free")]
    assert lot_states(deliverables, []) == {}
    assert depths([]) == {}
    assert merge_order(deliverables, []) == (MergeStep(7, None, ("D1",)),)


def test_counts_name_every_state():
    found = count(states_of("done", "done", "deferred", "unknown"))
    assert found == {state: 0 for state in State} | {State.DONE: 2, State.DEFERRED: 1, State.UNKNOWN: 1}


def test_depth_is_the_longest_path_in_the_graph_of_after():
    lots = [lot("L4", [], ["L1", "L3"]), lot("L1", []), lot("L2", [], ["L1"]), lot("L3", [], ["L2"])]
    assert depths(lots) == {"L1": 0, "L2": 1, "L3": 2, "L4": 3}


@pytest.mark.parametrize(
    ("lots", "named"),
    [
        ([lot("L1", ["D1"], ["L2"]), lot("L2", ["D1"], ["L1"])], ("L1", "L2")),
        ([lot("L1", ["D1"], ["L1"])], ("L1",)),
        ([lot("L1", ["D1"], ["L9"])], ("L1", "L9")),
        ([lot("L1", ["D9"])], ("L1", "D9")),
        ([lot("L1", [])], ("L1",)),
        ([lot("L1", ["D1"]), lot("L1", ["D1"])], ("L1",)),
    ],
)
def test_wrong_lots_raise_an_error_that_names_them(lots, named):
    deliverables = states_of("free")
    for function in (lot_states, merge_order):
        with pytest.raises(ValueError) as raised:
            function(deliverables, lots)
        assert all(name in str(raised.value) for name in named)


def test_merge_order_is_open_pull_requests_then_the_lots_still_to_come():
    deliverables = [
        deliverable("D1", "review", 30),
        deliverable("D2", "review", 12),
        deliverable("D3", "review", 30),
        deliverable("D4", "free"),
        deliverable("D5", "done", 3),
        deliverable("D6", "deferred"),
    ]
    lots = [
        lot("last", ["D4"], ["first"]),
        lot("first", ["D1", "D3"]),
        lot("second", ["D2"], ["first"]),
        lot("merged", ["D5"]),
        lot("apart", ["D6"]),
    ]
    assert merge_order(deliverables, lots) == (
        MergeStep(30, None, ("D1", "D3")),
        MergeStep(12, None, ("D2",)),
        MergeStep(None, "last", ("D4",)),
    )


def test_review_without_a_pull_request_number_raises():
    with pytest.raises(ValueError) as raised:
        merge_order([deliverable("D1", "review", None)], [])
    assert str(raised.value) == "D1 is in review without a pull request number"


def test_review_without_a_pull_request_number_raises_even_with_a_numbered_one():
    with pytest.raises(ValueError) as raised:
        merge_order([deliverable("D1", "review", None), deliverable("D2", "review", 12)], [])
    assert str(raised.value) == "D1 is in review without a pull request number"


def test_merge_order_keeps_a_lot_partly_in_review_and_names_what_is_left():
    deliverables = [
        deliverable("D1", "review", 5),
        deliverable("D2", "progress"),
        deliverable("D3", "dropped"),
    ]
    assert merge_order(deliverables, [lot("L1", ["D1", "D2", "D3"])]) == (
        MergeStep(5, None, ("D1",)),
        MergeStep(None, "L1", ("D2",)),
    )


def test_merge_order_keeps_an_unknown_deliverable_in_what_is_left():
    deliverables = states_of("done", "unknown")
    assert merge_order(deliverables, [lot("L1", ["D1", "D2"])]) == (MergeStep(None, "L1", ("D2",)),)


def test_a_pull_request_over_two_lots_goes_at_the_depth_of_the_later_one():
    deliverables = [
        deliverable("D1", "review", 5),
        deliverable("D2", "review", 9),
        deliverable("D3", "review", 5),
    ]
    lots = [lot("L2", ["D3"], ["L1"]), lot("L1", ["D1", "D2"])]
    assert merge_order(deliverables, lots) == (
        MergeStep(9, None, ("D2",)),
        MergeStep(5, None, ("D1", "D3")),
    )
