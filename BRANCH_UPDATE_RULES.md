# Branch Update Rules (applies ONLY to new branches and new changes)

Do NOT refactor existing working code to comply with these rules. These rules
apply exclusively to new branches and new changes.

1. **Isolated workspace FIRST — before touching any code.** Create a new git
   working tree with its branch. Always place it outside the project root, in a
   sibling `worktrees/` folder:
   - `git worktree add "../worktrees/vermeer-sync_<YYYY-MM-DD_HHMM>_<model-name>" -b <branch-name>`
   - All work happens inside that isolated workspace. Never work in the main
     project checkout at `~/vermeer-sync`.
2. **One branch = one working tree.**
   - Never switch branches inside the shared main project checkout.
   - Never let two agents share one working tree.
   - Never create a worktree inside the project root.
   - After merge, remove the tree with `git worktree remove <path>`.
3. **Keep each file under 100 lines of code** (real code lines). Hard limit.
4. **One feature per module.** One clear responsibility per file under
   `src/vermeer_sync/`. Split CLI commands, DB collections, and API concerns.
5. **Follow SRP.** Each module/class does one thing with a clear purpose.
6. **Keep everything very simple.** Prefer small, obvious solutions.
7. **Use very clear names.** Names must explain what is happening.
8. **Additive and safe.** Mongo documents written by older versions must keep
   working. Default new fields and never require a destructive migration.
9. **End-to-end tests only.** Always test against the real Atlas test database
   and the real Vermeer API. Never mock the system under test. Tests live in
   `tests/e2e_*.py`.
10. **Test database only.** `MONGO_DB` must end in `_test` (for example
    `vermeer_sync_test`). The test harness refuses to run against
    `vermeer_sync` or any other non-test database. Production data is never
    touched by tests.
11. **Demo before the PR.** Run `scripts/demo.sh` locally and share
    `docs/demo-transcript.txt` with a human. A CLI has no web URL, so the
    transcript replaces the public preview link.
12. **Humans approve first, then PR.** Only after human approval: open the PR,
    let CI pass, merge to `main`, and report the results.
13. **All code and documentation in English.**
14. **Samsara: never delete, never update without permission.** No delete
    operation may exist in the Samsara client. Any write to real Samsara
    assets (including CI push steps) requires explicit human permission.
    Live Samsara tests stay in the repo but run only with `SAMSARA_API_KEY`
    AND an explicit `SAMSARA_LIVE_OK=1` opt-in; mark them skipped, never
    delete them. The Samsara API key is always kept **read-only**; a human
    manually verifies tests/functions before anything executes against
    Samsara, and only a human elevates the key to write-enabled.

---

# Testing and Merge Policy

## 1. Test Real Behavior

Every feature and bug fix must include automated tests proving the observable
result, not just an exit code. Assert database documents, CLI output fields,
and recorded sync runs.

## 2. E2E First

E2E tests must cover the affected CLI workflows: sync, status, assets, errors,
and the tools CLI. Unit tests are not required.

## 3. Prove Tests Detect Failures

Before opening a PR, deliberately break the behavior a test covers (for
example, change the asset upsert key), run the test, and confirm it fails.
Restore the behavior, run it again, and confirm it passes. Record the evidence
in `docs/TEST_VERIFICATION.md`.

## 4. Automatic Test Discovery

`pyproject.toml` configures pytest with `python_files = ["e2e_*.py"]`, so every
`tests/e2e_*.py` file is collected automatically. CI runs the same suite with
real credentials from repository secrets.

## 5. No Green CI, No Merge

All required checks must pass before merging into `main`. Never skip, delete,
or weaken a failing test; fix the source. Direct pushes to `main` are
prohibited.

Core principle: **No demonstrated behavior, no merge.**
