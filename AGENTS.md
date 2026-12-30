# SQL Playground

Local SQL practice environment for interview prep (PostgreSQL via PGlite, optional Snowflake mode).

## Layout
- `server.mjs`, `static/`: server and interface
- `datasets/`: seed SQL; `generators/`: scripts that create it
- `translate.py`: Snowflake translation

## Run
- Node 18+: `npm install`, `npm start` (http://localhost:8000)

See `README.md` for details.

## Sessions
- At start, read `STATE.md`.
- After each significant task, and on `end-sesh`, rewrite `STATE.md`: the whole current state, not a log.
- For a non-trivial feature, write a spec first (`write-feature-spec`, saved in `specs/`) and code only after approval.
- If an idea is approved but not built now, add it to `BACKLOG.md` (template in `myskills/templates/`). Before building a backlog item, check its status, the commits (`git log --grep <ID>`) and the code. When done, set it to `fatta` and put the ID in the commit message.

## Checks
Run before saying a task is done: `node --check server.mjs && python3 -c "import ast;ast.parse(open('translate.py').read())"` (no tests); lint: `npx --yes oxlint@1.100.0 -D correctness -A no-useless-escape -A no-unused-expressions -A no-useless-spread server.mjs`; `ruff check --no-cache --select F,E9 translate.py generators`. Lint errors already there on 2026-12-30: 1 (fix only if asked).

## Safety
- Never force-push.
- Never delete anything outside this project.
- Never commit or print secrets (`.env`, tokens, credential files, personal data).
