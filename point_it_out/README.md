# Point It Out

A picture quiz where you answer by pointing. Each question shows one or more
pictures: click the right picture, or the right spot on it.

## Playing

```bash
pip install -r requirements.txt
python3 point_it_out_app.py
```

Open <http://127.0.0.1:5010>. Click (or tap) to drop a pin, move it as often as
you like, then press **Lock it in**. Keyboard players can Tab to a picture,
press Enter to drop a pin and move it with the arrow keys (Shift for big steps).

### Quiz nights

Choose **Quiz night** on the start screen and add your teams (2 to 8; the
names are remembered next time). Teams take turns: each question goes to the
next team, and only that team can score. Pick how many questions each team
gets and a timer (off, or 15 seconds to 1½ minutes per question).

- The screen shows whose turn it is. The timer turns red for the last five
  seconds. When it runs out, a pin that's been placed is locked in; with no
  pin, the team scores nothing and the answer is shown. The host can pause it.
- The scoreboard beside the pictures keeps teams in order, highlights whose
  turn it is, and has −5 and +5 buttons for the host to settle disputes.
- The end screen shows the final standings and the winner, or who tied.

The timer also works when playing on your own.

Scoring:

| Result | Points |
| --- | --- |
| Right picture, inside the answer area (or any spot, when the question has no area) | 10 |
| Right picture, within 5% of the answer area | 5 |
| Anything else | 0 |

## Adding questions

Questions live in `Point It Out.csv` (set `CSV_FILE` to use another file):

| Column | Meaning |
| --- | --- |
| Category | Shown above the question. |
| Question | What the player is asked. |
| Pictures | File names in the pictures folder, separated by `\|`. Shown in random order. |
| Correct Picture | Which picture is right, counting from 1. Defaults to 1. |
| Answer Area | Optional `left, top, width, height` in percent of the correct picture. Blank means any click on the right picture counts. For an answer in more than one place, or an awkward shape, list several boxes separated by `;`: any of them counts. |
| Explanation | Shown after the player answers. |
| Set | Optional. Questions with the same set name share their pictures (later rows can leave Pictures blank) and are played one after another, with the pictures kept in the same order. A game takes at most 5 questions from any one set, so big sets don't take over. |
| Memorise | Optional. Seconds (1 to 60) to study the labelled picture before the question appears; the player then answers on a blank copy, and the labels come back at the reveal. Only for questions with an answer area, and at least one picture needs a blank copy. Add it to the CSV line by hand. |

### Sets: several questions on the same pictures

Sets give a round some variety:

- **A group of related pictures**, such as four games consoles: "Which is the
  PS3?", "Which came out first?", "Which had a slot-loading disc drive?"
- **One busy picture**, such as a cast photo or a map, with an answer area for
  each question: "Point to Father Dougal", "Point to Mrs Doyle".

In the question maker, fill in the Set name, add the pictures, then use **Save
and write the next question on these pictures** after each question. It keeps
the pictures and set, clears the question, and collects the lines for you to
copy all at once.

The easiest way to write a row is the question maker at
<http://127.0.0.1:5010/editor>: add pictures, click the correct one, drag a box
over the answer, and copy the finished CSV line.

Rows with a missing picture or a bad answer area are skipped, and the server
prints which CSV line was skipped and why.

### Memorise: hide the labels

On a picture full of labels, such as a keyboard or a dartboard, the labels give
the answer away. Give the question a Memorise value and a **blank copy** of the
picture: the same picture with the labels removed, the same size, saved next to
it as `<name>.blank.<ext>` (`clock.svg` → `clock.blank.svg`). The player sees
the labelled picture for that many seconds (or until they press **Show me
now**), then the question appears on the blank copy and the timer starts.
Blank copies are left out of the question maker's picture list.

The starter keyboard, keypads, periodic table, dartboard, chessboard, compass
and clock all have blank copies: 10 seconds for the keyboard and periodic
table, 5 for the rest.

### Starter pictures drawn by code

Some starter sets (the UK keyboard, phone and calculator keypads, a formal
dinner setting, the back of a PC, the periodic table, the human body, a compass
rose, music staves, a chessboard, and sports grounds for cricket, football,
tennis, snooker, darts, golf, rugby, basketball and baseball) are drawn by small
Python scripts in `tools/pictures/`. Each script draws its picture and names the spots on it
("key_g", "fish_knife"), so the questions in `tools/pictures/questions/` say
which spot is the answer instead of giving coordinates. Their **Spot** column
takes one or more spot names separated by `;`; the other columns are as above.

After changing a picture or its questions, rebuild:

```bash
python3 tools/pictures/build.py
```

It rewrites those pictures in `static/images/` and those sets' rows in
`Point It Out.csv`, and leaves every other row alone. Use `--check` to see
whether anything is out of date without writing; the tests run it too.

### Using your own private pictures

Pictures you can't share (photos found online, for example) don't belong in
this repository. Keep them in a private folder, such as a Google Drive folder
synced to your computer with Google Drive for desktop, and point the app at
that folder and at your own question file:

```bash
PICTURES_DIR="~/Google Drive/My Drive/Point It Out Pictures" \
CSV_FILE="~/Google Drive/My Drive/Point It Out Pictures/questions.csv" \
python3 point_it_out_app.py
```

The app then shows only those pictures and questions, and the question maker
lists the files in that folder. Nothing from the folder is copied into the repo.

Pictures can be SVG, PNG, JPEG, GIF or WebP. The starter pictures are simple
SVG drawings made for this app; if you add photos, check you're allowed to use
them, especially if the app is public.

## Making questions from PDFs of numbered pictures

`tools/pdf_to_questions.py` turns a PDF page of numbered pictures, plus its
answers, into questions. Run it on your own computer; it writes only into the
folder you give it with `--out`. It needs PyMuPDF (`pip install pymupdf`).

```bash
python3 tools/pdf_to_questions.py "Page A (Alpha).pdf" "Page A (Answers-Alpha).pdf" --out ~/PointItOutPictures --dry-run
```

`--dry-run` lists every picture number and answer it found, and the questions
it would write, without saving anything. Drop it to save them. Then start the
app with `PICTURES_DIR=~/PointItOutPictures CSV_FILE=~/PointItOutPictures/questions.csv`.

- **Two modes.** `--mode page` (the default) keeps each page whole and asks
  "Point to …" for every picture on it. `--mode split` cuts the pictures out and
  groups them, four at a time by default (`--choices`), asking "Which of these
  is …?".
- **A whole folder at once.** `--folder "…/20 Pics/Alpha"` pairs each pictures
  PDF with the answers PDF whose name matches apart from the word "Answers".
- **Your own wording.** `--question`, `--split-question`, `--category`, `--set`,
  `--split-set` and `--explanation` take text with placeholders: `{answer}` (the
  full answer), `{name}` (the answer without a bracketed note at the end),
  `{number}`, `{pdf}` and `{page}`. For example
  `--question "Who or what is number {number}?"`.
- **Numbering.** By default each picture gets the number printed nearest to it.
  If a page has no printed numbers, pictures are counted down each column, then
  across; `--order rows` counts across each row first.
- **Answers** can come from a PDF, a text file, or a CSV of `number,answer`
  rows, which is handy for fixing any answer the PDF reading gets wrong.
- Each run adds to the CSV (`--replace` starts it afresh) and never overwrites
  a picture. Use `--help` for the rest (`--dpi`, `--padding`, `--min-size`,
  `--seed`).

## Tests

```bash
python3 -m pytest
```
