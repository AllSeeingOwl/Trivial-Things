# Point It Out: memorise the labels first (design)

## Why

On pictures with text on them (the periodic table, keyboard, keypads, dartboard, chessboard,
compass and clock), the labels give the answer away: "Point to iron" only means finding "Fe".
Instead, the player should see the labelled picture for a few seconds, then answer from memory
on the same picture without its labels.

## What the player sees (decided)

1. **Memorise.** The labelled pictures are shown with "Memorise the picture…" and a countdown.
   The question is **not** shown yet. A pin can't be placed.
2. **Answer.** When the countdown ends, every labelled picture is replaced by its blank copy
   and the question appears. Play carries on as now.
3. **Reveal.** When the answer is shown (after locking in, or when the timer runs out), the
   labelled pictures come back, with the answer areas drawn on them as usual.

- How long: **5 seconds** for simple pictures (compass, clock, both keypads, dartboard,
  chessboard), **10 seconds** for busy ones (keyboard, periodic table).
- Before **every** question, including each question in a set played back to back, so later
  questions in a set are no harder than the first.
- A **Show me now** button ends the countdown early. (My proposal; not objected to.)
- In a quiz night, the question timer starts when the question appears, not during memorising.
  (My proposal.)
- Everything on a picture hides, symbols and atomic numbers alike. (My proposal.)
- The music bar keeps its 4/4: the time signature is the thing being pointed at.
  The cricket field's "Right-handed batter" note stays too: it explains the picture.

## Approaches

1. **A blank copy of each picture plus a Memorise column (chosen).** The picture scripts save
   an unlabelled copy alongside each labelled picture. A new Memorise column gives the seconds.
   The game swaps the image files. It works for any picture format, so people can do it with
   their own private pictures too. The cost is extra files and one more column.
2. Inline the SVG into the page and hide its labels with CSS. No extra files, smooth fade, but
   SVG only, and it puts picture files' markup straight into the page, which is risky for
   private pictures (SVGs can carry scripts).
3. Labels that fade themselves with an animation inside the SVG. Ruled out: the game can't
   control the timing, so no Show me now and no labels at the reveal.

## Design

### Blank copies

- A blank copy sits next to the picture, named `<stem>.blank.<ext>`:
  `periodic_table.svg` → `periodic_table.blank.svg`. Any image format works.
- **Generated pictures:** `svg.Canvas` gets a way to mark drawing as a label (for example a
  `label=True` keyword on `text`, or a `labels()` context). `Canvas.picture()` returns the
  blank SVG as well; `build.py` writes both files and `--check` covers both.
  Modules to mark: `periodic_table`, `keyboard`, `keypads` (both pictures; the phone's
  letters too), `darts`, `chess`, `compass`.
- **clock.svg** is hand-made: its blank copy is made once by removing its `<text>` numbers,
  and committed. (A one-off script or a hand edit is the builder's call.)

### The Memorise column

- A new, optional **Memorise** column in `Point It Out.csv`: whole seconds, blank meaning none.
- A question memorises only if it has an answer area (mode `area`). The "which picture?"
  questions on the keypads stay as now.
- The server (`parse_row`) checks it is a whole number from 1 to 60 and that **at least one**
  of the question's pictures has a blank copy; otherwise the row is skipped with a message,
  like any other bad row. Pictures without a blank copy are shown as they are throughout.
- The public question gains `memorise` (seconds, or 0) and `blanks`: for each picture, the
  blank file name or `null`.
- Generated sets get the column from `build.py`: each SETS entry (or each picture module)
  says its seconds, and every generated row of that set gets it. The Clock set's rows are
  hand-written, so their Memorise value is filled in by hand in the CSV.
- The question CSVs in `tools/pictures/questions/` don't need the column: the seconds belong
  to the picture, not the question.

### Game (game.js, index.html)

- `renderRound`: if `memorise` > 0, show the labelled pictures, hide the question text and
  the lock button, show the countdown and Show me now; preload the blank copies. At zero (or
  on Show me now), swap each picture with a blank to its blank, show the question, enable the
  pointer and start the question timer.
- `showResult`: swap back to the labelled pictures before drawing the answer areas. The boxes
  are in percent of the picture, so they still line up.
- Screen readers: announce "Memorise the picture: N seconds" and then the question.
- Keyboard players: Show me now is a normal button; the pointer stays disabled while
  memorising.

### Question maker and README

- `/api/images` leaves out `.blank.` files so they don't clutter the question maker's list.
- The README's Adding questions table gets the Memorise row, and a short note on making a
  blank copy of your own pictures.
- The question maker doesn't get a Memorise field. People can add it to the CSV line by hand.
  (My call: keeps this change small.)

## Goals, non-goals, anti-goals

- Goal: labelled pictures test memory, not reading.
- Non-goal: changing scoring, the 5-per-set limit, or questions without answer areas.
- Anti-goal: a question that shows its answer area on a blank picture at the reveal, or a
  memorise countdown eating into a quiz-night team's answer time.

## Left to the builder

- Exactly how labels are marked in `svg.Canvas`.
- How the countdown looks, within the existing style.
- Tests: `parse_row` accepts and rejects Memorise values; `build --check` covers blank copies;
  each marked picture's blank copy has no `<text>`; the game's memorise flow checked in a
  browser (countdown, Show me now, swap, reveal swaps back, timer starts after memorising).
