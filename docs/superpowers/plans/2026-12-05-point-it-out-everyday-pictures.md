# Point It Out: everyday-object pictures (batch 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add four generated, copyright-free picture sets (UK keyboard, phone/calculator keypads, formal dinner setting, back of a PC) with about 110 questions, built by scripts that record exact answer areas.

**Architecture:** A small package `point_it_out/tools/pictures/` draws each picture in Python and records named spots (boxes in percent). Per-set question CSVs name spots instead of coordinates. `build.py` writes the SVGs into `static/images/` and replaces the generated sets' rows in `Point It Out.csv`, leaving hand-written rows byte-identical; `--check` reports drift.

**Tech Stack:** Python 3 standard library only (`csv`, `xml.sax.saxutils`, `xml.etree` in tests), pytest. Flask app unchanged.

**Spec:** `docs/superpowers/specs/2026-12-05-point-it-out-more-pictures-design.md`

## Global Constraints

- Every picture is drawn from scratch by code; no downloaded images, brands, logos or manufacturer markings.
- UK conventions: UK ISO keyboard layout, British spelling, British formal place setting.
- Style: flat shapes, plain fills, strokes `#2c3e50`, no gradients; SVG text uses `font-family="sans-serif"`.
- Dinner setting and PC are unlabelled; keyboard and keypads show their legends.
- Target spots at least 4% of the picture wide (test floor: every box ≥ 2.5% in each dimension).
- About 25-30 questions per set; each has a short, correct explanation. When a fact is doubtful, leave it out.
- No new runtime dependencies; no changes to game, scoring, editor or CSV format.
- Existing rows of `Point It Out.csv` stay byte-identical; the file is written with `csv.writer(lineterminator='\n')` (verified to round-trip exactly).

## Review Focus

1. Legends containing `&`, `<`, `>`, `"` or `£` (keyboard keys) must be XML-escaped; every SVG must parse as XML. → test in Task 1.
2. A question's box must not also cover a neighbouring target (G's box swallowing H). Distinct spots of one picture must not overlap, except spots the picture lists in `containers`. → test in Task 1, applied per picture.
3. A typo in a Spot name must fail loudly with the questions file and line, not silently drop the question. → test in Task 1.
4. Running `build.py` twice, or with hand-written rows and other sets present, must leave unrelated rows untouched and produce no diff. → test in Task 1.
5. Multi-picture sets (Keypads): Spot names are looked up on the *correct* picture, so a spot that exists only on the other picture is an error. → test in Task 1.

---

### Task 1: Drawing helpers and the build pipeline

**Files:**
- Create: `point_it_out/tools/pictures/__init__.py` (empty)
- Create: `point_it_out/tools/pictures/svg.py`
- Create: `point_it_out/tools/pictures/build.py`
- Create: `point_it_out/test_pictures.py` (imports via `sys.path.insert(0, <point_it_out>/tools)`, as `test_pdf_to_questions.py` does)

**Interfaces:**
- Produces, in `svg.py`:
  - `class Canvas(width: int, height: int)` with `rect(x, y, w, h, **attrs)`, `circle(cx, cy, r, **attrs)`, `line(x1, y1, x2, y2, **attrs)`, `path(d, **attrs)`, `polygon(points, **attrs)`, `text(x, y, s, **attrs)` (escapes `s`; attrs with `_` become `-`, e.g. `font_size`), `spot(name, x, y, w, h)` (adds a box in canvas units; repeated names add more boxes), `picture(filename, containers=()) -> Picture`.
  - `Picture = namedtuple('Picture', 'filename svg spots containers')`; `spots: dict[str, list[tuple[float, float, float, float]]]` in percent, rounded to 2 dp; `svg` starts `<svg xmlns=... viewBox="0 0 W H" width="W" height="H">` and ends with `</svg>\n`.
