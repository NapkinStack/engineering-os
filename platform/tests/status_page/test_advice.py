"""The three rules, on invented values."""

from datetime import UTC, datetime, timedelta

from napkinstack.status_page.advice import judge
from napkinstack.status_page.model import Budget, Cause, Unread
from napkinstack.status_page.sources.forge import PullRequest
from napkinstack.status_page.sources.records import Records, Run

DAY = datetime(2024, 3, 1, tzinfo=UTC)
LATE = Unread("merged pull requests", "forge command timed out")
PERIOD = (DAY, DAY + timedelta(days=30))


def _run(pull, commit, hour, passed=True, ran=True, lines=10, base="base", budget=True, files=1):
    return Run(
        pull=pull,
        commit=commit,
        base=base,
        at=DAY + timedelta(hours=hour),
        ran=ran,
        passed=passed,
        budget=Budget(lines=lines, max_lines=400, files=files, max_files=15) if budget else None,
    )


def _merged(number, deliverables=(), day=1):
    at = DAY + timedelta(days=day)
    return PullRequest(number, None, False, deliverables, at, at)


def _verdicts(runs=(), merged=(), parents=None, unread=(), period=PERIOD):
    records = Records(None if runs is None else tuple(runs), parents or {}, unread)
    late = () if merged is not None else (LATE,)
    return {verdict.rule: verdict for verdict in judge(records, merged, late, period)}


def _repeats(runs, parents=None):
    return _verdicts(runs, parents=parents)["repeated-checks"].findings


def test_the_three_rules_answer_with_their_threshold():
    verdicts = _verdicts([_run(1, "a", hour) for hour in (1, 2, 3)])
    assert list(verdicts) == ["repeated-checks", "scattered-deliverable", "budget-out-of-step"]
    assert [verdict.threshold for verdict in verdicts.values()] == [3, 3, 5]
    assert [finding.pull for finding in verdicts["repeated-checks"].findings] == [1]


def test_two_runs_are_not_three_and_a_kept_one_is_not_a_run():
    assert _repeats([_run(1, "a", 1), _run(1, "a", 2), _run(1, "a", 3, ran=False)]) == ()


def test_the_same_commit_red_then_green_is_reported_whatever_the_number():
    [finding] = _repeats([_run(1, "a", 2), _run(1, "a", 1, passed=False)])
    assert finding.pull == 1
    assert finding.answers == (False, True)
    assert [(r.older, r.newer, r.cause, r.base_moved) for r in finding.repeats] == [
        ("a", "a", Cause.UNSTABLE, False)
    ]


def test_each_repeat_has_its_cause():
    parents = {
        "work": ("start",),
        "merge": ("work", "main1"),
        "more": ("merge",),
        "merge2": ("more", "main2"),
        "rewritten": ("main2",),
        "main2": ("main1",),
        "main1": ("start",),
    }
    runs = [
        _run(1, "work", 1),
        _run(1, "merge", 2, base="main1"),
        _run(1, "more", 3, passed=False),
        _run(1, "merge2", 4, base="main2"),
        _run(1, "rewritten", 5),
        _run(1, "vanished", 6),
        _run(1, "vanished", 7),
        _run(1, "vanished", 8),
    ]
    [finding] = _repeats(runs, parents)
    assert [r.cause for r in finding.repeats] == [
        Cause.UPDATE_ONLY,
        Cause.NEW_AFTER_GREEN,
        Cause.UPDATE_AFTER_RED,
        Cause.NOT_KNOWN,  # the older head is not behind the newer
        Cause.NOT_KNOWN,  # no such commit here
        Cause.SAME_ANSWER,
        Cause.SAME_ANSWER,
    ]
    assert finding.repeats[0].base_moved


def test_new_work_after_red():
    [finding] = _repeats([_run(1, "a", 1, passed=False), _run(1, "b", 2), _run(1, "b", 3)], {"b": ("a",)})
    assert finding.repeats[0].cause == Cause.NEW_AFTER_RED


def test_the_same_commit_red_again_gives_the_same_answer_and_green_then_red_is_unstable():
    runs = [_run(1, "a", 1, passed=False), _run(1, "a", 2, passed=False)]
    runs += [_run(1, "a", 3), _run(1, "a", 4, passed=False)]
    [finding] = _repeats(runs)
    assert [r.cause for r in finding.repeats] == [Cause.SAME_ANSWER, Cause.UNSTABLE, Cause.UNSTABLE]


