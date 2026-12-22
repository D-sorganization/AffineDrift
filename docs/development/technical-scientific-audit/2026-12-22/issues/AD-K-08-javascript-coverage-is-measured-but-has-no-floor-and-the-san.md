# AD-K-08: JavaScript Coverage Is Measured but Has No Floor, and the Sandbox UI Module Has No Jest Test

| Field                    | Value                                                                                                                            |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-K-08`                                                                                                                        |
| Severity                 | Medium                                                                                                                           |
| Category                 | build-ci                                                                                                                         |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                             |
| Independent Verification | Not independently re-verified                                                                                                    |
| Domain                   | [AD-K](../domains/AD-K.md) — Website Implementation: Interactive Simulations, Build, Service Worker, Accessibility, CI and Gates |
| Suggested Issue Template | Bug report                                                                                                                       |
| Suggested Labels         | `bug`                                                                                                                            |
| Size                     | S                                                                                                                                |
| Suggested Assignee       | Low-level agent                                                                                                                  |
| Wave                     | 2                                                                                                                                |
| Depends On               | `AD-K-01`                                                                                                                        |
| Related                  | None                                                                                                                             |
| Shares Files With        | `AD-A-03`, `AD-J-06`, `AD-K-03`, `AD-K-05`, `AD-L-02`, `AD-L-04`, `AD-L-09`, `AD-L-10`, `AD-M-28`, `AD-M-30`, `AD-M-56`          |
| Owner Decision Needed    | No                                                                                                                               |
| Prior Coverage           | None for JavaScript (F-AD-017/F-AD-018 concern the Python side).                                                                 |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                   |

## Locations

- `.github/workflows/ci-standard.yml` (lines 436, 548-556)
- `CLAUDE.md`
- `jest.config.js` (lines 1-15)
- `js/drift-control-sandbox-ui.js`
- `js/equation-runtime-gate.js`
- `js/section-fade.js`
- `scripts/check_critical_module_coverage.py` (lines 28-78, 29-73)
- `tests/test_affine_control/test_double_pendulum_affine.py`
- `tests/test_affine_control/test_dynamics.py`
- `tests/test_affine_control/test_golf_model.py`
- `tests/test_affine_control/test_lqr.py`
- `tests/test_affine_control/test_rnea.py`
- `tests/test_affine_control/test_swing_analysis.py`
- `tests/test_hybrid_impact_contact_protocol.py`
- `tests/test_ztcf_explorer.py`
- `tests/test_ztcf_intervention_contract.py`

## Problem

The JS lane runs `npm test -- --coverage`, but `jest.config.js` has no `coverageThreshold` and the Codecov
upload is `fail_ci_if_error: false`, so no coverage level can fail the lane. The repository's stated rule is
"New interactive features need Jest tests. Coverage stays above the `pyproject.toml` floor" — the floor
covers Python only. Concretely, `js/drift-control-sandbox-ui.js` (226 lines, the file that contains the
AD-K-01 defect) is required by no file under `tests/`.

## Evidence

`jest.config.js` (complete option list): `testEnvironment`, `testMatch`, `collectCoverageFrom`,
`coverageDirectory`, `coverageReporters`, `setupFilesAfterEnv`, `moduleFileExtensions`, `verbose` — no
`coverageThreshold`.

`.github/workflows/ci-standard.yml:548-556`:

```yaml
      - name: Run JS Tests
        run: npm test -- --coverage
      - uses: codecov/codecov-action@303a32d7a59b442fa8d48b6a1cc6825c09c847a5 # v7.1.1
        ...
        with:
          fail_ci_if_error: false
