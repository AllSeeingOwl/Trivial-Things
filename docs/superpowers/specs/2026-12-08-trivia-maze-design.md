# Trivia Maze — design

## Intent

A new trivia-night game for this repo. Teams race through a small maze shown on the TV.
Every doorway between rooms is locked by a trivia question: answer it right and your team
moves through. There is no story, no riddles and no fantasy setting, only a modern-looking
maze and the race to the exit. The idea comes from the old "answer questions to get
through the maze" format, but the game, its look and its content are our own.

The quizmaster runs it from their phone while the board is on the TV, the same way they
run Trivia Flashcards, MCQ Flashcards and the other remote-driven apps. That makes it one
more round to drop into a quiz night: a short one to fill 15 minutes, or a longer one when
there's more time to fill.

## Goals

- A race between 2–8 teams in one shared maze, all visible on one TV.
- Games of about 15, 30 or 60 minutes, picked when the game is set up.
- Run entirely from the quizmaster's phone using the existing phone-remote pairing
  (four-letter code, `/host` page, `/?remote=CODE` on the TV).
- Questions come from the existing banks. The bank is chosen per game, and multiple choice
  is the default.
- It looks and behaves like the other quiz apps (Quiz Night style, portal nav, works on old
  smart-TV browsers).

## Non-goals

- Solo or at-home play, accounts, saved progress, leaderboards across nights.
- Teams playing from their own phones. Only the quizmaster's phone controls the game.
- Story, characters, riddles, puzzles other than trivia questions.
- New question content. It uses the banks that already exist.

## Anti-goals (it fails even if it works if…)

- The TV page ever contains an answer before the quizmaster reveals it. That includes the
  page source and network responses, not just what's drawn on screen.
- A team can get permanently stuck: a door must never lock for good.
- It looks like, or reuses the names, art or layout of, any existing commercial maze game.
- Playing the maze marks questions as used in the flashcard apps.
- The TV is hard to read from across a room (small text, busy maze, similar team colours).

## Constraints

- Flask app, one process, in-memory rooms. This is how `shared/remote/remote.py` works.
  Rooms expire after 12 idle hours or a restart, which is acceptable here as it is for the
  other apps.
- Each app is built and deployed from its own folder (Docker context = app folder,
  `render.yaml`), so the app cannot read CSVs from sibling folders at runtime. See
  "Question banks" below.
- Board pages must pass `npm run check:tv` in `tools/frontend` and follow the fallbacks that
  `test_tv_compat.py` enforces.
- No inline scripts or styles (the apps have a `test_no_inline_code.py` test and send strict
  security headers). No external assets (`test_no_external_assets.py`).
- The repo's tests check that every app in `docker-compose.yml` has a portal card with a
  colour, icon and description (`test_portal_cards.py`).

## Approaches considered

1. **New Flask app `trivia_maze/` built like the other remote apps (chosen).** It uses
   `shared/remote/` through `tools/sync_shared.py`, plus quiz-night styling and portal nav,
   and has its own port, Dockerfile and deploy entry. It takes the most setup, but it
   matches the rest of the repo and behaves like the other games on the night.
2. **A maze mode inside MCQ Flashcards.** This means less new code, but it crams a large
   game into a small app, ties it to that app's used/unused state, and makes the
   open-answer bank awkward because that bank belongs to another app. Rejected.
3. **Single static page, no server.** The TV page would have to contain the answers and
   could not use the phone remote. Rejected because it breaks the main anti-goal.

The quizmaster picked option 1.

## What was decided

### Game format: a race

- Before the game, the quizmaster enters 2–8 team names on the phone. Each team gets a
  distinct, high-contrast colour and a marker. All markers start in the same start room
  (a corner), and the exit is in the far corner.
- Teams take turns in a fixed order, shown on the TV ("Blue's turn").
- On its turn, the team says which door it wants to try. The quizmaster taps that door on
  the phone, and the question appears on the TV.
- **Right answer:** the team's marker moves through to the next room. Rooms a team has
  reached become revealed on the map.
- **Wrong answer:** the team stays put and play passes to the next team. The door is not
  locked: trying it again on a later turn draws a new question.
- The first team to reach the exit wins. Everyone's marker is always visible, so the room
  can see who is ahead.
- **The chosen length is a time budget, not a promise that someone escapes.** The phone
  shows a clock counting down from the chosen length. When it reaches zero, the phone
  prompts "Time's up" and the quizmaster ends the game, either straight away or after
  finishing the current question. If a team reaches the exit before then, the game ends
  with that team as the winner.
- When the game ends, the TV shows the standings: teams that escaped first, in the order
  they did, then the rest ranked by how many doors they still are from the exit (fewest
  first). Teams the same distance away share a place.
