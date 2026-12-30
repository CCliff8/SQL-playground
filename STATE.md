# Project state
Last updated: 2026-12-30, Claude (from the project's chat history, README and git log)

## What it is
Local SQL practice for interviews. The owner describes a schema in chat ('create this schema: ...') and the agent writes `datasets/<name>.sql`. Public repo.

## How the owner wants to work here
- Sometimes writes in Italian; push when asked.
- No practice/quiz mode wanted for now.

## Decisions (and why)
- PostgreSQL through PGlite (moved from SQLite), no install needed.
- Snowflake mode translates to Postgres with sqlglot; it is not a real Snowflake engine.

## Done and working
- Multiple query sheets, dataset and dialect selectors, resizable panels, ER diagram, comment highlighting.
- Datasets: saas, saas_extended, test_finale, marketing_growth (with deliberate data traps).

## In progress / known problems
- Several UI features were tested only headless, not in a real browser.
- No automated tests.

## Next step
No open request.
