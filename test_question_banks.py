"""Guard the question-bank CSVs against edits that would break the apps.

The trivia and multiple-choice apps key each question's "used" state on its
row number, so deleting, inserting or reordering rows silently gives other
questions the wrong state. To remove a question, blank its cells in place.
To add rows, append them at the end and update the row count below.
"""
import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import sync_shared  # noqa: E402

TRIVIA = ROOT / "trivia_flashcards" / "Questions & All That.csv"
MCQ = ROOT / "mcq_flashcards" / "MCQ Questions.csv"
SLIDING = ROOT / "sliding_rows_flashcards" / "Questions_And_Segues.csv"
KRYPTON = ROOT / "sliding_rows_flashcards" / "Krypton_Questions.csv"

# Expected row counts, header rows included. Rows may only be added at the
# end, and only together with a matching change here.
TRIVIA_ROWS = 511
MCQ_ROWS = 258

# The "Set A / Set B" marker rows in the trivia sheet (1-based row numbers).
TRIVIA_MARKER_ROWS = [2, 130, 258, 386]
MARKER_ROW = ["Set A", "", "USED", "Set B", "", "USED"]

USED_VALUES = {"TRUE", "FALSE"}


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


ROW_ADVICE = (
    "Questions are keyed on their row number: don't delete, insert or reorder "
    "rows. Blank a question's cells to remove it; to add questions, append rows "
    "at the end and update the expected count in test_question_banks.py."
)


# --- Trivia (open-answer) sheet -------------------------------------------

def test_trivia_row_count():
    assert len(read_rows(TRIVIA)) == TRIVIA_ROWS, ROW_ADVICE


def test_trivia_marker_rows_in_place():
    rows = read_rows(TRIVIA)
    markers = [i for i, r in enumerate(rows, 1) if r and r[0] == "Set A"]
    assert markers == TRIVIA_MARKER_ROWS, ROW_ADVICE
    for n in TRIVIA_MARKER_ROWS:
        assert rows[n - 1] == MARKER_ROW, f"row {n} is not a Set A/Set B marker row"


def test_trivia_rows_are_well_formed():
    problems = []
    for n, row in enumerate(read_rows(TRIVIA), 1):
        if n in TRIVIA_MARKER_ROWS:
            continue
        if len(row) != 6:
            problems.append(f"row {n}: {len(row)} columns, expected 6")
            continue
        for label, col in (("A", 0), ("B", 3)):
            q, a, used = (c.strip() for c in row[col:col + 3])
            if bool(q) != bool(a):
                problems.append(f"row {n} set {label}: question and answer must both be filled or both blank")
            elif q and used not in USED_VALUES:
                problems.append(f"row {n} set {label}: USED is {used!r}, expected TRUE or FALSE")
            elif not q and used not in ("", "FALSE"):
                # Empty slots are left blank or pre-filled with FALSE.
                problems.append(f"row {n} set {label}: blank question has USED {used!r}; clear it")
    assert not problems, "\n".join(problems)


# --- Multiple-choice sheet ------------------------------------------------

def test_mcq_row_count():
    assert len(read_rows(MCQ)) == MCQ_ROWS, ROW_ADVICE


def test_mcq_header():
    assert read_rows(MCQ)[0] == ["Question", "Correct Answer", "Wrong 1", "Wrong 2", "Wrong 3", "USED"]


def test_mcq_rows_are_well_formed():
    problems = []
    for n, row in enumerate(read_rows(MCQ)[1:], 2):
        if len(row) != 6:
            problems.append(f"row {n}: {len(row)} columns, expected 6")
            continue
        q = row[0].strip()
        options = [c.strip() for c in row[1:5]]
        used = row[5].strip()
        if not q:
            if any(options) or used:
                problems.append(f"row {n}: blank question but other cells are filled; blank the whole row")
            continue
        if not all(options):
            problems.append(f"row {n}: needs a correct answer and three wrong options")
        elif len({o.lower() for o in options}) < 4:
            problems.append(f"row {n}: options repeat (the correct answer may also be listed as wrong)")
        if used not in USED_VALUES:
            problems.append(f"row {n}: USED is {used!r}, expected TRUE or FALSE")
    assert not problems, "\n".join(problems)


# --- Sliding Rows sheet ---------------------------------------------------

def test_sliding_rows_chains_are_well_formed():
    with open(SLIDING, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == ["Chain_ID", "Order", "Question", "Answer", "USED"]
        rows = list(reader)
    problems = []
    chains = {}
    for n, row in enumerate(rows, 2):
        chain = row["Chain_ID"].strip()
        if not chain:
            problems.append(f"row {n}: missing Chain_ID")
            continue
        if not row["Order"].strip().isdigit():
            problems.append(f"row {n}: Order {row['Order']!r} is not a number")
            continue
        if not row["Question"].strip() or not row["Answer"].strip():
            problems.append(f"row {n}: needs a question and an answer")
        if row["USED"].strip() not in USED_VALUES:
            problems.append(f"row {n}: USED is {row['USED']!r}, expected TRUE or FALSE")
        chains.setdefault(chain, []).append(int(row["Order"]))
    for chain, orders in chains.items():
        # Used state is keyed on Chain_ID and Order, so each pair must be unique.
        if sorted(orders) != list(range(1, len(orders) + 1)):
            problems.append(f"{chain}: Order should run 1..{len(orders)} with no gaps or repeats, got {orders}")
    assert not problems, "\n".join(problems)


# --- Krypton round sheet --------------------------------------------------

def test_krypton_sets_are_well_formed_and_linked():
    """Every question must pick up the answer before it: Link is the text in the question,
    Link_From the word in that answer it sounds like (blank when it's the same text)."""
    with open(KRYPTON, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == ["Set_ID", "Order", "Question", "Answer", "Link", "Link_From"]
        rows = list(reader)
    problems = []
    sets = {}
    for n, row in enumerate(rows, 2):
        if not row["Question"].strip() or not row["Answer"].strip():
            problems.append(f"row {n}: needs a question and an answer")
        sets.setdefault(row["Set_ID"], []).append((n, row))
    for set_id, items in sets.items():
        if [r["Order"] for _, r in items] != [str(i) for i in range(1, 26)]:
            problems.append(f"{set_id}: Order should run 1..25")
        previous = None
        for n, row in items:
            link, source = row["Link"], row["Link_From"] or row["Link"]
            if previous is None:
                if link:
                    problems.append(f"row {n}: the first question has nothing to link to")
            elif not link or link.lower() not in row["Question"].lower():
                problems.append(f"row {n}: Link {link!r} is not in the question")
            elif source.lower() not in previous.lower():
                problems.append(f"row {n}: {source!r} is not in the last answer, {previous!r}")
            previous = row["Answer"]
    questions = [r["Question"] for r in rows]
    assert len(set(questions)) == len(questions), "a question appears twice"
    assert not problems, "\n".join(problems)


# --- Trivia Maze copies ---------------------------------------------------

@pytest.mark.parametrize("src,dest", sync_shared.BANK_COPIES, ids=lambda p: p.name)
def test_trivia_maze_bank_copies_match(src, dest):
    assert dest.read_bytes() == src.read_bytes(), (
        f"{dest.relative_to(ROOT)} is out of date; run python3 tools/sync_shared.py"
    )
