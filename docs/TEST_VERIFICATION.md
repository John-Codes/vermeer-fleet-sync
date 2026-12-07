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
