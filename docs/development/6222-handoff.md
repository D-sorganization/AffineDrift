# 6222 Tool-Cache Seed Handoff

**Blocked:** the lane's App token has no `workflows` write permission
(`POST /git/trees` returns 403 when the tree holds `collate-changes.yml`).
This branch is incomplete and its new tests fail until the patch is applied.

## To Finish

```bash
git apply docs/development/6222-collate-changes-workflow.patch
git rm docs/development/6222-collate-changes-workflow.patch docs/development/6222-handoff.md
```

Then open one non-draft PR titled
`ci(workflows): seed the collate tool cache from a private, validated copy`
with `Refs #6221` and `Refs #6222`. Do not arm it.

## Validation With the Patch Applied (base 963bf3aa)

- New suite: 19 passed, 2 skipped as root; 21 passed as an unprivileged user.
- Red first, unprivileged: 20 failed, 1 passed against both main and 6221 at
  `e72240a7`. The passing test pins unchanged non-container behavior.
- With the neighboring collate and reusable-workflow tests: 44 passed, 2 skipped.
- Full suite, serial, `PYTHONPATH=src`: 13581 passed, 126 skipped, 5 failed,
  coverage 91.51%. The same 5 figure-reproducibility tests fail on clean main.
- `ruff check`, `black --check`, `shellcheck`, `actionlint`: clean.
  `ruff format --check` on the new test: clean.
- pre-commit and pre-push hooks on the changed files: passed (black reformatted
  the test once; rerun clean).
- Pinned `setup-python` run locally behind a dead proxy: succeeds from the
  seeded CPython 3.12.13 and fails on an empty cache without downloading.

## Not Verified

- No run on a fleet container runner. The real runner cache was not inspected.
- About 430 changed lines; a comment on 6222 asks for under 400.
