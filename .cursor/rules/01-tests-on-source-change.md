---
description: Require unit tests when application source code changes; enforce 95% coverage gate
alwaysApply: true
---

# Tests on source change

When you **add or modify** application source (not docs-only):

1. **Add or update unit tests** in the same change for the touched module:
   - Python: `services/<svc>/tests/` or `packages/<pkg>/tests/`
   - C++: `clients/cpp/<target>/tests/` (ctest)
   - Frontend: `*.test.ts` / `*.spec.ts` next to the component
2. **Run the component test suite** before finishing:
   - Repo gate: `./scripts/test-all.sh` (95% line coverage per component by default)
   - Quick: `cd services/ingestion && PYTHONPATH=. pytest --cov=app --cov-fail-under=95`
   - C++: `cd clients/cpp/build && ctest`
3. **Do not merge behavior changes** that drop coverage below the gate or leave new branches untested.

If a change is intentionally hard to test (e.g. platform-only code), document why in the PR and add tests for all testable branches; do not use that as an excuse to skip tests for normal logic paths.

See `CLAUDE.md` → **Test coverage on change**.
