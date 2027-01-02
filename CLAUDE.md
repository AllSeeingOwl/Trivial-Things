# Working in this repository

## Quiz questions: check every answer twice

This applies whenever you add a quiz question or change a question or its answer.

1. **First pass.** Write the question and answer. Wikipedia is fine as the source here.
2. **Second pass.** Confirm the answer on a different, independent reference site,
   never Wikipedia or a copy of it (Wikiwand, Kiddle, Grokipedia, DBpedia and so on).
   Do this as a separate step: open or search for the second source, don't rely on
   memory. Prefer, in this order:
   - the official source (NASA, NOAA, GOV.UK, museums, sports bodies, the artist or company);
   - reference works (Britannica, Merriam-Webster, Collins, Oxford);
   - specialist databases (Official Charts, IMDb, World Athletics, Library of Congress);
   - established news outlets.

   Avoid AI-written answer sites, lyric sites and fan wikis unless nothing better exists.
3. **Look for a second right answer.** Ask what else a team could fairly argue for, and
   reword the question until only one answer fits. For multiple choice, check that none of
   the wrong options is also right. Watch for facts that go out of date.
4. **Record it** in `question_checks/sources.csv`: the question and answer exactly as in the
   bank, both links, and the date. Only record a page you actually found to support the
   answer. If the sources disagree or no second source exists, don't use the question.
5. Run `python tools/sync_shared.py`, which copies the list into the games so they ask
   double-checked questions first.
6. Run `python tools/question_checks.py`. It costs nothing and needs no API key. The same
   check runs in the tests on every pull request.

The automatic check covers the trivia, multiple-choice, Sliding Rows and Krypton banks. Follow
the same steps for questions elsewhere (Trivia Maze, Point It Out and so on), even though
nothing enforces it there.

When rechecking a question, or reviewing one the yearly fact-check flagged, start from the two
links already recorded for it in `question_checks/sources.csv`. If a better source turns up,
replace the link and update the date. The yearly fact-check is given the same links.

## Double-checked questions are asked first

Trivia, multiple choice, Sliding Rows, Krypton and Trivia Maze pick from the questions in
`question_checks/sources.csv` first, and use the rest only once those run out or are skipped.
A chain or Krypton set goes first only when every question in it is recorded. The code is
`shared/checked/checked.py`: edit it there, not in the copies. Keep this rule in any new way of
picking a question (`random.choice(checked_first(pool, seen))`), and use it in any new quiz game.

## The backlog

Never add lines to `question_checks/before_rule.csv` to get past the check: it lists the
questions that were already here when the rule began. To work through that backlog, run
`python tools/question_checks.py --backlog 20`, check those questions as above and record them.
