#!/usr/bin/env python3
"""Check that every quiz question has a second, non-Wikipedia source on record.

Free and offline: it reads question_checks/sources.csv, it doesn't look
anything up. The rule itself is in CLAUDE.md.

    python tools/question_checks.py               list questions needing a check
    python tools/question_checks.py --backlog 20  the next 20 older questions to check
"""
import csv
import datetime
import hashlib
import importlib.util
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "question_checks" / "sources.csv"
BEFORE_RULE = ROOT / "question_checks" / "before_rule.csv"
COLUMNS = ["question", "answer", "first_source", "second_source", "checked"]

# Wikipedia, its sister projects, and sites that republish its text.
WIKIPEDIA_LIKE = (
    "wikipedia", "wikiwand", "wikidata", "wikimedia", "wikiquote", "wiki2.",
    "kiddle", "grokipedia", "dbpedia", "infogalactic", "alchetron", "en-academic",
)


def load_questions():
    """The questions in the four banks, read by the six-monthly fact-check script."""
    path = ROOT / ".github" / "scripts" / "fact_check_questions.py"
    spec = importlib.util.spec_from_file_location("fact_check_questions", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.load_questions()


def fingerprint(question, answer):
    """Changes if either the question or the answer is edited."""
    return hashlib.sha256(f"{question}\n{answer}".encode("utf-8")).hexdigest()[:16]


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def site(url):
    parts = urlparse(url.strip())
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or "." not in host:
        return ""
    return host[4:] if host.startswith("www.") else host


def source_problems(row):
    problems = []
    first, second = site(row["first_source"]), site(row["second_source"])
    if not first or not second:
        problems.append("needs two full web links")
    elif first == second:
        problems.append("both links are to the same site")
    if any(name in second for name in WIKIPEDIA_LIKE):
        problems.append("the second source is Wikipedia or a copy of it")
    try:
        datetime.date.fromisoformat(row["checked"])
    except ValueError:
        problems.append("the checked date must look like 2026-12-31")
    return problems


def find_problems(items, sources, before_rule):
    """(what is wrong, the older questions still waiting for a second source)."""
    problems, recorded = [], set()
    current = {fingerprint(i["question"], i["answer"]) for i in items}
    for row in sources:
        key = fingerprint(row["question"], row["answer"])
        recorded.add(key)
        problems += [f"sources.csv, {row['question']!r}: {p}" for p in source_problems(row)]
        if key not in current:
            problems.append(f"sources.csv, {row['question']!r}: no bank has this question and answer")
    old = {row["fingerprint"] for row in before_rule}
    backlog = []
    for item in items:
        key = fingerprint(item["question"], item["answer"])
        if key in recorded:
            continue
        if key in old:
            backlog.append(item)
        else:
            problems.append(
                f"{item['id']}, {item['question']!r}: new or changed, with no second source in sources.csv"
            )
    return problems, backlog


def main(argv):
    problems, backlog = find_problems(load_questions(), read_csv(SOURCES), read_csv(BEFORE_RULE))
    if len(argv) == 2 and argv[0] == "--backlog" and argv[1].isdigit():
        notes = {row["fingerprint"]: row["note"] for row in read_csv(BEFORE_RULE)}
        # Questions never checked at all come before those checked without a record.
        backlog.sort(key=lambda i: notes[fingerprint(i["question"], i["answer"])] != "")
        for item in backlog[:int(argv[1])]:
            print(f"{item['id']}: {item['question']} => {item['answer']}")
        return 0
    if argv:
        print(__doc__)
        return 2
    for problem in problems:
        print(problem)
    print(f"{len(problems)} problems. {len(backlog)} older questions have no second source on record yet.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
