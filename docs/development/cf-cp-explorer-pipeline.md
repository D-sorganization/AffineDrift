# CF/CP Explorer Pipeline Reference (#5917, WP-6)

This page maps the code that carries a MORAD CF vs. CP result from the upstream
reproducibility bundle to the self-hosted explorer, for anyone writing the WP-6
Quarto article or changing one of the stages. It describes code that is already on
`main`; it does not publish anything, and it is not an article.

`tests/test_cf_cp_pipeline_doc_5917.py` checks the stage table below against the
code, in both directions. A renamed function, a removed error class, a changed exit
code or a new CF/CP module fails that test until this page is updated.

## Stages

Each stage reads only what the previous stage has already accepted, and each one
fails closed: a refusal raises a typed error (or, in the browser, shows a closed or
error state) instead of falling back to illustrative numbers.

<!-- cf-cp-stages:begin -->
| Stage | Module | Entry point | Fails closed with | CLI | Exit codes |
| --- | --- | --- | --- | --- | --- |
| 1. Ingest the pinned bundle | `src/tools/morad_cf_cp_bundle.py` | `ingest_bundle` | `MoradIngestError` | `scripts/ingest_morad_cf_cp_bundle.py` | 0, 1, 2 |
| 2. Bind claims to the bundle | `scripts/cf_cp/verify_claim_evidence_gate.py` | `verify_claim_evidence_gate` | `ClaimEvidenceGateError` | `scripts/cf_cp/verify_claim_evidence_gate.py` | 0, 1, 2 |
| 3. Project the explorer payload | `src/tools/build_cf_cp_explorer_payload.py` | `build_explorer_payload` | `ExplorerPayloadError` | `scripts/build_cf_cp_explorer_payload.py` | 0, 1, 2 |
| 4. Mount the payload on the gated bundle | `scripts/cf_cp/verify_explorer_bundle_mount.py` | `verify_explorer_bundle_mount` | `ExplorerMountError` | `scripts/cf_cp/verify_explorer_bundle_mount.py` | 0, 1, 2 |
| 5. Browser view model | `js/cf-cp-explorer.js` | `assertExplorerPayload` | `Error` | — | — |
| 6. Browser DOM binding | `js/cf-cp-explorer-ui.js` | `mountExplorer` | — | — | — |
<!-- cf-cp-stages:end -->

The Python CLIs share one exit-code convention: 0 means the stage accepted its
input, and 1 and 2 are two kinds of refusal. Which refusal maps to which code
differs by stage, so read each `main` docstring rather than assuming:

- **Ingest** and **payload projection** return 2 when no bundle or pin is staged
  yet (`BundleNotIngestedError`), and 1 for any other refusal.
- **Claim gate** and **mount verifier** return 2 for a malformed contract or
  unreadable input, and 1 when a well-formed input fails the gate. For the mount
  verifier, an absent bundle or pin and a malformed pin return 2; a well-formed pin
  that names a different bundle returns 1.

The bundle verifier, ingest, the claim gate and the mount verifier decode every
JSON document with `parse_strict_json` in
`scripts/verify_reproducibility_bundle.py`, which refuses a key repeated at any
depth, naming the key and the file, instead of keeping one of the values; an
integer too large for a float64 is refused wherever a stage needs a number. In
the browser, `js/cf-cp-explorer-ui.js` decodes the embedded payload through
`parseStrictJson` in `js/cf-cp-explorer.js` with the same duplicate-key and
float64-overflow refusals.

## What Each Stage Guarantees

1. **Ingest.** `ingest_bundle` runs the #5916 verifier
   (`scripts/verify_reproducibility_bundle.py`) on the staged bundle, then requires
   the SHA-256 of the manifest file's bytes, and then the bundle identity, protocol
   and upstream repository and commit, to equal the owner-approved pin. The default
   locations are `DEFAULT_BUNDLE_ROOT` and `DEFAULT_PIN_PATH` in the same module;
   neither is staged on `main` yet, so the stage currently refuses with
   `BundleNotIngestedError`.
2. **Claim gate.** `verify_claim_evidence_gate` locks every published claim to the
   bundle manifest digest and upstream commit, checks numeric parity against the
   bundle's evidence, checks the Holm-corrected inference binding, and rejects
   panel identifiers and the retired `zvcf/1` and unary `zvcf(` spellings in
   claim summaries.
