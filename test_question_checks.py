"""Every new or changed quiz question needs a second, non-Wikipedia source."""
import importlib.util
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import question_checks as qc  # noqa: E402

ITEM = {"id": "krypton row 2", "question": "Capital of France?", "answer": "Paris"}
GOOD = {
    "question": "Capital of France?", "answer": "Paris", "checked": "2026-12-22",
    "first_source": "https://en.wikipedia.org/wiki/Paris",
    "second_source": "https://www.britannica.com/place/Paris",
}
OLD = [{"fingerprint": qc.fingerprint("Capital of France?", "Paris"), "note": ""}]


def test_the_banks_follow_the_rule():
    problems, _ = qc.find_problems(qc.load_questions(), qc.read_csv(qc.SOURCES), qc.read_csv(qc.BEFORE_RULE))
    assert not problems, "See CLAUDE.md, 'check every answer twice':\n" + "\n".join(problems)


def test_new_question_without_a_source_is_reported():
    problems, _ = qc.find_problems([ITEM], [], [])
    assert len(problems) == 1 and "no second source" in problems[0]


def test_recorded_question_passes():
    assert qc.find_problems([ITEM], [GOOD], []) == ([], [])


def test_older_question_waits_in_the_backlog_until_edited():
    assert qc.find_problems([ITEM], [], OLD) == ([], [ITEM])
    for change in ({"question": "What is the capital of France?"}, {"answer": "Lyon"}):
        assert len(qc.find_problems([{**ITEM, **change}], [], OLD)[0]) == 1


@pytest.mark.parametrize("change, expected", [
    ({"second_source": "https://en.wikipedia.org/wiki/France"}, "Wikipedia"),
    ({"second_source": "https://www.wikiwand.com/en/Paris"}, "Wikipedia"),
    ({"first_source": "https://britannica.com/a"}, "same site"),
    ({"second_source": "Britannica"}, "two full web links"),
    ({"second_source": ""}, "two full web links"),
    ({"checked": "last week"}, "date"),
    ({"answer": "Lyon"}, "no bank has this"),
])
def test_bad_records_are_reported(change, expected):
    problems, _ = qc.find_problems([ITEM], [{**GOOD, **change}], OLD)
    assert any(expected in p for p in problems)


def test_fact_check_is_given_the_recorded_links():
    spec = importlib.util.spec_from_file_location(
        "fact_check_questions", qc.ROOT / ".github" / "scripts" / "fact_check_questions.py"
    )
    fact_check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fact_check)
    known, unknown = fact_check.add_sources([dict(ITEM), {**ITEM, "answer": "Lyon"}], [GOOD])
    assert known["sources"] == [GOOD["first_source"], GOOD["second_source"]]
    assert known["checked"] == GOOD["checked"]
    assert "sources" not in unknown