- Produces, in `build.py`:
  - `SETS: list[tuple[str, str, Callable[[], list[Picture]]]]` — (set name, questions file name, picture function). Empty in this task; Tasks 2-5 add one entry each.
  - `area_text(boxes) -> str` — `"l, t, w, h"` joined by `"; "`, numbers formatted with `:g`.
  - `generated_rows(sets=SETS, questions_dir=QUESTIONS_DIR) -> tuple[dict[str, str], list[list[str]]]` — (filename → svg text, CSV rows in main-file column order `Category,Question,Pictures,Correct Picture,Answer Area,Explanation,Set`). Raises `ValueError` naming the questions file and line for an unknown spot.
  - `merge(existing: list[list[str]], generated: list[list[str]], owned: set[str]) -> list[list[str]]` — header kept; rows whose Set is in `owned` removed; generated rows appended at the end.
  - `main(argv=None) -> int` — writes files; `--check` writes nothing and returns 1 if any SVG or the CSV would change.
- Question CSV columns: `Category,Question,Pictures,Correct Picture,Spot,Explanation,Set`. `Pictures` may be blank after a set's first row (as today). `Spot` is blank for "which picture" questions, else one or more spot names joined by `;`; the boxes of all named spots are combined.

- [ ] **Step 1: Write failing tests** in `point_it_out/test_pictures.py`, using a throwaway picture function defined in the test:
  - `test_text_is_escaped`: `Canvas(10,10).text(1,1,'<&>"')` gives an SVG that `xml.etree.ElementTree.fromstring` parses and whose text is `<&>"`.
  - `test_spot_in_percent`: on `Canvas(200, 100)`, `spot('a', 20, 10, 40, 20)` → `spots['a'] == [(10.0, 10.0, 20.0, 20.0)]`; a second `spot('a', ...)` appends a box.
  - `test_unknown_spot_names_file_and_line`: a questions CSV in `tmp_path` with spot `nope` on its 2nd data row → `ValueError` whose message contains the file name and `line 3`.
  - `test_spot_looked_up_on_correct_picture`: two pictures, spot only on picture 1, question with `Correct Picture` 2 → `ValueError`.
  - `test_merge_keeps_other_rows`: existing `[header, A-row(set X), B-row(set Y), C-row(no set)]`, owned `{'Y'}`, generated `[G]` → `[header, A, C, G]`; merging again with the same input is unchanged.
  - `test_area_text`: `[(10.0, 20.5, 5.0, 5.0), (1.25, 2.0, 3.0, 4.0)]` → `'10, 20.5, 5, 5; 1.25, 2, 3, 4'`.
- [ ] **Step 2:** Run `python3 -m pytest point_it_out/test_pictures.py -q` from the repo root. Expected: FAIL (ImportError).
- [ ] **Step 3:** Implement `svg.py` and `build.py` per the Interfaces. `build.py` paths: `QUESTIONS_DIR = <here>/questions`, `IMAGE_DIR = point_it_out/static/images`, `CSV_PATH = point_it_out/Point It Out.csv`; read and write CSV with `newline=''`, `encoding='utf-8'`, `lineterminator='\n'`.
- [ ] **Step 4:** Add the repository-wide tests (they pass trivially while `SETS` is empty and start working as sets arrive):
  - `test_committed_files_match_build`: `build.main(['--check']) == 0`.
  - `test_every_svg_parses`: each generated SVG parses with ElementTree.
  - `test_boxes_fit_and_are_sensible`: every spot box lies within 0-100 (left+width ≤ 100.01 and top+height ≤ 100.01), each side ≥ 2.5, and area (w·h/100) ≤ 15 (% of the picture).
  - `test_spots_do_not_overlap`: for each picture, any two boxes of different spot names, neither in `containers`, intersect in less than 10% of the smaller box's area.
  - `test_generated_rows_load_in_app`: every generated row, as a dict, passes `point_it_out_app.parse_row(row, i, IMAGE_DIR, set_pictures)` (keeping `set_pictures` as `load_data` does).
  - `test_each_set_has_enough_questions`: each set in `SETS` has between 25 and 35 rows.
  - `test_existing_rows_untouched`: the rows of `Point It Out.csv` whose Set is not owned by `SETS` equal a frozen copy of today's 212 hand-written rows, saved in this task to `point_it_out/tools/pictures/testdata/original_rows.csv`.
