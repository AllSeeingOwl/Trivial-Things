# Point It Out: sport pictures (batch 3) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add six generated sport sets (cricket, football, tennis, snooker, darts, golf) with about 160 questions.

**Architecture:** As batch 2: one module, one questions CSV and one `build.SETS` entry per set; the shared tests cover every new picture automatically.

**Tech Stack:** Python 3 standard library, pytest.

**Spec:** `docs/superpowers/specs/2026-12-05-point-it-out-more-pictures-design.md` (Batch 3 section)

## Global Constraints

- Batch 1's Global Constraints still hold. No real venue, club, sponsor or brand.
- Each set has 25-35 questions with checkable explanations.

## Review Focus

1. Cricket off side and leg side the right way round for a right-handed batter (off side is the batter's right as they face the bowler). → test in Task 1.
2. Dartboard number order clockwise from 20. → test in Task 5.
3. Snooker colours: green, brown, yellow along the D, left to right as seen from the baulk end; blue in the middle, pink between blue and the top cushion, black near the top cushion. → test in Task 4.
4. Tennis service boxes named from the near player's point of view; the deuce court is each player's right-hand side. → test in Task 3.
5. Football markings in scale: penalty spot 11 m out, centre circle radius 9.15 m. → test in Task 2.

---

### Task 1: Cricket — `cricket.py`, `questions/cricket.csv`; test `test_cricket_sides` (off-side positions have x > batter's x, leg-side positions x < batter's x; deep positions further from the batter than their close counterparts).
### Task 2: Football — `football.py`, `questions/football.csv`; test `test_football_scale` (penalty spot and centre circle distances from the module's metres-to-pixels scale).
### Task 3: Tennis — `tennis.py`, `questions/tennis.csv`; test `test_tennis_boxes` (near player's deuce box on the picture's right in the near half; far player's deuce box on the picture's left in the far half).
### Task 4: Snooker — `snooker.py`, `questions/snooker.csv`; test `test_snooker_spots` (as Review Focus 3, plus 15 reds).
### Task 5: Darts — `darts.py`, `questions/darts.csv`; test `test_dartboard_order` (number spots run clockwise in the standard order).
### Task 6: Golf — `golf.py`, `questions/golf.csv`; test `test_golf_layout` (tee and green at opposite ends, flag inside the green, greenside bunker next to the green).
### Task 7: README list, play one question from each set in the app, push to `claude/point-it-out-batch-3`.

Each task: write the test, see it fail, draw, write the questions, add to `SETS`, build, run the full suite, render and look, commit.
