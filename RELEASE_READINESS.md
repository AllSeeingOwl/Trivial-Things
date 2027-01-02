# Release Readiness

Last reviewed: 2 January 2027. Covers all eighteen applications and the portal.

## Ready

| Area | State |
|---|---|
| Licence | GNU AGPL v3.0 (`LICENSE`); bundled files with other licences are listed in `README.md`. |
| Python tests | Run on Python 3.10 to 3.15 on every pull request (`pytest.yml`). |
| Docker | Every app's image is built, started and checked when its code changes (`docker.yml`). |
| Quiz questions | Every question in the banks covered by `tools/question_checks.py` has a second source. |
| Configuration | Ports, hosts, data files and keys come from environment variables. No keys are needed to start any app. |
| Error reporting | Off unless `SENTRY_DSN` is set. The static sites report only from the project's own addresses. |

## Known limits

- **Development server.** The Flask apps run on Flask's built-in server, including in Docker. That suits a quiz night on a home network. For public hosting use a production server such as `gunicorn` with a single worker process: buzzer games, TV links and phone remotes are held in memory and can't be shared between processes.
- **State is lost with the container.** Used questions, scores and calendar events are in SQLite files inside each container unless the database setting (`DB_FILE`, or `DATABASE_URI` for the Scoreboard) points to a mounted volume.
- **Next.js browser tests are run by hand.** `right-here-right-now/e2e/` is not part of CI.
- **Widgets depend on other websites.** Right Here, Right Now reads public web pages, which can change or go offline.

## Before each release

1. Check that every workflow on `main` is green.
2. Run `python tools/question_checks.py`.
3. Run the Next.js browser tests (see `right-here-right-now/README.md`).
4. Read the latest weekly quality report for new security advisories.
5. Tag the release and write its notes.