- [ ] **Step 5:** Run `python3 -m pytest point_it_out -q`. Expected: all pass.
- [ ] **Step 6:** Commit: `Point It Out: picture generator and build script`.

### Task 2: UK keyboard (`Keyboard` set)

**Files:** Create `point_it_out/tools/pictures/keyboard.py`, `point_it_out/tools/pictures/questions/keyboard.csv`; modify `build.py` (`SETS` entry); generated `static/images/keyboard_uk.svg` and CSV rows.

**Interfaces:** Produces `keyboard.pictures() -> list[Picture]` (one picture, `keyboard_uk.svg`). Spot names: `key_<id>` where id is the lowercase letter or digit (`key_a`, `key_7`), `key_f1`…`key_f12`, and named keys `key_esc, key_backtick, key_minus, key_equals, key_backspace, key_tab, key_lbracket, key_rbracket, key_enter, key_caps, key_semicolon, key_quote, key_hash, key_lshift, key_backslash, key_comma, key_period, key_slash, key_rshift, key_lctrl, key_win, key_lalt, key_space, key_altgr, key_menu, key_rctrl, key_up, key_down, key_left, key_right`. Enter is L-shaped: two boxes.

- [ ] **Step 1:** Draw the UK ISO layout (function row, number row with `!` `"` `£` `$` `%` `^` `&` `*` `(` `)` as shifted legends top-left and the unshifted legend bottom-left on symbol keys, letters as single capitals, `#`/`~` key left of Enter's lower part, `\`/`|` key between left Shift and Z, `'`/`@` key, `¬`/`` ` `` key). No numeric keypad. Picture about 900×330 units so a letter key is ≥ 5% wide. Arrow keys in an inverted T at the right.
- [ ] **Step 2:** Write ~28 questions in `questions/keyboard.csv` (Category `Keyboards`, Set `Keyboard`): mix of plain pointing ("Press this with Shift to type @"), layout trivia (home-row bumps on F and J, the only top-row vowels, longest top-row word "typewriter"), UK-vs-US differences (`£` on 3, `"` on 2, `#` key), and shortcuts (Ctrl+Z undo → point to Z, F5 refresh, F1 help). Every explanation must be checkable.
- [ ] **Step 3:** Add to `SETS`, run `python3 point_it_out/tools/pictures/build.py`, then `python3 -m pytest point_it_out -q`. Expected: all pass.
- [ ] **Step 4:** Render the SVG to PNG with Playwright (deviceScaleFactor 1) and look at it; also open the generated answer boxes over it for 3 sample questions. Fix anything misaligned.
- [ ] **Step 5:** Commit: `Point It Out: UK keyboard picture and questions`.

### Task 3: Phone and calculator keypads (`Keypads` set)

**Files:** `keypads.py`, `questions/keypads.csv`, `SETS` entry; generated `keypad_phone.svg`, `keypad_calculator.svg`.

**Interfaces:** `keypads.pictures() -> list[Picture]` returning `[phone, calculator]` in that order (Correct Picture 1 = phone, 2 = calculator). Phone spots `key_0`…`key_9`, `key_star`, `key_hash`; phone keys show the letters (2 ABC … 7 PQRS, 9 WXYZ). Calculator spots `key_0`…`key_9`, `key_point`, `key_equals`, `key_plus`, `key_minus`, `key_times`, `key_divide`, `key_clear`, `key_percent`, plus `display` (listed in `containers` only if it overlaps nothing; normally not needed).

- [ ] **Step 1:** Draw both at the same size (about 300×440), generic, no brand.
- [ ] **Step 2:** ~26 questions (Category `Keypads`, Set `Keypads`): "which picture" questions (Spot blank: "On which keypad is 1 at the top left?"), and pointing on either ("Text the letter S: point to the key", "On the calculator, point to the key directly below 5"), and lateral ones (spell "CAB" on the phone: point to the only key you need — 2).
- [ ] **Step 3:** Add to `SETS`, build, run tests. Expected: all pass.
- [ ] **Step 4:** Render and look, as in Task 2.
- [ ] **Step 5:** Commit: `Point It Out: phone and calculator keypads`.

