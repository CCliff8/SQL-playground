# SQL Playground

Local SQL practice environment for interview prep (PostgreSQL via PGlite, optional Snowflake mode).

## Layout
- `server.mjs`, `static/`: server and interface
- `datasets/`: seed SQL; `generators/`: scripts that create it
- `translate.py`: Snowflake translation

## Run
- Node 18+: `npm install`, `npm start` (http://localhost:8000)

See `README.md` for details.
