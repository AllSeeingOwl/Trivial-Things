# Krypton round (Sliding Rows): design

**Intent.** A quick-fire variation of Sliding Rows for quiz nights. Instead of a theme, each
question contains the last answer, a word from it, or a word that sounds like it, as in the
general knowledge round of *The Krypton Factor*. Subjects can jump anywhere.

## Agreed

- Teams take turns: one team gets the whole clock (60, 90 or 120 seconds, default 90).
  One point per right answer, nothing lost for a wrong one.
- The quizmaster's phone shows the question, its answer, **Right** and **Wrong / pass**, plus
  undo and pause. Either button shows the answer on the TV and moves to the next question with
  the linking word lit up.
- Without a phone the same buttons are on the board; the answer is hidden until tapped.
- At the end the score appears and the questions played slide open as rows.
- 8 new sets of 25 questions, fact-checked, with their own used/remaining count and reset.
- The themed game does not change.

**Non-goals.** Buzzers, team names, a running league table (Buzzer and Scoreboard exist).

**Anti-goals.** The TV is ever sent an answer early; a double tap skips a question; time runs
out mid-answer and the team loses the question they had already been asked.

## Approaches

1. **Teams take turns, inside the Sliding Rows app (chosen).** One phone runs it.
2. Everyone buzzes. Closest to the show, but Buzzer is a separate app, so buzzing would have
   to be built in here. Could be added later.
3. A separate app. Another site to deploy for nearly the same game.

## Calls made while writing this up

- When time runs out, the question on screen can still be marked; then the round ends.
- Pausing hides the question on the TV, so a pause isn't thinking time.
- A set counts as used as soon as its round starts, because its questions have been seen.
- The server keeps the clock and score. The board without a phone uses the same rooms as the
  phone remote, acting as its own host.
- Used sets are kept in their own table: resetting the themed chains must not reset them.
