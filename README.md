# Network Compass

Network Compass is a person-first internal networking product. The repository contains one Next.js
web application, one FastAPI modular monolith, and one PostgreSQL database. Canonical domain facts,
the versioned Relationship Engine, deterministic synthetic fixtures, their persistence/reset
workflow, the personal GraphProjection service, and the VS001 read API are implemented; graph UI,
recommendations, and production authentication remain later scope.

## Runtime baseline

- Node.js 24 LTS
- pnpm 10.34.5 via Corepack
- Python 3.13
- uv 0.11.16 or a lock-compatible newer uv release
- Docker with Docker Compose

The JavaScript dependency graph is locked in `pnpm-lock.yaml`; the Python dependency graph is locked
in `services/api/uv.lock`. Container base images are pinned to the verified multi-architecture
repository digests used by this scaffold.

## Quick start with Docker Compose

No local Node or Python installation is required for this path.

```bash
cp .env.example .env
docker compose up --build
```

The local services are:

| Service | URL or port | Purpose |
|---|---|---|
| Web | <http://localhost:3000> | The application (home, My Network, recommendations, settings) |
| API | <http://localhost:8000/api/v1/me/network> | Development-persona personal network endpoint |
| API docs | <http://localhost:8000/docs> | FastAPI-generated OpenAPI UI |
| PostgreSQL | `localhost:5432` | Local application database |

## Run it without Docker (synthetic data, SQLite)

This is the path that was exercised for the v7 redesign. Python 3.13 with `uv`/the API's `.venv`,
and Node 22+ with pnpm. All data is synthetic.

```bash
# API (from services/api). The demo reset needs the synthetic-data package on the path.
export DATABASE_URL="sqlite+pysqlite:///$PWD/local.db"
export NETWORK_COMPASS_ENVIRONMENT=development NETWORK_COMPASS_DEVELOPMENT_PERSONA=P001
export NETWORK_COMPASS_TCI=1            # Team Context (and its 30-day plan); omit to keep it off
alembic upgrade head
PYTHONPATH=".:../../tools/synthetic-data" python -m app.commands.demo_reset
uvicorn app.main:app --host 127.0.0.1 --port 8000

# Web (from apps/web), in a second terminal
export NETWORK_COMPASS_TCI=1
export NETWORK_COMPASS_ALLOWED_ORIGINS=http://127.0.0.1:3000   # only if you open it by 127.0.0.1
npx next dev --hostname 127.0.0.1 --port 3000
```

Team Context (`NETWORK_COMPASS_TCI`), Decision Flow (`NETWORK_COMPASS_DFI`), the Learning Journal
(`NETWORK_COMPASS_JOURNAL`), Growth Studio (`NETWORK_COMPASS_GROWTH`) and the extra Team
Design scenarios (`NETWORK_COMPASS_TSTE_V3_SCENARIOS`) are off by default; the screens for them
say so when they are off. Docker Compose passes these switches through (set them in `.env`),
but its web container runs in production mode, which refuses the demo identity: with Compose the
screens appear and their data is refused ("identity not configured") until a real sign-in is set
up. Use the steps above to see them working on synthetic data. The Decision Flow rules and delegation
ledger are a read-only copy (ADR-021 S-3b): the built-in synthetic copy is used unless
`NETWORK_COMPASS_DFI_POLICY_FILE` names a JSON file (check it first with
`python -m app.commands.dfi_policy_copy check FILE`; a bad file stops the API from starting).
Only synthetic copies are accepted. Journal entries older than a year can be deleted by an operator with
`python -m app.commands.journal_retention purge` (a dry run unless `--commit --operator ID`). Real people, real data and a real sign-in are not connected; the
identity is a development persona and a demo header (ADR-016). Not for production use.

Compose waits for PostgreSQL, upgrades the Alembic schema, starts the API, and then starts
the web application. Stop the stack without deleting its database volume with:

```bash
docker compose down
```

## Local development

Install the locked dependencies:

```bash
corepack pnpm install --frozen-lockfile
uv --directory services/api sync --frozen
```

Start PostgreSQL only, then run the applications with reload enabled in separate terminals:

```bash
docker compose up db
corepack pnpm dev:web
uv --directory services/api run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Copy `.env.example` to `.env` when overriding Compose ports or database settings. Compose reads that
file automatically. For host-run API commands, export `DATABASE_URL` in the shell when the default
local URL is not suitable. The checked-in example contains local-only values and no production
secrets.

In development/test, the API resolves `P001` by default. Send
`X-Network-Compass-Persona: P201` (or another persisted synthetic external ID) to switch the current
persona. This mechanism is disabled when `NETWORK_COMPASS_ENVIRONMENT=production`; it never accepts
an arbitrary current-person UUID. Available product reads are `/api/v1/me/network`,
`/api/v1/people/{personId}`, and `/api/v1/people/search`.

## Quality commands

The root `Makefile` provides the common entry points:

| Command | Checks or action |
|---|---|
| `make install` | Install both locked dependency graphs |
| `make start` / `make stop` | Start/build or stop the full Compose stack |
| `make dev-web` / `make dev-api` | Start one application with reload |
| `make format` / `make format-check` | Format or verify JS/TS/Python formatting |
| `make lint` | Run ESLint and Ruff |
| `make typecheck` | Run TypeScript and mypy |
| `make test` | Run Vitest and pytest |
| `make build` | Build the production Next.js application |
| `make e2e` | Run Playwright smoke tests with local web/API servers |
| `make check` | Run format, lint, typecheck, tests, OpenAPI drift check, and web build |
| `make synthetic-demo` / `make synthetic-edge-cases` | Generate deterministic fact datasets and validation reports |
| `make demo-reset` | Start the local DB, replace demo facts, and rebuild relationship profiles |
| `make projection-review-p001` | Reset demo data and write the deterministic P001 Review Gate B JSON |
| `make openapi` / `make openapi-check` | Generate or verify the canonical FastAPI OpenAPI artifact |
| `make db-check` | Run `SELECT 1` inside the started API container |
| `make migrate` / `make migrate-current` | Upgrade or report the Alembic revision |

`make demo-reset` is intentionally destructive to the local demo database. It runs the fixed
synthetic seed in one transaction, replaces canonical source facts, and rebuilds the recalculable
`relationship-v0.1.0` materialization. Running it repeatedly produces the same source/profile
counts without duplicate rows.

`make projection-review-p001` performs that reset and then writes the bounded personal projection to
`docs/review-artifacts/NC-006-p001-graph-projection.json`. The command is intentionally a review
workflow; `/api/v1/me/network` uses the same application projection service behind the current-person
authorization boundary.

To run the Playwright smoke directly, install Chromium once and then execute the test:

```bash
corepack pnpm exec playwright install chromium
corepack pnpm test:e2e
```

The test runner starts the local web and API development servers unless
`PLAYWRIGHT_EXTERNAL_SERVERS=1` is set. CI sets that variable after bringing up the Compose stack.

## Repository layout

```text
apps/web/          Next.js application and frontend unit tests
services/api/      FastAPI application, Alembic, and backend tests
packages/contracts Canonical generated OpenAPI contract (no handwritten duplicate contract)
tools/synthetic-data Deterministic demo/edge-case fact generator and tests
tests/e2e/         Playwright smoke tests
docs/              Product and architecture system of record
```

FastAPI's generated OpenAPI document is the implemented API-contract source. The checked-in
`packages/contracts/openapi.json` is generated from the application and verified in CI; frontend API
types should be generated from it when NC-008 begins rather than handwritten separately.

Read `AGENTS.md`, `PROJECT_STATUS.md`, and the relevant issue specification before implementation.
