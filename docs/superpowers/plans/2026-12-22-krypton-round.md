# Krypton Round Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a timed, answer-links-to-next-question round to Sliding Rows.

**Architecture:** `krypton.py` holds the question bank and the round's rules. `SlidingRowsGame`
gains a mode and delegates to it, so the existing rooms serve phone, TV and stand-alone board.
One ES5 renderer draws the round on both the TV and the board.

**Tech Stack:** Flask, SQLite, vanilla JS (ES5 on TV pages), pytest.

**Spec:** `docs/superpowers/specs/2026-12-22-krypton-round-design.md`

## Global Constraints

- No inline scripts or styles; no external assets.
- TV files pass `npm run check:tv` (Chrome 53): no grid, no flex gap, ES5, XMLHttpRequest.
- Existing Sliding Rows tests pass unchanged.

## Review Focus

- Double tap on Right: a mark carries its question index; a stale one changes nothing.
- Marking after time is up: counts once, then the round ends.
- Undoing the mark that ended a round: the round reopens with the clock as it was.
- Every set used: Start is refused with a message, and reset brings them back.
- Board page reloaded mid-round: the round carries on.

### Task 1: Question bank
**Files:** Create `sliding_rows_flashcards/Krypton_Questions.csv`; modify `test_question_banks.py`, `.github/scripts/fact_check_questions.py`.
Columns: `Set_ID,Order,Question,Answer,Link,Link_From`. `Link` is the text in the question that
picks up the last answer; `Link_From` is filled only for soundalikes (the word in that answer).
- [ ] Test: 25 rows a set, orders 1..25, Link in Question, and Link (or Link_From) in the previous answer
- [ ] Write 8 sets; verify facts; tests pass; commit

### Task 2: Rules
**Files:** Create `krypton.py`, `test_krypton.py`; modify `sliding_rows_flashcards_app.py`.
**Produces:** `KryptonBank(csv_file, connect)` with `sets()`, `stats()`, `take()`, `reset()`;
`KryptonRound(bank, now)` with `new_state()`, `view(state, host)`, `act(state, action, data)`.
Actions: `mode`, `k_start {seconds}`, `k_mark {index, right}`, `k_undo`, `k_pause`, `k_resume`, `k_end`, `k_new`, `k_reset`.
- [ ] Tests for scoring, answer secrecy, and each Review Focus line; implement; commit

### Task 3: Screens
**Files:** Create `static/js/krypton-view.js`, `static/js/krypton-board.js`, `static/css/krypton.css`, `templates/krypton.html`; modify `remote-tv.js`, `host-app.js`, `host.html`, `host.css`, `index.html`, `check-tv.sh`, `test_tv_compat.py`.
- [ ] Play a round in a browser with phone + TV, and board alone; commit

### Task 4: Docs
- [ ] `README.md`, the app's README, the portal description; full test suite; commit
