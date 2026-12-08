"""Question banks for Trivia Maze.

The CSVs' USED columns are never read: "used" is tracked per game, in memory.
"""
import csv
from pathlib import Path

BANK_FILES = {'mcq': 'mcq.csv', 'open': 'open.csv'}
BANK_LABELS = {'mcq': 'Multiple choice', 'open': 'Open answer'}


def _rows(path):
    with open(path, 'r', encoding='utf-8', newline='') as f:
        return [[cell.strip() for cell in row] for row in csv.reader(f)]


def load_mcq(path):
    questions = []
    for idx, row in enumerate(_rows(path)):
        if idx == 0:  # header
            continue
        row = row + [''] * (5 - len(row))
        question, answer = row[0], row[1]
        if not question or not answer:
            continue
        wrongs = [w for w in row[2:5] if w]
        questions.append({'id': f'mcq:{idx}', 'question': question,
                          'answer': answer, 'choices': [answer, *wrongs]})
    return questions


def load_open(path):
    questions = []
    for idx, row in enumerate(_rows(path)):
        row = row + [''] * (6 - len(row))
        for label, col in (('A', 0), ('B', 3)):
            question, answer = row[col], row[col + 1]
            if not question or not answer or question in ('Set A', 'Set B'):
                continue
            questions.append({'id': f'open:{idx}_{label}', 'question': question, 'answer': answer})
    return questions


_LOADERS = {'mcq': load_mcq, 'open': load_open}


def load_banks(directory):
    directory = Path(directory)
    banks = {}
    for bank, filename in BANK_FILES.items():
        path = directory / filename
        banks[bank] = _LOADERS[bank](path) if path.exists() else []
    return banks


def questions_needed(minutes):
    """Two questions per minute of play."""
    return 2 * minutes
