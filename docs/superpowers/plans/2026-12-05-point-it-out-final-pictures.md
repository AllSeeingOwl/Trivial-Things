# Point It Out: rugby, basketball, baseball, chess (batch 4) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the last four generated sets (rugby, basketball, baseball, chess), about 100 questions.

**Architecture:** As batches 2 and 3.

**Tech Stack:** Python 3 standard library, pytest.

**Spec:** `docs/superpowers/specs/2026-12-05-point-it-out-more-pictures-design.md` (Batch 4 section)

## Global Constraints

- Batch 1's Global Constraints still hold. 25-35 checkable questions per set.

## Review Focus

1. Chessboard orientation: a1 bottom-left and dark, h1 light, white queen on d1, kings on the e-file. → test in Task 4.
2. Baseball: bases anticlockwise from home (first on the right), mound between home and second, fielders off their bases. → test in Task 3.
3. Rugby and basketball line distances to scale. → tests in Tasks 1 and 2.

---

### Task 1: Rugby — `rugby.py`, `questions/rugby.csv`; test `test_rugby_scale` (22 m and 10 m lines and halfway at the right distances from the try lines).
### Task 2: Basketball — `basketball.py`, `questions/basketball.csv`; test `test_basketball_scale` (free-throw line 5.8 m from the baseline, three-point arc top 6.75 m beyond the basket).
### Task 3: Baseball — `baseball.py`, `questions/baseball.csv`; test `test_baseball_diamond`.
### Task 4: Chess — `chess.py`, `questions/chess.csv`; test `test_chessboard_start`.
### Task 5: README list, play one question from each set in the app, push to `claude/point-it-out-batch-4`.

Each task: test first, see it fail, draw, questions, add to `SETS`, build, full suite, render and look, commit.
