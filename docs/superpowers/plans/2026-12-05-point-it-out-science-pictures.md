# Point It Out: science pictures (batch 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add four generated science sets (periodic table, human body, compass rose, music) with about 110 questions, using batch 1's generator.

**Architecture:** One module per set in `point_it_out/tools/pictures/`, each exposing `pictures() -> list[Picture]`, a questions CSV per set, and an entry in `build.SETS`. The batch 1 tests (parse, fit, overlap, size, drift, loads in app) apply automatically to every new set.

**Tech Stack:** Python 3 standard library, pytest.

**Spec:** `docs/superpowers/specs/2026-12-05-point-it-out-more-pictures-design.md` (Batch 2 section)

## Global Constraints

- Everything in batch 1's Global Constraints (`2026-12-05-point-it-out-everyday-pictures.md`) still holds.
- Facts in explanations must be well established; leave out anything doubtful.
- Body questions that depend on left and right say whose left they mean.

## Review Focus

1. Periodic table positions: each element in the right group and period (the test checks a handful of anchors per row, plus the lanthanide/actinide rows).
2. Body: liver on the person's right (viewer's left), stomach and spleen on the person's left, heart left of centre on the person's left; appendix on the person's lower right. → test in Task 2.
3. Compass: 16 points in clockwise order at the right angles. → test in Task 3.
4. Music: lines and spaces in the right order from the bottom (treble E G B D F / F A C E; bass G B D F A / A C E G), middle C between the staves, and each bar adding up to four beats. → test in Task 4.

---

### Task 1: Periodic table
**Files:** `periodic_table.py`, `questions/periodic_table.csv`, `SETS` entry, test in `test_pictures.py`.
- [ ] Test `test_periodic_table_positions`: 118 spots `el_*`; symbols match `periodic_name/elements_dict.py`; H at column 1 row 1, He column 18 row 1, Fe column 8 row 4, Au column 11 row 6, La and Ac start the two lower rows, Lu column 3 row 6, Og column 18 row 7.
- [ ] Draw, ~30 questions (Category `Science`, Set `Periodic Table`), build, full suite green, render and look, commit.

### Task 2: Human body
**Files:** `human_body.py`, `questions/human_body.csv`, `SETS` entry, test.
- [ ] Test `test_body_sides`: as Review Focus 2, by spot centres; kidneys two boxes, lungs two boxes.
- [ ] Draw, ~28 questions (Category `Science`, Set `Human Body`), build, suite green, render, commit.

### Task 3: Compass rose
**Files:** `compass.py`, `questions/compass.csv`, `SETS` entry, test.
- [ ] Test `test_compass_points_go_clockwise`: 16 `dir_*` spots whose centres' bearings from the middle increase by 22.5° starting at N.
- [ ] Draw, ~26 questions (Category `Geography`, Set `Compass`), build, suite green, render, commit.

### Task 4: Music
**Files:** `music.py`, `questions/music.csv`, `SETS` entry, test.
- [ ] Test `test_staves_order` (line/space spots bottom to top) and `test_bars_add_up` (module exposes `BARS`, each summing to 4 beats).
- [ ] Draw both pictures, ~28 questions (Category `Music`, Set `Music`), build, suite green, render, commit.

### Task 5: README and finish
- [ ] README: list the new sets in "Starter pictures drawn by code". Full suite, play one question from each new set in the app, commit, push to `claude/point-it-out-batch-2`.
