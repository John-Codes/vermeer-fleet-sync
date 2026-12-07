# vermeer-sync

[![build](https://github.com/John-Codes/vermeer-sync/actions/workflows/build.yml/badge.svg)](https://github.com/John-Codes/vermeer-sync/actions/workflows/build.yml)

Phase 1 CLI that pulls Vermeer fleet assets into MongoDB Atlas, records every sync
run and exception, and answers questions about the data through an
OpenAI-compatible tool-calling agent.

Scope for this phase: **CLI only**. No FastAPI service, no Samsara, no UI.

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
7. Emails a summary of **every sync run** (success or failure) via AgentMail
   and records the alert outcome (`sent`/`failed`/`skipped`) on the run.
8. Exposes the data through `status`, `assets`, `faults`, `gaps`, `errors`,
   `probe`, and an agent.

## Requirements

- Python 3.11+
- A MongoDB Atlas cluster and connection URI
- Vermeer Telematics API client credentials, test user, and `KeyId`
- An NVIDIA API key for `https://integrate.api.nvidia.com/v1`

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

Verify the three external systems:

```bash
vermeer-sync status                 # MongoDB Atlas
vermeer-sync probe --token-only     # Vermeer SSO
vermeer-sync agent "Say hello."     # NVIDIA endpoint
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
| `NVIDIA_API_KEY` | Agent key | required for `agent` |
| `AGENT_BASE_URL` | OpenAI-compatible base URL | NVIDIA integrate |
| `AGENT_MODEL` | Tool-calling model | `nvidia/nemotron-3.5-lightning-30b-a3b` |
| `AGENT_MAX_TOOL_ROUNDS` | Loop bound | `6` |
| `STORE_RAW_PAYLOAD` | Keep `raw` API payload | `true` |
| `STORE_OWNER_PII` | Keep `ownership` in `raw` | `false` |
| `LOG_LEVEL` | JSON log level on stderr | `INFO` |
| `VERMEER_RETRY_ATTEMPTS` | Attempts per Fleet GET on 429/5xx/transport errors | `4` |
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

# Recent exceptions, with full tracebacks
vermeer-sync errors --limit 5
vermeer-sync errors --traceback

# Inspect a raw API response without writing to MongoDB
vermeer-sync probe --path /v1/Fleet
vermeer-sync probe --path /health
vermeer-sync probe --token-only

# One-shot agent
vermeer-sync agent "How many assets are stored and did the last sync succeed?"

# Interactive agent
vermeer-sync agent
```

`trigger_sync` is available to the agent only with `--allow-writes`:

```bash
vermeer-sync agent --allow-writes "Refresh the fleet, then summarize the result."
```

### Example agent questions

- How many assets are stored, and how many report telemetry?
- Did the last sync succeed? When did it run and how long did it take?
- Find the asset with serial <serial> and show its engine hours and dealer.
- Which assets are not reporting telemetry?
- Which assets have active fault codes, and what are they?
- Which data is missing, and why? (uses `list_data_gaps`)
- Where is asset <name> located, and how many engine hours does it have?
- Why did the last sync fail? Use the last exception and explain the fix.
- List the five most recent exceptions with their stages.
- Refresh the fleet and report the new asset count. *(requires `--allow-writes`)*

## Tests

The suite is end-to-end only: real Atlas test database, real Vermeer API, real
NVIDIA model. There are no mocks.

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
- Every sync run sends one AgentMail email (success summary or failure
  details, including per-asset fault-fetch errors). The outcome is stored on
  the run document as `alert` and logged; alert failures never break a sync.
- The Fleet API is limited to 100 items per page. Pagination stops on
  `LastPageExceeded` or once `TotalCount` is covered.
- A `401` caused by the `KeyId` header is not retried as a token refresh.
- `sync` records a run even when it fails; `errors` then shows the stage
  (`vermeer_auth`, `vermeer_http`, `vermeer_transport`, `vermeer_faults`,
  `mongo`, or `sync`).

## Phase 1 exclusions

No FastAPI/HTTP service, no Samsara ingestion, no web UI, no scheduling. Those
are later phases.
