# Architecture

## Purpose

`vermeer-sync` is a Phase 1 command-line tool. It copies the Vermeer fleet
asset list into MongoDB Atlas, keeps an audit trail of every sync attempt, and
lets an operator (or an external agent via the tools CLI) query the result.
There is no HTTP service and no UI in this phase.

## Components

```
            ┌──────────────────────────────┐
            │ Typer CLI                    │
            │ sync/status/assets/faults/   │
            │ gaps/errors/probe/samsara/   │
            │ tools                        │
            └──────────────┬───────────────┘
                           │
        ┌──────────────────┼───────────────────┐
        │                  │                   │
┌───────▼────────┐ ┌───────▼────────┐ ┌────────▼─────────┐
│ sync runner    │ │ repositories   │ │ tools dispatch   │
│ normalize      │ │ assets         │ │ deterministic    │
│                │ │ sync_runs      │ │ JSON, no LLM     │
│                │ │ exceptions     │ │                  │
└───┬────────┬───┘ └───────┬────────┘ └────────┬─────────┘
    │        │             │                   │
    │        │      ┌──────▼───────┐           │
    │        └──────► MongoDB Atlas◄───────────┘
    │               │ (Motor)      │
    │               └──────────────┘
    │
┌───▼──────────────────────────┐
│ Vermeer SSO + Telematics API │
│ OAuth password grant, KeyId  │
└──────────────────────────────┘
```

| Module | Responsibility |
| --- | --- |
| `vermeer/auth.py` | OAuth token, disk cache, retry/backoff |
| `vermeer/client.py` | Authenticated requests, pagination, 401 handling |
| `vermeer/retry.py` | Jittered backoff, Retry-After, logged GET retries |
| `vermeer/inspect.py` | Read-only `probe` calls |
| `sync/normalize.py` | Extended JSON → asset document |
| `sync/values.py` | Timestamp/number parsing, location extraction, PII stripping |
| `sync/faults.py` | Fault-code fetch window, dedupe, per-asset persistence |
| `sync/gaps.py` | Explain null measurement fields with reasons |
| `sync/runner.py` | Orchestration and run finalization |
| `db/assets.py` | Upsert, search, counts |
| `db/fault_codes.py` | Replace, search, and count stored fault codes |
| `db/gaps.py` | Query assets with explained data gaps |
| `samsara/client.py` | Samsara assets/tags/readings calls; no delete exists |
| `samsara/bridge.py` | Push plan + branding; updates only for our links |
| `samsara/push.py` | Gated execution, ownership re-check, run audit |
| `samsara/readings.py` | Ingestible datapoints with monotonic timestamps |
| `samsara/notes.py` | Faults + explained nulls into asset notes |
| `db/samsara_links.py` | Vermeer ↔ Samsara ownership links |
| `notify/agentmail.py` | AgentMail send channel (one email) |
| `notify/run_alert.py` | Error-only run alert; records its own outcome |
| `notify/report.py` | Email body: summary on top, full report below |
| `notify/daily_report.py` | Once-a-day fleet summary from MongoDB |
| `sync/warnings.py` | Capture WARNING+ records during a sync |
| `db/sync_runs.py` | Run lifecycle |
| `db/exceptions.py` | Redacted failure records |
| `tools/dispatch.py` | Deterministic tool implementations over repositories |
| `tools/schemas.py` | Tool catalog: names, descriptions, JSON argument schemas |
| `cli/*` | One module per command |

## Sync data flow

1. `sync` starts a `sync_runs` document with `status: running`.
2. `VermeerAuth` returns a token: memory → disk cache → password grant.
3. `GET /v1/Fleet?telemetryOnly=false&page=N` with
   `Accept: application/x.extended+json` and the `KeyId` header.
4. Each page is parsed by the loose `FleetPage` Pydantic model.
5. `normalize_asset` maps one item into the asset schema, dropping items without
   a VIN or serial number.
6. For each telemetry asset with `fault_count > 0`,
   `GET /v1/Fleet/Equipment/{vin}/Faults/{start}/{end}` (AEMP JSON, 7-day
   window) is fetched, deduplicated by code identifier, and stored in
   `fault_codes`. Assets with `fault_count == 0` have their stored codes
   cleared. A failed fault fetch is logged, persisted as a `vermeer_faults`
   exception, returned in the sync result (`fault_errors`), and never fails
   the sync.
7. Assets are upserted by `asset_id` in one unordered `bulk_write`.
8. The run is closed as `success` with `asset_count`, `upserted_count`,
   `finished_at`, and `dry_run`. The sync result also reports
   `fault_codes_stored` and `fault_errors`.
9. Captured warnings are stored on the run document. `notify/run_alert.py`
   emails via AgentMail **only when the run failed or exceptions exist**;
   clean runs record `alert: {status: skipped, reason: no errors}`. The
   outcome (`sent`/`failed`/`skipped`, `to`, `at`) is always recorded.
   Alerts never raise into the sync. A separate daily summary
   (`notify/daily_report.py`, `report` command, CI schedule) covers the
   once-a-day email with the full fleet state.

If any step raises:

