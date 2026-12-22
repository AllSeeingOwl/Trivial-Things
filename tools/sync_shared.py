#!/usr/bin/env python3
"""Copy the shared front-end files into each Flask app.

Each app is built and deployed from its own directory, so each needs its own copy.
The canonical files live in shared/; run this after editing them.
`--check` exits non-zero if any copy is out of date (used by the tests).

- shared/portal_nav/: the "Trivial Things · All apps" bar, used by every Flask app.
- shared/quiz_night/: the Quiz Night look (stylesheet and font), used by the quiz apps;
  the portal and ASHWGA (static sites) use the font too.
- shared/remote/: the phone remote (server, TV and phone scripts, styles, partials), used by
  the flashcard apps. What The Spell has its own older copy (rooms.py).
- shared/checked/: asks double-checked questions first, used by the same apps, with a copy of
  question_checks/sources.csv as the list of checked questions.
- BANK_COPIES: Trivia Maze's own copies of the MCQ and open-answer question banks, whose
  canonical files stay in mcq_flashcards/ and trivia_flashcards/.
"""
import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "shared"

PORTAL_NAV_APPS = [
    "buzzer",
    "interactive_scoreboard",
    "mcq_flashcards",
    "pdf_grid_flashcards",
    "periodic_name",
    "point_it_out",
    "price_time_machine",
    "quarterly_calendar",
    "sliding_rows_flashcards",
    "trivia_flashcards",
    "trivia_maze",
    "tv_link",
    "what_the_spell",
    "where_in_the_world",
]

QUIZ_NIGHT_APPS = [
    "buzzer",
    "interactive_scoreboard",
    "mcq_flashcards",
    "pdf_grid_flashcards",
    "point_it_out",
    "sliding_rows_flashcards",
    "trivia_flashcards",
    "trivia_maze",
    "tv_link",
    "what_the_spell",
    "where_in_the_world",
]

REMOTE_APPS = [
    "mcq_flashcards",
    "sliding_rows_flashcards",
    "trivia_flashcards",
    "trivia_maze",
]

# Games that ask double-checked questions first; each also gets the list of checked questions.
CHECKED_APPS = REMOTE_APPS

# Kept for anything that imported the old name.
APPS = PORTAL_NAV_APPS

# (apps, source file under shared/, path inside each app)
GROUPS = [
    (PORTAL_NAV_APPS, "portal_nav/_portal_nav.html", "templates/_portal_nav.html"),
    (PORTAL_NAV_APPS, "portal_nav/portal-nav.css", "static/css/portal-nav.css"),
    (PORTAL_NAV_APPS, "portal_nav/portal-nav.js", "static/js/portal-nav.js"),
    (QUIZ_NIGHT_APPS, "quiz_night/quiz-night.css", "static/css/quiz-night.css"),
    (QUIZ_NIGHT_APPS, "quiz_night/fonts/atkinson-400-latin.woff2", "static/fonts/atkinson-400-latin.woff2"),
    (QUIZ_NIGHT_APPS, "quiz_night/fonts/atkinson-400-latin-ext.woff2", "static/fonts/atkinson-400-latin-ext.woff2"),
    (QUIZ_NIGHT_APPS, "quiz_night/fonts/atkinson-700-latin.woff2", "static/fonts/atkinson-700-latin.woff2"),
    (QUIZ_NIGHT_APPS, "quiz_night/fonts/atkinson-700-latin-ext.woff2", "static/fonts/atkinson-700-latin-ext.woff2"),
    (QUIZ_NIGHT_APPS, "quiz_night/fonts/OFL-atkinsonhyperlegible.txt", "static/fonts/OFL-atkinsonhyperlegible.txt"),
    (CHECKED_APPS, "checked/checked.py", "checked.py"),
    (REMOTE_APPS, "remote/remote.py", "remote.py"),
    (REMOTE_APPS, "remote/remote-follow.js", "static/js/remote-follow.js"),
    (REMOTE_APPS, "remote/remote-host.js", "static/js/remote-host.js"),
    (REMOTE_APPS, "remote/remote.css", "static/css/remote.css"),
    (REMOTE_APPS, "remote/remote-host.css", "static/css/remote-host.css"),
    (REMOTE_APPS, "remote/_remote_connect.html", "templates/_remote_connect.html"),
    (REMOTE_APPS, "remote/_remote_host_start.html", "templates/_remote_host_start.html"),
    (REMOTE_APPS, "remote/_remote_host_pair.html", "templates/_remote_host_pair.html"),
] + [
    # The portal and ASHWGA (static sites) use the same font.
    ([site], f"quiz_night/fonts/{name}", f"fonts/{name}")
    for site in ("portal", "ashwga")
    for name in (
        "atkinson-400-latin.woff2",
        "atkinson-400-latin-ext.woff2",
        "atkinson-700-latin.woff2",
        "atkinson-700-latin-ext.woff2",
        "OFL-atkinsonhyperlegible.txt",
    )
]

# Trivia Maze reads its own copies of the flashcard question banks.
BANK_COPIES = [
    (ROOT / "mcq_flashcards/MCQ Questions.csv", ROOT / "trivia_maze/banks/mcq.csv"),
    (ROOT / "trivia_flashcards/Questions & All That.csv", ROOT / "trivia_maze/banks/open.csv"),
]

CHECKED_COPIES = [
    (ROOT / "question_checks/sources.csv", ROOT / app / "checked_questions.csv")
    for app in CHECKED_APPS
]


def targets():
    for apps, source, rel in GROUPS:
        for app in apps:
            yield SHARED / source, ROOT / app / rel
    yield from BANK_COPIES
    yield from CHECKED_COPIES


def main(argv):
    check = "--check" in argv
    stale = []
    for src, dest in targets():
        if dest.exists() and filecmp.cmp(src, dest, shallow=False):
            continue
        if check:
            stale.append(dest.relative_to(ROOT))
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            print(f"updated {dest.relative_to(ROOT)}")
    if stale:
        print("Out of date (run python3 tools/sync_shared.py):")
        for path in stale:
            print(f"  {path}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
