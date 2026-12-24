"""The evaluation's own arithmetic. Its figures come from real sites and aren't tested here."""

from anupalan.evaluation import PARTS, Asked, Result, tally
from anupalan.judge import Judgement, Verdict

RIGHTS = "Write to privacy@example.com to correct or erase your data."


def labels(**answers: str) -> dict[str, dict[str, str]]:
    return {id.replace("_", "-"): {"answer": answer} for id, answer in ({"c1": "yes"} | answers).items()}


def asked(id: str, verdict: Verdict, *passages: str) -> Asked:
    return Asked(PARTS[id].question.text, list(passages), Judgement(reason="Because of the passages.", quote="", verdict=verdict))


def test_counts_a_finding_as_right_only_when_everything_it_names_is_missing():
    truth = labels(c3_withdraw="no", c3_rights="yes")
    assert tally([Result("c3", "finding", 1, missing=["c3-withdraw"])], truth)["c3"]["right findings"] == 1
    assert tally([Result("c3", "finding", 1, missing=["c3-withdraw", "c3-rights"])], truth)["c3"]["right findings"] == 0


def test_counts_a_gap_that_passed():
    count = tally([Result("c4", "passed", 1)], labels(c4="no"))["c4"]
    assert (count["gaps"], count["gaps passed"], count["right findings"]) == (1, 1, 0)


def test_leaves_out_what_a_person_could_not_tell():
    count = tally([Result("c4", "finding", 1, missing=["c4"])], labels(c4="unsure"))["c4"]
    assert (count["sites"], count["finding"], count["findings on can't tell"]) == (0, 0, 1)


def test_counts_a_missing_notice_once():
    counts = tally([Result("c1", "finding", 1), Result("c4", "review", 1)], labels(c1="no", c4="no"))
    assert (counts["c1"]["gaps"], counts["c4"]["gaps"]) == (1, 0)


def test_tells_a_passage_never_shown_from_one_misread():
    truth = labels(c3_withdraw="yes", c3_rights="yes")
    truth["c3-rights"]["quote"] = RIGHTS
    seen = Result("c3", "review", 1, asked=[asked("c3-rights", Verdict.unclear, f"Your choices\n{RIGHTS} Thank you.")])
    unseen = Result("c3", "review", 1, asked=[asked("c3-rights", Verdict.unclear, "We sell shoes.")])
    assert (tally([seen], truth)["c3"]["misread"], tally([seen], truth)["c3"]["not shown"]) == (1, 0)
    assert (tally([unseen], truth)["c3"]["misread"], tally([unseen], truth)["c3"]["not shown"]) == (0, 1)
