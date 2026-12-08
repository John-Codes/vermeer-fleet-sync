# Test verification

- Date: 2026-12-07
- Branch: `feat/phase1-cli`
- Worktree: local feature worktree

All tests are end-to-end. They run the CLI as a subprocess against the real
Atlas test database (`vermeer_sync_test`), the real Vermeer API, and the real
NVIDIA model. Nothing is mocked.

## Full suite

```text
$ .venv/bin/pytest -q
............                                                             [100%]
12 passed in 45.45s
```

## Mutation: silently dropped assets

The test `test_sync_returns_success_and_counts` asserts that a real sync stores
at least one asset (`assert payload["asset_count"] >= 1`).

Temporary change applied to `src/vermeer_sync/sync/normalize.py`:

```python
def normalize_asset(...):
    return None          # mutation: drop every asset
    vin = (item.get("vin") or "").strip()
    ...
```

Command:

```text
$ .venv/bin/pytest "tests/e2e_sync.py::test_sync_returns_success_and_counts" -q
...
>       assert payload["asset_count"] >= 1
E       assert 0 >= 1
tests/e2e_sync.py:13: AssertionError
1 failed in 3.06s
```

After restoring the original normalization:

```text
$ .venv/bin/pytest "tests/e2e_sync.py::test_sync_returns_success_and_counts" -q
.                                                                        [100%]
1 passed in 3.48s
```

The full suite was then rerun with the restored code and passed (`12 passed`).
This proves the suite fails when sync silently stops storing assets.

## Coverage map

| Test file | Real behavior asserted |
| --- | --- |
| `tests/e2e_sync.py` | Counts, normalized documents, PII stripping, dry run |
| `tests/e2e_assets.py` | Listing, search by serial, empty result |
| `tests/e2e_errors.py` | Real API rejection → failed run + redacted exception |
| `tests/e2e_status.py` | Status counts match MongoDB |
| `tests/e2e_probe.py` | Real health probe and token acquisition |
| `tests/e2e_agent.py` | Real NVIDIA tool call against the test database |

---

# Fix branch verification (`fix/phase1-data`)

- Date: 2026-12-07
- Worktree: `~/worktrees/vermeer-sync_phase1-fix`
- New coverage: fault-code persistence (`tests/e2e_faults.py`), location
  normalization and reporting flags (`tests/e2e_location.py`), and the
  `list_fault_codes` agent tool (`tests/e2e_agent.py`).

## Mutation: dropped locations

Temporary change applied to `src/vermeer_sync/sync/values.py`:

```python
def normalize_location(measurements):
    return None          # mutation: drop every location
    ...
```

```text
$ .venv/bin/pytest "tests/e2e_location.py::test_raw_gps_is_normalized" -q
>       assert location is not None
E       assert None is not None
tests/e2e_location.py:14: AssertionError
1 failed in 6.15s
```

After restoring:

```text
$ .venv/bin/pytest "tests/e2e_location.py::test_raw_gps_is_normalized" -q
1 passed in 6.30s
```

## Mutation: silently skipped fault persistence

Temporary change applied to `src/vermeer_sync/sync/faults.py`:

```python
async def sync_faults_for_assets(client, assets):
    return 0             # mutation: store nothing
    ...
```

```text
$ .venv/bin/pytest "tests/e2e_faults.py::test_sync_stores_fault_codes" -q
>       assert payload["fault_codes_stored"] >= 1
E       assert 0 >= 1
tests/e2e_faults.py:11: AssertionError
1 failed in 3.54s
```

After restoring, the targeted test passed and the full suite was rerun.

## Full suite (fix branch)

```text
$ .venv/bin/pytest -q
21 passed in 130.11s (0:02:10)
```

One earlier run showed 4 failures caused by the documented intermittent SSO
`invalid_client` rejection mid-suite (a failed sync cascaded into
sync-dependent assertions and displaced the expected latest exception).
The immediate rerun passed all 21 tests with no code change.

## Coverage map (fix branch additions)

