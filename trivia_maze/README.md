# Trivia Maze

Two to eight teams race through a maze shown on the TV. Every door is a trivia question. The quizmaster runs the whole game from their phone.

## How a game runs

1. On your phone, open `/host` and tap **Start a remote**. It shows a four-letter code. On the TV, open the app and enter the code (or open the `/?remote=CODE` link the phone shows).
2. Set up the game on the phone: the teams (2 to 8, with names), how long the game is (15, 30 or 60 minutes) and which question bank to use.
3. Teams take turns. On a team's turn the phone shows the doors it can try. Tap one and the question appears on the phone (with the answer, which the room can't see). **Show on TV** puts the question on the big screen.
4. Say whether the team got it right. Marking the team's answer (or tapping their choice on a multiple-choice question) and then **Show on TV** reveals whether it was right. A right answer moves the team through the door; a wrong answer ends the turn, and the door stays open for anyone to try later. Then it is the next team's turn. **Undo** takes back the last result if you tapped the wrong button.
5. The clock is a budget for the whole game, not a per-turn timer. When time runs out, or when you tap **End game**, the TV shows the standings by how many doors each team still has to go to reach the exit. A team that reaches the exit wins straight away.

The phone warns you if the chosen bank is too small for the maze.

## Question banks

There are two banks: multiple choice and open answer. They are copies. The real files live elsewhere:

- Multiple choice: `mcq_flashcards/MCQ Questions.csv`
- Open answer: `trivia_flashcards/Questions & All That.csv`

To add or change questions, edit those files and then run `python3 tools/sync_shared.py` from the repository root, which copies them into `trivia_maze/banks/`. `python3 tools/sync_shared.py --check` tells you whether the copies are up to date.

The multiple-choice bank is small for now, so the phone may warn that it is too small. It grows as you add rows to `mcq_flashcards/MCQ Questions.csv`.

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