1. The exception is classified (`vermeer_auth`, `vermeer_http`,
   `vermeer_transport`, `vermeer_faults`, `mongo`, or `sync`).
2. A redacted document is written to `exceptions` with traceback, context, and a
   payload snippet.
3. The run is closed as `failed` with an `error_summary`.

`--dry-run` performs steps 1–5, records the run, and skips fault persistence
and the asset upsert.

## Pagination

- The API returns at most `Limit` (100) items per page.
- `TotalCount` is the fleet total; `LastPageExceeded` is the terminal signal.
- The loop stops on `LastPageExceeded`, on an empty page, or once
  `page * limit >= TotalCount`.
- A hard cap of 100 pages prevents runaway loops.

## Collections

### `assets`

One document per equipment unit, keyed by `asset_id` (VIN, or
`serial:<serial>` when the VIN is missing). Fields are additive and versioned
with `schema_version`.

| Group | Fields |
| --- | --- |
| Identity | `asset_id`, `vin`, `serial_no`, `name`, `equipment_alias` |
| Description | `make`, `model`, `product_family`, `year`, `build_date` |
| Telemetry state | `has_telemetry`, `telemetry_provider`, `deactivated`, `deactivated_at`, `not_reporting`, `is_visible_on_map`, `vermeer_registered`, `tcu_id`, `tcu_name` |
| Measurements | `last_report_at`, `engine_hours`, `idle_seconds`, `idle_hours`, `working_hours`, `fuel_used`, `fuel_remaining_pct`, `engine_running`, `location` |
| Commercial | `dealer_id`, `dealer_name`, `urgency_score`, `fault_score`, `pm_score`, `fault_count` |
| Metadata | `schema_version`, `source`, `first_seen_at`, `last_synced_at`, `raw` |
| Gaps | `data_gaps`: null measurement field → `no_telemetry` / `stale_report` / `not_provided_by_api` |

`raw` holds the source payload for replay/debugging. `ownership` is removed
unless `STORE_OWNER_PII=true`.

`location` is normalized from `equipmentMeasurements.location` (the API uses
capitalized keys such as `Latitude`), falling back to `productivityDrills`;
`location.source` records which block provided the coordinates. The Fleet API
exposes no odometer/distance field, so miles are not available; `raw` keeps
`velocity` (speed/heading) for reference.

`not_reporting` is the API's flag for a registered asset whose telemetry is
not currently reporting (missing or stale reports); `has_telemetry` records
whether the asset has a telemetry unit at all.

### `fault_codes`

One document per active fault code per asset, replaced on every sync.

| Field | Meaning |
| --- | --- |
| `asset_id`, `asset_name`, `vin`, `model` | Owning asset |
| `code_identifier` | API code id (an SPN.FMI pair) |
| `severity` | `AMBER`, `RED`, or `NOTIFICATION` |
| `description` | API text when provided (often null at the source) |
| `last_seen_at` | Event timestamp from the API |
| `occurrence_count` | Deduplicated event count placeholder (1) |
| `source` | `vermeer:v1/Fleet/Equipment/Faults` |
| `synced_at` | When this sync stored the document |
| `data_gaps` | `{description: not_provided_by_api}` when the API sent no text |

### `sync_runs`

| Field | Meaning |
| --- | --- |
| `run_id` | UUID hex, stable identifier |
| `trigger` | `cli`, `tools`, or `samsara_bridge` |
| `status` | `running`, `success`, `failed` |
| `started_at`, `finished_at` | UTC timestamps |
| `asset_count` | Assets fetched and normalized |
| `upserted_count` | Assets written (0 for dry runs) |
| `dry_run` | Whether writes were skipped |
| `error_summary` | Short failure text |
| `alert` | Email outcome: `status` (sent/failed/skipped), `reason`, `to`, `error`, `at` |
| `warnings` | WARNING+ log messages captured during the run (retries etc.) |

`duration_ms` is derived on read.

### `exceptions`

| Field | Meaning |
| --- | --- |
| `exception_id`, `run_id` | Identifiers |
| `timestamp` | UTC |
| `stage` | Coarse failure location |
| `exception_type`, `message` | Type and redacted message |
| `traceback` | Redacted traceback (max 8000 chars) |
| `context` | Trigger, flags, and other safe context |
| `payload_snippet` | Redacted response body (max 2000 chars) |

### Indexes

- `assets.asset_id` unique; `serial_no`, `name`, `last_report_at`
- `sync_runs.started_at`
- `exceptions.timestamp`, `exceptions.run_id`
- `fault_codes.asset_id`, `fault_codes.last_seen_at`

## Idempotency and schema safety

- Upserts use `asset_id` as the natural key, so repeated syncs do not duplicate.
- `$setOnInsert` sets `first_seen_at` once; `$set` refreshes `last_synced_at`.
- New fields always have defaults in readers and are added additively. No
  destructive migration is required for existing documents.
- `schema_version` allows future readers to branch if the shape changes.

## Why MongoDB Atlas

- Fleet payloads are deeply nested and vary per asset (telemetry vs.
  non-telemetry, optional measurements, warranty/campaign blocks). A document
  store accepts the variable shape without wide sparse tables.