| Test file | Real behavior asserted |
| --- | --- |
| `tests/e2e_faults.py` | Sync stores real fault codes; zero-fault assets stay clean; `faults --asset-id` filter; empty search |
| `tests/e2e_location.py` | Raw GPS → normalized location with matching coordinates; location via `assets --json`; reporting flags on every asset; `--not-reporting/--reporting` filter matches MongoDB counts |
| `tests/e2e_agent.py` | Real NVIDIA round trip using `list_fault_codes` |

---

# Resilience & alerts verification (`feat/resilience-alerts`)

- Date: 2026-12-07
- Worktree: `~/worktrees/vermeer-sync_2026-12-07_1445_qwen`
- New coverage: Fleet GET retries (`tests/e2e_retry.py`), explained nulls
  (`tests/e2e_gaps.py`), per-run email alerts (`tests/e2e_alerts.py`, real
  AgentMail sends), and persisted fault-fetch errors (`tests/e2e_faults.py`).
- Test syncs run with alerts disabled by default (conftest); only
  `e2e_alerts.py` opts in and sends real emails to the configured recipient.

## Mutation: retries removed

`vermeer/client.py` `_get` temporarily called `self._http.get` directly
(bypassing `get_with_retries`):

```text
$ .venv/bin/pytest "tests/e2e_retry.py::test_transport_failure_retries_and_records" -q
>       assert "retry /v1/Fleet" in result.stderr
E       assert 'retry /v1/Fleet' in '...sync failed...run alert...skipped...'
1 failed in 3.01s
```

## Mutation: data gaps dropped

`sync/normalize.py` temporarily skipped `compute_data_gaps`:

```text
$ .venv/bin/pytest "tests/e2e_gaps.py::test_null_fields_have_reasons" -q
E       AssertionError: assert None == 'no_telemetry'  ({}.get)
1 failed in 6.48s
```

## Mutation: alert hook removed

`sync/runner.py` temporarily skipped `alert_for_run` on success:

```text
$ .venv/bin/pytest "tests/e2e_alerts.py::test_alert_skipped_when_unconfigured" -q
E       KeyError: 'alert'
1 failed in 6.13s
```

## Mutation: fault errors swallowed again

`sync/faults.py` except block temporarily reverted to log-only (`continue`
before recording/returning the error), with a real 404 from an invalid API
base during fault fetch:

```text
$ .venv/bin/pytest "tests/e2e_faults.py::test_fault_fetch_failure_is_recorded" -q
WARNING fault fetch failed for <VIN>: Client error '404 Not Found' ...
E       assert ([])
1 failed in 6.66s
```

All mutations were restored; targeted tests passed again and the full suite
was rerun:

```text
$ .venv/bin/pytest -q
30 passed in 180.35s (0:03:00)
```

## Coverage map (resilience & alerts additions)

| Test file | Real behavior asserted |
| --- | --- |
| `tests/e2e_retry.py` | Unreachable API → logged retries + `vermeer_transport` exception; healthy probe has no retries |
| `tests/e2e_gaps.py` | Non-telemetry nulls explained `no_telemetry`; `gaps --json` matches Mongo; `--asset-id` filter |
| `tests/e2e_alerts.py` | Alert `skipped` when unconfigured; real AgentMail `sent` on success and on failure |
| `tests/e2e_faults.py` | Real 404 during fault fetch → returned error + persisted `vermeer_faults` exception |

---

# Actions & email-policy verification (`feat/actions-alerts`)

- Date: 2026-12-07
- Worktree: `~/worktrees/vermeer-sync_2026-12-07_1530_qwen`
- New coverage: error-only alerts + email structure (`tests/e2e_alerts.py`),
  daily report (`tests/e2e_report.py`), CI leak defenses
  (`tests/e2e_ci_scrub.py`), warning capture (`tests/e2e_retry.py`).

## Mutation: error gate broken

`notify/run_alert.py` temporarily forced `has_error = False`:

```text
$ .venv/bin/pytest "tests/e2e_alerts.py::test_error_run_sends_summary_then_full_report" -q
E       AssertionError  (alert skipped instead of sent)
1 failed in 3.61s
```

## Mutation: scrubber disabled (fail-closed proof)

