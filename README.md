# vermeer-sync

[![build](https://github.com/John-Codes/vermeer-fleet-sync/actions/workflows/build.yml/badge.svg)](https://github.com/John-Codes/vermeer-fleet-sync/actions/workflows/build.yml)

Phase 1 CLI that pulls Vermeer fleet assets into MongoDB Atlas, records every sync
run and exception, and exposes the data through deterministic, agent-friendly
JSON tools.

Scope for this phase: **CLI only**. No FastAPI service, no UI.

- Data flow and collections: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- Contribution rules: [`BRANCH_UPDATE_RULES.md`](BRANCH_UPDATE_RULES.md)

## What it does

1. Authenticates to Vermeer SSO with the OAuth password grant.
2. Pages through `GET /v1/Fleet` with `Accept: application/x.extended+json`.
3. Normalizes each asset (identity, telemetry state, hours, fuel, location, dealer,
   urgency) and upserts it by `asset_id`.
4. Fetches active fault codes for telemetry assets and stores them in
   `fault_codes` (descriptions included when the API provides them).
5. Records each attempt in `sync_runs` and every failure in `exceptions`,
   including per-asset fault-fetch failures (`vermeer_faults` stage).
6. Explains every null measurement field with a reason (`data_gaps`:
   `no_telemetry`, `stale_report`, `not_provided_by_api`).
7. Emails **only when a run has errors** (failed sync or any exception), and
   sends a **once-a-day summary** (`report --email`, scheduled in CI). Every
   email has the current summary on top and a full report below. The alert
   outcome (`sent`/`failed`/`skipped` + reason) is recorded on each run.
8. Exposes the data through `status`, `assets`, `faults`, `gaps`, `errors`,
   `probe`, a Samsara bridge, and a `tools` CLI for external agents.

## Requirements

- Python 3.11+
- A MongoDB Atlas cluster and connection URI
- Vermeer Telematics API client credentials, test user, and `KeyId`

## Setup

```bash
git clone <repo> vermeer-sync
cd vermeer-sync
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env
chmod 600 .env
# edit .env with real values
```

Verify the external systems and the tool catalog:

```bash
vermeer-sync status                 # MongoDB Atlas
vermeer-sync probe --token-only     # Vermeer SSO
vermeer-sync tools list             # deterministic tool catalog
```

## Environment

| Variable | Purpose | Default |
| --- | --- | --- |
| `VERMEER_CLIENT_ID` | OAuth client id | required |
| `VERMEER_CLIENT_SECRET` | OAuth client secret | required |
| `VERMEER_USERNAME` | API user | required |
| `VERMEER_PASSWORD` | API user password | required |
| `VERMEER_API_KEY` | `KeyId` header value | required |
| `VERMEER_TOKEN_URL` | SSO token endpoint | Vermeer SSO |
| `VERMEER_API_BASE` | Telematics base URL | `.../telematics` |
| `VERMEER_TOKEN_CACHE` | Optional token cache path | `~/.cache/vermeer-sync/token.json` |
| `MONGO_URI` | Atlas connection string | required |
| `MONGO_DB` | Database name | `vermeer_sync` |
| `MONGO_TIMEOUT_MS` | Driver timeouts | `8000` |
| `STORE_RAW_PAYLOAD` | Keep `raw` API payload | `true` |
| `STORE_OWNER_PII` | Keep `ownership` in `raw` | `false` |
| `LOG_LEVEL` | JSON log level on stderr | `INFO` |
| `VERMEER_RETRY_ATTEMPTS` | Attempts per Fleet GET on 429/5xx/transport errors | `4` |
| `SAMSARA_API_KEY` | Samsara token; keep **read-only** — only a human elevates it to write | required for bridge |
| `SAMSARA_API_BASE` | Samsara API base | `https://api.samsara.com` |
| `AGENTMAIL_API_KEY` | AgentMail key; empty skips alerts | optional |
| `AGENTMAIL_INBOX_ID` | Sending inbox, e.g. `you@agentmail.to` | optional |
| `AGENTMAIL_BASE_URL` | AgentMail API base | `https://api.agentmail.to/v0` |
| `ALERT_EMAIL_TO` | Recipient of every run summary | `efexzium@gmail.com` |

Secrets live only in `.env` (mode `600`, gitignored). Logs and stored exceptions
are redacted. `ownership` (owner PII) is stripped from `raw` by default; dealer
information is retained.

## Commands

```bash
# Pull the full fleet (telemetry and non-telemetry assets)
vermeer-sync sync

# Fetch and normalize without writing assets
vermeer-sync sync --dry-run

# Only assets that currently report telemetry
vermeer-sync sync --telemetry-only

# Latest run, counts, recent failures
vermeer-sync status
vermeer-sync status --json

# List or search by name, VIN, serial, make, or model
vermeer-sync assets
vermeer-sync assets <serial> --limit 10
vermeer-sync assets "<model>" --json

# Reporting state: registered assets whose telemetry is silent vs reporting
vermeer-sync assets --not-reporting
vermeer-sync assets --reporting --json

# Stored fault codes (persisted by sync from the Vermeer Faults endpoint)
vermeer-sync faults
vermeer-sync faults "hydraulic" --limit 10
vermeer-sync faults --asset-id <VIN> --json

# Null fields with reasons: which data is missing and why
vermeer-sync gaps
vermeer-sync gaps --asset-id <VIN> --json

# Daily fleet summary: last 24h of runs, exceptions, gaps, faults
vermeer-sync report
vermeer-sync report --json
vermeer-sync report --email

# Recent exceptions, with full tracebacks
vermeer-sync errors --limit 5
vermeer-sync errors --traceback

# Inspect a raw API response without writing to MongoDB
vermeer-sync probe --path /v1/Fleet
vermeer-sync probe --path /health
vermeer-sync probe --token-only

# Samsara bridge (additive only — never deletes or touches pre-existing assets)
vermeer-sync samsara preview            # read-only plan: creates/updates/deprecated twins
vermeer-sync samsara push --allow-writes            # create branded assets + ingest readings
vermeer-sync samsara push --allow-writes --limit 1  # pilot a single asset
vermeer-sync samsara status

# Deterministic tools for external agents (no LLM involved)
vermeer-sync tools list
vermeer-sync tools call get_sync_status
vermeer-sync tools call search_assets --args '{"query": "", "not_reporting": true, "limit": 5}'
```

## For agents

Drive the app directly with deterministic tools — there is no built-in LLM.

- `vermeer-sync tools list` prints the tool catalog: names, descriptions, and
  JSON argument schemas (9 tools).
- `vermeer-sync tools call NAME --args '<json>'` runs one tool and prints the
  **full JSON result** to stdout (no truncation).
- Failures print `{"error": "..."}` and exit **1**: unknown tool name, invalid
  JSON arguments, tool errors, missing assets. Success exits 0 — parse stdout
  and check the exit code to self-correct.
- `trigger_sync` is the only write tool and refuses without `--allow-writes`:

```bash
vermeer-sync tools call trigger_sync --allow-writes
```

Tools: `get_sync_status`, `list_recent_exceptions`, `search_assets`,
`get_asset_by_id`, `list_fault_codes`, `list_data_gaps`, `get_samsara_status`,
`trigger_sync` (write-gated), `explain_last_exception`. Fleet data stays on
this machine; the only network calls are the Vermeer/Samsara/AgentMail APIs
the tools themselves use.

## Tests

The suite is end-to-end only: real Atlas test database and real Vermeer API.
There are no mocks. Live Samsara tests are permission-gated
(`SAMSARA_API_KEY` + explicit `SAMSARA_LIVE_OK=1`) and skipped by default —
nothing touches Samsara without explicit operator permission.

```bash
.venv/bin/pytest -q
```

- Tests are `tests/e2e_*.py`.
- `MONGO_DB` is forced to `vermeer_sync_test`; the harness refuses any database
  name that does not end in `_test`.
- The test database is cleaned once per session. Production `vermeer_sync` is
  never touched.
- `tests/e2e_errors.py` injects a real API failure (invalid API base, real 404)
  and asserts the failed run plus redacted exception document.
- Mutation evidence (a test deliberately failing on broken behavior) is recorded
  in [`docs/TEST_VERIFICATION.md`](docs/TEST_VERIFICATION.md).

## Demo transcript

A CLI has no public URL, so the demo is a recorded transcript:

```bash
scripts/demo.sh
# writes docs/demo-transcript.txt
```

Share that file for human review before opening a PR.

## Operational notes

- The Vermeer SSO endpoint intermittently returns `invalid_client` for valid
  credentials. The client retries with jittered exponential backoff (every
  retry is logged) and caches the bearer token on disk (mode `600`) so normal
  commands do not re-authenticate.
- Fleet API GETs retry on 429/5xx and transport errors with jittered backoff,
  honoring `Retry-After`; each retry is logged with attempt and reason.
- AgentMail emails fire only on errors (failed run or recorded exceptions,
  including per-asset fault-fetch errors); clean runs record
  `alert: skipped, reason: no errors`. A daily summary is sent by the
  `daily report` workflow (or `report --email`). Alert failures never break
  a sync. Retry warnings are captured on each run document.

## CI automation (leak-safe)

The repo is public, so **no asset data may ever reach Actions logs, even on
errors**:

- `sync (hourly)` — production sync every hour; emails only on errors.
- `daily report` — one summary email per day (13:00 UTC).
- `e2e (nightly)` — real-service suite; failed test names only (`--tb=no`).
- Every command runs through `scripts/ci_run.py`: raw output is captured to
  a temp file (never uploaded) and only scrubbed lines are printed
  (`scripts/ci_scrub.py` masks VINs, asset names, serials, GPS, URIs, emails,
  tokens). A canary self-test aborts the job if scrubbing ever breaks.
- `build` runs `scripts/scan_leaks.py` on every push/PR and fails if tracked
  files contain identifiers or credentials. Secret scanning + push
  protection are enabled on the repo.
- The Fleet API is limited to 100 items per page. Pagination stops on
  `LastPageExceeded` or once `TotalCount` is covered.
- A `401` caused by the `KeyId` header is not retried as a token refresh.
- `sync` records a run even when it fails; `errors` then shows the stage
  (`vermeer_auth`, `vermeer_http`, `vermeer_transport`, `vermeer_faults`,
  `mongo`, or `sync`).

## Samsara bridge

Vermeer is the source of truth. Everything Vermeer-related already in
Samsara is deprecated but **untouchable** — the bridge only adds:

- New assets are branded **"2027 Vermeer Live - <model> <unit>"**, tagged
  **Vermeer 2027 Live**, with the Vermeer VIN in `externalIds`
  (`vermeerAssetId`, `vermeerVin`). The `year` field keeps the real model
  year; "2027 Live" is a brand label, not falsified data.
- Telemetry is ingested via the Readings API (`engineHours` in seconds,
  `gps`, `engineState`, `fuelLevelPerc`) — only into assets the bridge
  created (`readingsIngestionEnabled=true`). Timestamps are monotonic per
  series; stale readings are skipped. **Requires the Samsara org to be
  licensed for readings ingestion**; without it, pushes still succeed and
  the block is recorded (`samsara_readings_license` exception + result
  field) while hours/faults/gaps remain visible in notes.
- Fault codes and explained nulls are written into asset `notes` (the
  Readings API does not accept fault codes).
- Safety: updates target **only** assets recorded in `samsara_links` AND
  carrying our `vermeerAssetId` marker (re-verified before every PATCH).
  No delete operation exists in the client. `push` requires
  `--allow-writes`; `preview` is read-only.
- Bridge runs are recorded in `sync_runs` (`trigger=samsara_bridge`), so
  failures flow into `errors`, the tools, and error-only emails.

### Human-side key policy (required)

- **Always set the Samsara API key to read-only.**
- **A human manually verifies tests and functions before anything is executed
  against Samsara.**
- **Only a human changes the Samsara key to write-enabled** (e.g. temporarily
  for an approved `samsara push`), and returns it to read-only afterwards.

With a read-only key, `preview` and `status` work; `push` writes are rejected
by Samsara until a human elevates the key. Live Samsara tests additionally
require the explicit `SAMSARA_LIVE_OK=1` opt-in and are skipped by default.

## Phase exclusions

No FastAPI/HTTP service and no web UI. Samsara ingestion is the bridge
above; scheduling is via GitHub Actions.