3. **Payload projection.** `build_explorer_payload` projects the ingested facts
   into the `affinedrift/cf-cp-explorer/v1` document. The only derived numbers are
   the differences between paired CF and CP results. `assert_explorer_payload` is
   the executable contract; it runs as a postcondition here and before
   serialisation, and `serialize_payload` emits strict JSON (no `NaN` or
   `Infinity`).
4. **Mount verification.** `verify_explorer_bundle_mount` first calls
   `ingest_bundle` with the owner pin (`--pin-file`, default `DEFAULT_PIN_PATH`), so a
   bundle without a matching approval is refused before the claims or the payload are
   read; there is no option to skip the pin. It then runs the claim gate, so the
   payload is never read for a refused bundle. Last, it checks the
   payload contract, string hygiene, provenance and each result against the
   gated bundle. The relative tolerance for that comparison is the `result_rtol`
   setting in `config/cf_cp_explorer_mount.json`, which records its own rationale.
5. **Browser view model.** `assertExplorerPayload` applies the same contract as
   `assert_explorer_payload`: provenance, declared results, citations, units and
   arithmetic. `comparisonRows` then turns the payload into display rows; values
   are formatted only with their declared unit. Values show two decimals and relative
   differences one; a nonzero number that this would round to zero is shown with two
   significant digits instead (`0.0040 rad`), so only an exact zero reads as zero.
6. **Browser DOM binding.** `mountExplorer` reads the embedded
   `script[type="application/json"]` payload via `parseStrictJson`. With an absent
   or blank payload element it shows the closed state; a payload that is not
   strict JSON (including duplicate keys or float64-overflowing numbers), literal
   `null`, or a document the view model rejects shows the error state. Both
   states show no numbers.

## Known Gaps

These are facts about the current code, recorded so the article work does not
assume more than exists:

- **The browser cannot check approval.** `assertExplorerPayload` proves the document
  agrees with itself, not that it came from the owner-pinned bundle. Ingest, payload
  projection and the mount verifier check the pin. The claim gate on its own does
  not: it binds claims to a verified UpstreamDrift bundle, approved or not.
- **The pin is not signed.** It names the manifest SHA-256 beside the bundle
  identifier, protocol, repository and commit (`PIN_FIELDS`), so a bundle whose
  manifest bytes differ is refused, and the manifest lists the SHA-256 of every
  artifact. The approval itself is still a file in the repository: no stage
  cryptographically verifies who wrote or approved it, so it is only as strong as
  the review that guards changes to it.
- **No stage checks the scientific acceptance limits.** No stage computes or compares
  a hub speed floor, a kappa floor, a CP angle tolerance, work closure or attrition.
  For H2 claims only, the claim gate reads the bundle's own `passed` flag and `budget`
  name from its perturbation qualification artifact; it does not recompute them.
- **No page mounts the explorer yet.** No `.qmd` page carries the `#cfcp-app`
  markup, so stages 5 and 6 are exercised only by the Jest suites
  (`tests/cf-cp-explorer.test.js`, `tests/cf-cp-explorer-ui.test.js` and
  `tests/cf-cp-explorer-parity.test.js`).
- **The article is held.** The WP-6 article and a mounted explorer wait on #5915
  recording the approved bundle, and an `articles/` publication needs owner
  sign-off. Nothing on this page changes that hold.

## Related Tests

- `tests/test_cf_cp_explorer_payload.py`, `tests/test_cf_cp_explorer_payload_contract.py`
  and `tests/test_cf_cp_explorer_parity.py` cover the payload projection and its
  Python/Jest parity.
- `tests/test_cf_cp_explorer_browser_contract.py` puts the cases in
  `tests/fixtures/cf-cp-explorer.contract.json` through both contracts;
  `tests/cf-cp-explorer-parity.test.js` runs the same cases under Jest. Add a case
  there when either contract changes.
- `tests/test_cf_cp_claim_evidence_gate_5915.py` covers the claim gate.
- `tests/test_cf_cp_explorer_mount_5915.py` covers mount verification.