`scripts/ci_scrub.py` `scrub()` temporarily returned text unchanged:

```text
$ .venv/bin/pytest tests/e2e_ci_scrub.py -q
FAILED test_scrubber_masks_identifiers
FAILED test_wrapper_never_prints_raw_output
2 failed, 1 passed

$ python scripts/ci_run.py echo "canary check"
CI SCRUBBER CANARY FAILED - aborting before any command output
wrapper exit=2
```

The wrapper refuses to run any command when scrubbing is broken — raw data
has no path to the log. Both mutations restored; tests green again.

## Full suite (actions & email policy)

```text
$ .venv/bin/pytest -q
35 passed in 201.95s (0:03:21)
```

## SSO flakiness note

One run of the clean-run alert tests failed because the documented
intermittent SSO `invalid_client` episode made the "clean" sync fail (the
app correctly sent an error email). Immediate rerun passed with no code
change.

## Coverage map (actions & email-policy additions)

| Test file | Real behavior asserted |
| --- | --- |
| `tests/e2e_alerts.py` | Unconfigured → skipped; clean configured run → skipped/no errors (no email); failed run → real email with CURRENT SUMMARY above FULL REPORT |
| `tests/e2e_report.py` | `report --json` matches Mongo; `report --email` sends real daily summary with required structure |
| `tests/e2e_ci_scrub.py` | Scrubber masks all identifier classes; wrapper never prints raw output; repo leak scan clean |
| `tests/e2e_retry.py` | Retry warnings captured on the run document |

---

# Samsara bridge verification (`feat/samsara-bridge`)

- Date: 2026-12-07
- Worktree: `~/worktrees/vermeer-sync_2026-12-07_1627_qwen`
- Coverage: `tests/e2e_samsara.py` — real Samsara reads (preview plan,
  status), write gate, ownership safety, readings payloads from real data.
  Samsara has no test org; write-path tests use a link to a NONEXISTENT
  asset id so even broken code cannot touch a real asset. Real creations
  happen only in the approved pilot rollout.

## Mutation: ownership check disabled

`samsara/push.py` marker check temporarily forced to `if False:` — the
update proceeded toward the nonexistent id, the API rejected it, and the
run failed instead of recording a safety skip:

```text
$ .venv/bin/pytest tests/e2e_samsara.py::test_update_refused_without_ownership_marker -q
E       AssertionError  (expected skipped=1, run failed on PATCH 404)
1 failed in 12.46s
```

## Mutation: plan gate broken

`samsara/bridge.py` temporarily routed every asset to updates (`if True:`):

```text
$ .venv/bin/pytest tests/e2e_samsara.py::test_preview_plans_creates_only -q
E       AssertionError  (updates not empty / creates missing)
1 failed in 10.75s
```

Both mutations restored; tests green again. One transient SSO
`invalid_client` episode failed a sync during testing; rerun green.

## Full suite (samsara bridge)

```text
$ .venv/bin/pytest -q
40 passed in 217.76s (0:03:37)
```

## Coverage map (samsara bridge additions)

| Test file | Real behavior asserted |
| --- | --- |
| `tests/e2e_samsara.py` | Preview plans creates-only with brand names; push refuses without --allow-writes; non-owned link refused with samsara_safety exception; readings convert hours→seconds, carry GPS, respect monotonicity; notes fit 255 chars; status matches link count |

## Pilot findings (live, approved single-asset rollout)

Pilot asset `2027 Vermeer Live D550G4 111` created and verified via GET:
VIN, equipment type, ownership externalIds, brand tag membership, and
notes (hours, 16 fault codes, explained gaps) all correct. API quirks
discovered and handled in code:

- `externalIds` keys with dots (`vermeer.assetId`) are rejected with a
  misleading "Name must contain only letters or numbers" 400 → keys are
  camelCase (`vermeerAssetId`, `vermeerVin`).
- Asset update is `PATCH /assets?id=…` (query param), not a path param.
- `notes` max 255 characters → compact notes builder.
- Asset responses omit `tags`/`notes`; verify via GET or the tag's member
  list (tag attachment at create works).