### Task 4: Formal dinner setting (`Dinner Table` set)

**Files:** `dinner.py`, `questions/dinner.csv`, `SETS` entry; generated `dinner_setting.svg`.

**Interfaces:** `dinner.pictures() -> list[Picture]`. Spots: `dinner_plate, napkin, fish_fork, dinner_fork, dinner_knife, fish_knife, soup_spoon, dessert_spoon, dessert_fork, side_plate, butter_knife, water_glass, red_wine_glass, white_wine_glass, champagne_glass`. `dinner_plate` may contain the napkin (napkin folded on the plate), so `containers=('dinner_plate',)`.

- [ ] **Step 1:** Draw a top-down British formal setting (about 800×520): left of plate outside-in fish fork, dinner fork; right outside-in soup spoon, fish knife, dinner knife, blades facing the plate; dessert spoon (handle right) above dessert fork (handle left) above the plate; side plate with butter knife top left; four glasses top right above the knives: water, red wine, white wine, champagne (champagne flute drawn narrow). No labels.
- [ ] **Step 2:** ~26 questions (Category `Etiquette`, Set `Dinner Table`): "start from the outside and work in", which to use for soup / fish / main / pudding, where the bread roll goes, which glass for which wine, the "BMW" rule (bread left, meal middle, water right), knife blades facing in. Explanations state the convention.
- [ ] **Step 3:** Add to `SETS`, build, run tests. Expected: all pass.
- [ ] **Step 4:** Render and look.
- [ ] **Step 5:** Commit: `Point It Out: formal dinner setting`.

### Task 5: Back of a PC (`Back of a PC` set)

**Files:** `pc_back.py`, `questions/pc_back.csv`, `SETS` entry; generated `pc_back.svg`.

**Interfaces:** `pc_back.pictures() -> list[Picture]`. Spots: `power_socket, power_switch, psu_fan, case_fan, ps2, usb_a` (several boxes), `usb_c, hdmi, displayport, vga, ethernet, audio_green, audio_pink, audio_blue, audio_orange, audio_black, audio_grey, gpu_hdmi, gpu_displayport, slot_covers`. The I/O shield and graphics card are drawn but not spots (questions about them point at a port).

- [ ] **Step 1:** Draw a tower seen from behind (about 420×800, portrait): power supply at top (IEC socket, rocker switch, fan grille), motherboard I/O panel below, case fan beside it, expansion slots with a graphics card (HDMI + 2 DisplayPort) and blank covers. Ports drawn in their recognisable shapes and standard colours (PS/2 purple-green, audio colours, VGA blue). No text or logos.
- [ ] **Step 2:** ~26 questions (Category `Computers`, Set `Back of a PC`): where to plug a wired internet cable, which audio jack for headphones (green) / microphone (pink) / line in (blue), which is the oldest monitor connector (VGA), why plug the monitor into the graphics card not the motherboard, which port is reversible (USB-C), which fan pulls air out, where the kettle-lead goes. Explanations factual.
- [ ] **Step 3:** Add to `SETS`, build, run tests. Expected: all pass.
- [ ] **Step 4:** Render and look.
- [ ] **Step 5:** Commit: `Point It Out: back of a PC`.

### Task 6: Documentation and final check

**Files:** modify `point_it_out/README.md`.

- [ ] **Step 1:** In README "Adding questions", add a short section "Starter pictures drawn by code": what `tools/pictures/` is, the Spot column, and the commands `python3 tools/pictures/build.py` and `python3 tools/pictures/build.py --check`; note that hand-written rows are left alone.
- [ ] **Step 2:** Run the whole suite from the repo root: `python3 -m pytest point_it_out test_no_external_assets.py -q`. Expected: all pass. Start the app, play one question from each new set in Playwright, screenshot.
- [ ] **Step 3:** Commit: `Point It Out: document the picture generator`; push.
