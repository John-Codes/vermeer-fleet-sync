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