- **Readings ingestion is org-licensed**: this org returns 400
  "Organization is not licensed for readings ingestion". Push treats it
  as a visible, non-fatal condition (`samsara_readings_license` exception
  + `readings_license` result field); assets/notes still update.

## CI safety guards (`tests/e2e_ci_safety.py`)

Enforces: the agent's only Samsara tool is read-only `get_samsara_status`;
`trigger_sync` refuses without `--allow-writes`; `sync/runner.py` contains
no Samsara path; every workflow is `contents: read` with no code edits,
no `pull_request_target`, and no agent invocation.

Mutations (both caught, then restored):

```text
# added a fake "samsara_push" tool to agent TOOLS + flipped build.yml to contents: write
$ .venv/bin/pytest tests/e2e_ci_safety.py -q
FAILED test_agent_has_no_samsara_write_tool
FAILED test_workflows_read_only_and_no_code_edits
2 failed, 2 passed
# restored
4 passed
```

## Final pre-merge run (2026-12-08)

After the `push.py` compliance trim (single `ensure_tag` call before the
loops; file now 97 code lines, under the 100-line limit):

```text
$ .venv/bin/pytest -q
45 passed in 232.94s (0:03:52)
```

No skips: `SAMSARA_API_KEY` present, all real-API paths exercised.

---

# Tools CLI verification (`feat/tools-cli`, 2026-12-08)

Agent LLM loop removed; the 9 tools live behind `tools list` / `tools call`
(full JSON, structured errors, exit codes, `--allow-writes` gate). No NVIDIA
key exists anywhere in src/tests/CI. Per user rule 2026-12-08, live Samsara
tests are permission-gated (`SAMSARA_API_KEY` + `SAMSARA_LIVE_OK=1`) and were
NOT run: zero Samsara API contact from this verification. The `ensure_tag`
hoist was reverted to the original lazy pattern (no tag calls on fully
safety-skipped runs).

## Mutation: wrong asset count in get_sync_status

`tools/dispatch.py` `_sync_status` temporarily returned `count_assets() + 1`:

```text
$ .venv/bin/pytest tests/e2e_tools.py::test_status_and_full_search -q
FAILED tests/e2e_tools.py::test_status_and_full_search - AssertionError
1 failed in 9.48s
# restored
1 passed in 9.11s
```

(Two earlier runs errored in the sync fixture from the documented intermittent
SSO `invalid_client` episode; a direct sync succeeded and the rerun produced
the clean mutation failure above.)

## Mutation: write gate removed

`trigger_sync`'s `if not allow_writes` refusal temporarily deleted:

```text
$ .venv/bin/pytest tests/e2e_tools.py::test_trigger_sync_gate_and_allowed \
    tests/e2e_ci_safety.py::test_trigger_sync_refused_without_writes -q
FAILED tests/e2e_tools.py::test_trigger_sync_gate_and_allowed - assert 0 == 1
FAILED tests/e2e_ci_safety.py::test_trigger_sync_refused_without_writes - TypeError
2 failed in 17.14s
# restored
2 passed in 14.23s
```

## Full suite (tools CLI, no NVIDIA key, no Samsara key)

```text
$ .venv/bin/pytest -q
49 passed, 2 skipped in 219.14s (0:03:39)
SKIPPED [1] tests/e2e_samsara.py:21: live Samsara tests require explicit user permission (SAMSARA_LIVE_OK=1)
SKIPPED [1] tests/e2e_samsara.py:41: live Samsara tests require explicit user permission (SAMSARA_LIVE_OK=1)
```

## Coverage map (tools CLI additions)

| Test file | Real behavior asserted |
| --- | --- |
| `tests/e2e_tools.py` | Catalog lists all 9 tools; status counts match search; full untruncated JSON (>4000 chars); asset roundtrip + missing-asset error; list tools; explain-exception error/exit parity; Samsara status read-only; write gate refusal + allowed sync recorded with trigger "tools"; unknown tool / bad JSON / non-object args exit 1 |
| `tests/e2e_ci_safety.py` | Catalog has no Samsara write tool; dispatch write gate; sync runner Samsara-free; workflows read-only, no agent/tools invocation |