def test_a_pull_request_belongs_to_the_period_of_its_last_check():
    runs = [_run(1, "a", hour) for hour in (-30, -20, 1)] + [_run(2, "b", hour) for hour in (-3, -2, -1)]
    assert [f.pull for f in _repeats(runs)] == [1]


def test_a_deliverable_in_three_merged_pull_requests_of_the_period():
    merged = [_merged(n, ("D1",)) for n in (3, 1, 2)] + [_merged(4, ("D2",)), _merged(5, ("D2",))]
    merged.append(_merged(6, ("D2",), day=40))
    [finding] = _verdicts(merged=merged)["scattered-deliverable"].findings
    assert (finding.deliverable, finding.pulls) == ("D1", (1, 2, 3))


def test_five_of_the_last_twenty_checked_above_the_budget_of_their_time():
    runs = [_run(n, f"c{n}", n, lines=500 if n <= 4 else 10) for n in range(1, 21)]
    assert _verdicts(runs)["budget-out-of-step"].findings == ()
    assert _verdicts(runs)["budget-out-of-step"].unread == ()
    runs.append(_run(21, "c21", 21, files=16))  # pushes pull 1 out: still four
    assert _verdicts(runs)["budget-out-of-step"].findings == ()
    runs.append(_run(5, "c5b", 22, lines=401))
    [finding] = _verdicts(runs)["budget-out-of-step"].findings
    assert finding.checked == 20
    assert [over.pull for over in finding.over] == [2, 3, 4, 21, 5]


def test_a_budget_not_read_is_neither_above_nor_checked():
    runs = [_run(n, f"c{n}", n, lines=500) for n in range(1, 6)] + [_run(6, "c6", 6, budget=False)]
    [finding] = _verdicts(runs)["budget-out-of-step"].findings
    assert finding.checked == 5
    said = _verdicts(runs)["budget-out-of-step"].unread
    assert said == (Unread("review budget", "missing from the records of 1 pull request"),)


def test_a_source_not_read_never_answers_nothing_found():
    why = Unread(what="check records", reason="none")
    verdicts = _verdicts(None, merged=None, unread=(why,))
    assert [verdict.findings for verdict in verdicts.values()] == [None, None, None]
    assert verdicts["repeated-checks"].unread == (why,)
    assert verdicts["scattered-deliverable"].unread == (LATE,)


def test_a_source_partly_read_is_said_beside_the_findings():
    why = Unread(what="check records", reason="1 record not wholly read")
    verdicts = _verdicts([_run(1, "a", 1)], unread=(why,))
    assert verdicts["budget-out-of-step"].findings == ()
    assert verdicts["budget-out-of-step"].unread == (why,)
    assert verdicts["scattered-deliverable"].unread == ()


def test_a_merge_of_other_work_is_new_work_and_of_a_base_not_here_is_not_known():
    parents = {"merge": ("work", "side"), "side": ("start",), "main1": ("start",), "start": ()}
    for base, cause in (
        ("main1", Cause.NEW_AFTER_GREEN),
        ("elsewhere", Cause.NOT_KNOWN),
        (None, Cause.NOT_KNOWN),
    ):
        [finding] = _repeats(
            [_run(1, "work", 1), _run(1, "merge", 2, base=base), _run(1, "merge", 3)], parents
        )
        assert finding.repeats[0].cause == cause


def test_the_same_commit_on_another_base_is_neither_unstable_nor_the_same_answer():
    runs = [_run(1, "a", 1, base="m1"), _run(1, "a", 2, base="m2"), _run(1, "a", 3, base="m3", passed=False)]
    [finding] = _repeats(runs)
    assert [r.cause for r in finding.repeats] == [Cause.NOT_KNOWN] * 2


def test_records_all_unreadable_never_answer_nothing_found():
    why = Unread("check records", "1 record of another version")
    verdicts = _verdicts([], unread=(why,))
    assert verdicts["repeated-checks"].findings is None
    assert verdicts["budget-out-of-step"].findings is None


def _unnamed(count):
    return Unread("check records", f"{count} record{' names' if count == 1 else 's name'} no pull request")


def test_checks_that_name_no_pull_request_and_could_change_the_answer_make_it_not_known():
    unnamed = [_run(None, f"c{hour}", hour, lines=500) for hour in range(1, 10)]
    for named in ([], [_run(1, "a", 11)]):
        verdicts = _verdicts([*unnamed, *named])
        for rule in ("repeated-checks", "budget-out-of-step"):
            assert (verdicts[rule].findings, verdicts[rule].unread) == (None, (_unnamed(9),))
    found = _verdicts([*unnamed, *(_run(1, "a", hour) for hour in (11, 12, 13))])["repeated-checks"]
    assert ([finding.pull for finding in found.findings], found.unread) == ([1], (_unnamed(9),))


