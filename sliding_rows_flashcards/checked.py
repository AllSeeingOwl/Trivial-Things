"""Ask double-checked questions first.

checked_questions.csv is a copy of question_checks/sources.csv: every question whose answer has
been confirmed by two websites. Both files are copied into each app by tools/sync_shared.py.
"""
import csv
import os

CHECKED_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'checked_questions.csv')


def _load(path):
    if not os.path.exists(path):
        return set()
    with open(path, newline='', encoding='utf-8') as f:
        return {(row['question'], row['answer']) for row in csv.DictReader(f)}


CHECKED = _load(CHECKED_FILE)


def checked_first(pool, seen=(), key='id', questions=lambda item: [item]):
    """The part of the pool to pick from: the checked items, or the whole pool if there are none.

    An item holding several questions counts only if all of them are checked. Items in `seen`
    lose their priority but stay in the pool, so skipping never gets stuck on the last few.
    """
    first = [item for item in pool if item[key] not in seen and all(
        (q.get('question'), q.get('answer')) in CHECKED for q in questions(item))]
    return first or pool