- Upsert-by-VIN is a natural fit and keeps the sync idempotent.
- Atlas is managed, reachable from the CLI, and already used by the local
  project pattern (Motor + `AsyncIOMotorClient`, timeouts, `appname`).
- The search tools map directly to indexed Mongo queries.
- The `raw` payload can be stored alongside the normalized fields for replay.

## Authentication details

- SSO: `POST /nidp/oauth/nam/token` with HTTP Basic client auth and form fields
  `grant_type=password`, `username`, `password`, `scope=openid profile`.
- Tokens last ~1799 seconds. The client refreshes 60 seconds early.
- The SSO endpoint intermittently returns `invalid_client`; requests retry with
  jittered exponential backoff and a hard attempt cap, logging every retry.
- Fleet GETs retry on 429/5xx/transport errors (`vermeer/retry.py`), honoring
  `Retry-After` (capped) with jitter; every retry is logged.
- Tokens are cached at `~/.cache/vermeer-sync/token.json` (mode `600`) so each
  CLI invocation does not create a new SSO session.
- Fleet calls require `KeyId`. A `401` is only retried as a token refresh when
  it carries a token-related signal (`WWW-Authenticate` or a token/expired
  message); a bad `KeyId` fails immediately.

## Tools design (no LLM)

- There is no built-in model. External agents (Qwen, Claude, scripts) drive
  deterministic tools: `tools list` prints the catalog; `tools call NAME
  --args '<json>'` runs one tool.
- Tools: `get_sync_status`, `list_recent_exceptions`, `search_assets`,
  `get_asset_by_id`, `list_fault_codes`, `list_data_gaps`,
  `get_samsara_status`, `trigger_sync`, `explain_last_exception`.
- `search_assets` accepts a `not_reporting` boolean filter so reporting
  questions are answered from the flag, not from text-search ordering.
- Results are full JSON on stdout — no truncation.
- Failures return `{"error": "..."}` and exit 1 (unknown tool, invalid JSON
  arguments, tool errors) so callers can self-correct.
- `trigger_sync` is write-gated: it returns an error unless the CLI was started
  with `--allow-writes`.

## Security

- Secrets live only in `.env` (gitignored, mode `600`).
- Logs, exception messages, tracebacks, contexts, and payload snippets pass
  through `redaction.py` (bearer tokens, `KeyId`, passwords, Mongo URIs,
  LLM-style API keys).
- The token cache is mode `600` and lives outside the repository.
- Owner PII is stripped by default; dealer business data is retained.
- Tests are pinned to a `_test` database and refuse any other name.

## Testing architecture

- `tests/conftest.py` loads real settings from the environment or `.env`,
  cleans `vermeer_sync_test`, and runs the CLI as a subprocess.
- Every test drives the real CLI. No module is mocked.
- Failure injection uses a real API rejection, not a fake client.
- `docs/TEST_VERIFICATION.md` records a mutation run proving the suite fails
  when normalization is broken.

## Samsara bridge (additive only)

Vermeer is the source of truth; pre-existing Samsara assets are deprecated
but never written. Flow: `samsara preview` builds a read-only plan
(creates for unlinked Vermeer assets, updates only for `samsara_links`
entries, deprecated twins listed as untouched). `samsara push
--allow-writes` executes it: create branded asset (`2027 Vermeer Live - …`,
tag `Vermeer 2027 Live`, `externalIds.vermeerAssetId`, real model year,
`readingsIngestionEnabled=true`), record the link, ingest readings
(engineHours seconds, gps, engineState, fuelLevelPerc; happenedAtTime
monotonic per series via `last_readings` on the link). Updates re-verify
the ownership marker via GET before PATCH; a mismatch records a
`samsara_safety` exception and skips. The client has no delete method.
Runs use `sync_runs` with `trigger=samsara_bridge`, so failures reuse the
exception/alert/email machinery.

## CI automation and leak defense

The repository is public; asset data must never appear in Actions logs,
including on error paths:

- Workflows: `sync-scheduled.yml` (hourly production sync), `daily-report.yml`
  (13:00 UTC summary email), `e2e-scheduled.yml` (nightly real-service suite),
  `build.yml` (compile/import + leak scan), `e2e.yml` (manual).
- `scripts/ci_run.py` wraps every data-touching command: stdout/stderr go to
  a temp file (never uploaded); only the exit code and a scrubbed tail are
  printed. A canary self-test aborts the job (exit 2) if the scrubber fails.
- `scripts/ci_scrub.py` masks VINs, asset names, serials, GPS decimals, Mongo
  URIs, emails, and tokens. `LOG_LEVEL=WARNING` keeps httpx URL noise down.
- pytest runs with `--tb=no` in CI: failed test names only, never documents.
- `scripts/scan_leaks.py` fails any push/PR whose tracked files contain
  identifiers or credentials. Repo secret scanning + push protection are on.
- Error details live in MongoDB and private alert emails, never in CI logs.

## Phase 2 and beyond

Not in this phase: FastAPI endpoints, Samsara ingestion, a web UI, scheduling,
and multi-tenant access. The repository layer and normalized schema are intended
to be reused by a future service without rewriting the sync pipeline.
