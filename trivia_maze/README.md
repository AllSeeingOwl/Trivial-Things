# Trivia Maze

Two to eight teams race through a maze shown on the TV. Every door is a trivia question. The quizmaster runs the whole game from their phone.

## How a game runs

1. On your phone, open `/host` and tap **Start a remote**. It shows a four-letter code. On the TV, open the app and enter the code (or open the `/?remote=CODE` link the phone shows).
2. Set up the game on the phone: the teams (2 to 8, with names), how long the game is (15, 30 or 60 minutes) and which question bank to use.
3. Teams take turns. On a team's turn the phone shows the doors it can try. Tap one: the question (and its choices) appears on the TV straight away. The answer is only on your phone.
4. Tap the team's choice, or mark their answer Right or Wrong, then tap **Show on TV** to reveal the result and the answer. A right answer moves the team through the door; a wrong answer ends the turn, and the door stays open for anyone to try later. Then tap **Next team**. **Undo** takes back the last step: a door, a pick or judgement, a reveal, next team, or end game. Pausing the clock doesn't clear it.
5. The clock is a budget for the whole game, not a per-turn timer. When time runs out the phone shows "Time's up" and prompts you to finish; the game carries on until you tap **End game** (now, or after the current question). Then the TV shows the standings by how many doors each team still has to go to reach the exit. A team that reaches the exit wins straight away and the standings appear at once.

The phone warns you if the chosen bank is too small for the game length. A question is never asked twice in a game, even if both banks contain it; if a bank runs out, the phone offers to switch to the other one.

## Question banks

There are two banks: multiple choice and open answer. They are copies. The real files live elsewhere:

- Multiple choice: `mcq_flashcards/MCQ Questions.csv`
- Open answer: `trivia_flashcards/Questions & All That.csv`

To add or change questions, edit those files and then run `python3 tools/sync_shared.py` from the repository root, which copies them into `trivia_maze/banks/`. `python3 tools/sync_shared.py --check` tells you whether the copies are up to date.

The multiple-choice bank has 157 questions, enough for a 60-minute game (which needs 120). It grows as you add rows to `mcq_flashcards/MCQ Questions.csv`.

## Running locally

```
cd trivia_maze
pip install -r requirements.txt
python3 trivia_maze_app.py
```

It runs on port 5000 by default; set `PORT` to change it (for example `PORT=5018`). Under `docker compose up` it is on port 8018.

## Tests

- From the repository root: `python -m pytest trivia_maze`
- TV page checks for older smart-TV browsers: `npm run check:tv` in `tools/frontend`