```

Census run in this audit (grep of every `tests/**/*.test.js` for each `js/*.js` basename): no test references
`js/drift-control-sandbox-ui.js`, `js/equation-runtime-gate.js` or `js/section-fade.js`.

## Why It Is Wrong

A coverage number that nothing reads is not a gate; deleting the widget parity tests would leave the lane
green.

## Impact

The JS physics kernels and their UI glue can lose test coverage without any CI signal; AD-K-01 shipped in
exactly such an uncovered file.

## Fix Specification

1. Run `npx jest --coverage` in CI once and record the global line/branch/function percentages.
2. Add to `jest.config.js`:
   `coverageThreshold: { global: { lines: <floor(measured)>, branches: <floor(measured)>, functions: <floor(measured)> }, './js/ztcf-explorer.js': { lines: 90 }, './js/drift-control-sandbox.js': { lines: 90 }, './js/dcr-visualizer.js': { lines: 90 }, './js/rotation-converter.js': { lines: 90 } }`
   — lower a per-file value only if the measured value is below 90, and then set it to the measured floor.
3. Add the sandbox UI test from AD-K-01.
4. Document the JS floor next to the Python one in `CLAUDE.md` "CI Requirements" item 8. Never lower a
   threshold to make a run pass.

## Tests to Add

`tests/test_single_source_pins.py` (or a new small pytest): assert `jest.config.js` contains
`coverageThreshold` with a `global` entry and the four kernel entries.

## Acceptance Criteria

- [ ] `npm test -- --coverage` fails when a kernel test file is removed.
- [ ] Every `js/*-ui.js` widget file is required by at least one Jest test.

## Size and Dependencies

S. After AD-K-01 (so the new UI test counts toward the floor).

## Merged Report AD-M-27: Put the Physics Kernels in the Critical-Module Coverage Gate

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-27)

The gate named "critical module coverage" protects four site-maintenance tools, the golf simulation, the iLQR
solver and the optimizer that wraps the mock DDP. None of the modules that produce the published physics is listed.

### Evidence (AD-M-27)

`check_critical_module_coverage.py:29-73`: targets are `src.tools.check_site_health`, `src.tools.check_links`,
`src.tools.update_navigation`, `scripts.generate_sitemap`, four `src.golf_simulation.*` modules,
`src.core.optimizers.ilqr_solver` and `src.affine_control.swing_optimizer`.
Absent, although each has tests: `dynamics`, `golf_model`, `double_pendulum_affine`, `rnea`, `lqr`,
`ztcf_contract`, `swing_analysis`, `impact_contact_models` (all under `src/affine_control/`).

### Fix Specification (AD-M-27)

1. Add the eight kernels to `CRITICAL_COVERAGE_TARGETS` with their existing test files: `test_dynamics.py`, `test_golf_model.py`, `test_double_pendulum_affine.py`, `test_rnea.py`, `test_lqr.py`, `test_swing_analysis.py` (all in `tests/test_affine_control/`), `tests/test_ztcf_intervention_contract.py` plus `tests/test_ztcf_explorer.py`, and `tests/test_hybrid_impact_contact_protocol.py`.
2. Measure each module's current coverage with those files and set the threshold 2–3 points below the measurement, as the file's own comment prescribes. Record the measurements in the PR body.
3. Move the four site tools to a second list named `SITE_TOOL_COVERAGE_TARGETS` that runs in the same command; do not drop them.
4. Replace the `swing_optimizer` entry's test list only after AD-M-02 lands.
5. Do not lower any existing threshold.

### Tests to Add (AD-M-27)

- `tests/test_check_critical_module_coverage.py::test_physics_kernels_are_listed`: the eight module names are present and each listed test file exists.

### Acceptance Criteria (AD-M-27)

- [ ] All eight kernels have a per-module floor enforced in `ci-standard.yml`.
- [ ] The PR body records measured coverage for each.

## Merged Report AD-M-54: Replace or Remove the Test-Count Guard That Cannot Fire

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-54)

CI fails if fewer than 2,282 tests are collected. The repository has about 8,900 test functions, so three quarters
could be deleted without a failure.

### Evidence (AD-M-54)

`ci-standard.yml:436`: `BASELINE_TEST_COUNT: 2282`. `grep -rhE "^\s*def test_" tests | wc -l` → 8,933 (the collected
count is higher because of parametrisation).

### Fix Specification (AD-M-54)

1. Preferred: delete the step and the variable; AD-M-27 protects the modules that matter.
2. Otherwise move the number to `config/test_count_baseline.json`, set it to 98 % of the count CI collects today, and require any lowering to happen in the same PR as the deletion, with a reason.

### Tests to Add (AD-M-54)

- For option 2: a test of the comparison script with a count one below the baseline.

### Acceptance Criteria (AD-M-54)

- [ ] No step reports success against a baseline below 90 % of the actual count.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