- Each question is used at most once per game, so nobody gains from hearing an answer that
  was given to another team.

### Game length and maze size

- The quizmaster picks a length (15, 30 or 60 minutes) and the number of teams. The app
  picks the maze size from both.
- Sizes are kept big enough to feel like a maze. Because the length is a budget, it's
  expected that most games end on the clock with standings rather than with an escape.
  Guide sizes for about 4 teams: 15 min ≈ 5×5 rooms with few dead ends, 30 min ≈ 7×7 with
  some dead ends, 60 min ≈ 9×9 with real backtracking. With more teams, each team gets
  fewer turns, so the maze shrinks a step. The aim is that the leading team gets close to
  the exit around the time the clock runs out, so the race is tense at the end.
- Start and exit are in opposite corners. A fresh maze is generated for every game.

### Question banks

- The bank is chosen per game on the phone. **Multiple choice is the default.** The
  multiple-choice bank is small today (about 7 questions), and the quizmaster plans to
  grow it.
- **Setup warns when a bank is too small.** From the length chosen, the app estimates
  how many questions the game needs (about 2 a minute, so ~30 for 15 minutes). If the
  chosen bank has fewer, the setup screen says so, gives both numbers, and suggests the
  open-answer bank. The quizmaster can still start the game.
  - **Multiple choice** (`mcq_flashcards/MCQ Questions.csv`: Question, Correct Answer,
    Wrong 1–3, USED): the TV shows the question and four shuffled choices labelled A–D.
    The team calls a letter, the quizmaster taps it on the phone, then reveals. The TV
    shows right or wrong and the correct answer.
  - **Open answer** (`trivia_flashcards/Questions & All That.csv`: two side-by-side sets,
    A and B, each with Question, Answer, USED): the TV shows the question only. The phone
    shows the answer, and the quizmaster taps Right or Wrong, then reveals the answer on
    the TV.
- The CSVs' USED columns are ignored and never written. "Used" is per game, in memory.
- The flashcard apps' folders stay the canonical home of the banks.
  `tools/sync_shared.py` copies both CSVs into `trivia_maze/` (a new group alongside the
  existing ones), so the copies stay in step and `--check` catches drift. This replaces
  the earlier idea of reading them from the sibling folders, which can't work because each
  app is deployed from its own folder.

### Phone and TV

- The phone (`/host`) does the setup (teams, length, bank) and runs the game: it shows the
  maze with the current team's doors, the question **with its answer**, and the buttons.
- The TV (`/`) joins by code and shows the maze, the markers, whose turn it is, and the
  question. It is never sent an answer, a correct choice or the right/wrong result before
  the quizmaster reveals it. The room's `display_view` enforces this, as in the other apps.
- The TV only shows the maze rooms that some team has reached, plus the doors leading out
  of them. The rest stays hidden. The start and exit are always shown.

### Look

- A modern setting drawn simply from above, like a building floor plan: rooms as tiles,
  walls as lines, doorways as gaps with a door symbol. It uses the Quiz Night palette and
  font. Nothing themed beyond that.

## Calls I made (the quizmaster can override)

- Turn order is fixed and rotates, and every team gets exactly one question per turn
  whether it's right or wrong. There's no "answer right and go again".
- Several teams can share a room. Markers sit side by side.
- A team may choose any doorway out of its current room, including going back the way it
  came.
- If the chosen bank runs out mid-game anyway, the phone tells the quizmaster and offers to
  continue with the other bank. If both run out, questions repeat, least-recently used
  first.
- The phone has an **Undo last** button for a mis-tapped Right/Wrong or door, covering
  only the most recent action.
- The phone has **End game**, which shows the standings on the TV, ranked by finishing
  order and then by how many doors each team still is from the exit.
- There's no question timer. The quizmaster controls the pace.
- The game clock is on the phone only, as agreed. The TV doesn't show it. The clock can be
  paused (for a break or a dispute) and keeps running across phone reloads, because it
  lives in the room state on the server.
- Local port 8018 in `docker-compose.yml`. A Render service `trivial-things-trivia-maze`
  and a portal card. The app is added to the PORTAL_NAV, QUIZ_NIGHT and REMOTE groups in
  `tools/sync_shared.py`.

## Left to the builder

- The maze-generation algorithm (any perfect maze with a few extra openings for larger
  sizes is fine) and the exact grid size each length × team count gets. Aim for the
  estimate to be roughly right, assuming ~30 seconds per question and about half of
  answers being right.
- The exact phone and TV layouts, colours per team, and the door symbol, within the
  Quiz Night look and the TV-readability anti-goal.
- The shape of the game state and the action names passed to `act()`.
- Tests: follow the existing apps' tests (game unit tests, a remote test that asserts the
  display view never carries answers, no-inline-code, portal card, sync check).