def test_checks_that_name_no_pull_request_and_could_not_change_the_answer_are_said_alone():
    verdicts = _verdicts([_run(None, "a", 1, lines=500)])
    for rule in ("repeated-checks", "budget-out-of-step"):
        assert (verdicts[rule].findings, verdicts[rule].unread) == ((), (_unnamed(1),))
    within = _verdicts([_run(None, f"c{hour}", hour) for hour in range(1, 10)])["budget-out-of-step"]
    assert within.findings == ()
    kept = _verdicts([_run(None, "a", hour, ran=False) for hour in range(1, 10)])["repeated-checks"]
    assert (kept.findings, kept.unread) == ((), ())


def test_two_unnamed_answers_that_differ_on_one_commit_may_be_unstable():
    runs = [_run(None, "a", 1), _run(None, "a", 2, passed=False)]
    assert _verdicts(runs)["repeated-checks"].findings is None
    assert _verdicts([_run(1, "a", 1), runs[1]])["repeated-checks"].findings is None


def test_two_unnamed_answers_on_two_bases_are_not_unstable():
    for one, other in (("m1", "m2"), (None, None)):
        runs = [_run(None, "a", 1, base=one), _run(None, "a", 2, base=other, passed=False)]
        assert _verdicts(runs)["repeated-checks"].findings == ()


def test_a_commit_checked_before_and_after_its_pull_request_was_opened_counts_once():
    runs = [_run(pull, f"c{n}", n, lines=500) for n in (1, 2, 3) for pull in (None, n)]
    assert _verdicts(runs)["budget-out-of-step"].findings == ()


def test_an_unnamed_size_later_than_the_named_one_may_change_the_answer():
    named = [_run(n, f"c{n}", n) for n in range(1, 6)]
    later = [_run(None, f"c{n}", 10 + n, base="moved", lines=500) for n in range(1, 6)]
    assert _verdicts([*named, *later])["budget-out-of-step"].findings is None


def test_a_later_unnamed_check_of_a_pull_request_already_counted_adds_none():
    over = [_run(n, f"c{n}", n, lines=500) for n in (1, 2, 3)]
    again = [_run(None, f"c{n}", 10 + n, lines=500) for n in (1, 2, 3)]
    assert _verdicts([*over, *again])["budget-out-of-step"].findings == ()
    within = [_run(n, f"c{n}", n) for n in range(1, 6)]
    sizeless = [_run(None, f"c{n}", 10 + n, budget=False) for n in range(1, 6)]
    assert _verdicts([*within, *sizeless])["budget-out-of-step"].findings == ()


def test_unnamed_checks_out_of_the_period_or_the_last_twenty_are_not_said():
    verdict = _verdicts([_run(None, "a", -5), _run(None, "a", 24 * 40)])["repeated-checks"]
    assert (verdict.findings, verdict.unread) == ((), ())
    before = [_run(1, "b", hour) for hour in (-4, -3, -2)]
    assert _verdicts([*before, _run(None, "a", 1)])["repeated-checks"].findings == ()
    old = [_run(None, f"old{n}", n - 50, budget=False) for n in range(9)]
    verdict = _verdicts([*old, *(_run(n, f"c{n}", n) for n in range(1, 26))])["budget-out-of-step"]
    assert (verdict.findings, verdict.unread) == ((), ())


def test_budgets_not_read_that_could_change_the_answer_make_it_not_known():
    for over, missing, findings in ((4, 1, None), (0, 5, None), (0, 4, ()), (3, 1, ())):
        runs = [_run(n, f"c{n}", n, lines=500 if n <= over else 10, budget=n <= 20 - missing) for n in range(1, 21)]
        assert _verdicts(runs)["budget-out-of-step"].findings == findings, (over, missing)


def test_an_old_budget_not_read_is_no_part_of_the_last_twenty():
    runs = [_run(n, f"c{n}", n, budget=n > 10) for n in range(1, 31)]
    verdict = _verdicts(runs)["budget-out-of-step"]
    assert (verdict.findings, verdict.unread) == ((), ())


def test_no_budget_read_at_all_is_not_nothing_found():
    verdict = _verdicts([_run(n, f"c{n}", n, budget=False) for n in range(1, 21)])["budget-out-of-step"]
    assert verdict.findings is None
    assert verdict.unread == (Unread("review budget", "missing from the records of 20 pull requests"),)
