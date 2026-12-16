# Owner Disposition Ledger for the #5248 Platform Audit

Slice 2 of epic #5248 (ideas doc 2026-10-29, panel `th_0692a05b4cc8`). Each of
the 12 ideas gets a one-line finding, the merged evidence PR(s), and a
disposition.

**Status: recommended dispositions, owner sign-off pending.** The panel and the
landed audits support the dispositions below, but Dieter has not signed off.
Under the epic's rules no implementation epic opens from a GO row until he
does, and this ledger does not close #5248.

`src/tools/audit_5248_disposition_gate.py` checks this table: ideas 1 to 12
exactly once, a non-empty finding, `evidence_pr` as a `#number` list,
`ADR-0002` or `N/A`, at least one `#number` on every GO row, and idea 11 as a
NO-GO under ADR 0002 (`docs/adr/0002-interactive-technology-stack.md`). Run
`python3 -m src.tools.audit_5248_disposition_gate`.

| idea | title | disposition | evidence_pr | finding |
| --- | --- | --- | --- | --- |
| 1 | AGENT_HANDOFF.md to .agent/state JSON | NO-GO | #5259 | The #5250 conflict measurement found no AGENT_HANDOFF.md conflict that a JSON split would prevent and recommends NO-GO. |
| 2 | affinedrift-mcp server | DEFERRED | N/A | No audit filed; deferred until the CLI contracts are stable. |
| 3 | CI hardening | GO | #5257 | The #5249 audit found all 18 workflows declare top-level permissions and pin actions by SHA; only integer and SHA event fields reach `run:`. |
| 4 | asset_manifest provenance | DEFERRED | #5260 | The #5251 spec defines `producer_repo_sha` and `tools_contract_version`; populating manifests waits on owner approval. |
| 5 | Self-host, SRI and CSP | DEFERRED | #5258 | The #5252 audit found two CDN widget pages without SRI and MathJax CDN use missing from ADR 0002 section 7; the MathJax hosting choice is the owner's. |
| 6 | Build-time math SSR | DEFERRED | #5486, #5563 | The #5253 baseline and build compare show SSR is not justified on current evidence; #5253 stays open for the owner's call. |
| 7 | WCAG widget controller | GO | #5283 | The AffineDriftWidgets controller and live readout landed for the ZTCF explorer (#5254). |
| 8 | Symplectic integrators | NO-GO | #5278 | Passive RK4 drift is at most 1.1e-8 relative at ten times the default horizon; a symplectic integrator buys nothing and breaks parity with the RK4 Python references. |
| 9 | Lie-group, ABA and analytic derivatives | DEFERRED | N/A | Deferred to the UpstreamDrift solver authority; #5186 covers publication and nothing is filed in AffineDrift. |
| 10 | Shared state bus | DEFERRED | #5261 | The URL-hash state contract is specified and implemented for the DCR visualizer (#5255); a shared bus waits on that contract. |
| 11 | Wasm kernel replacing parity fixtures | NO-GO | ADR-0002 | Rejected: ADR 0002 makes OJS/Pyodide parity against the Python `src/` models the authority, so a Wasm kernel would be a second unreviewed copy of the science. |
| 12 | Chapter linter and #5093 completion | GO | #5100, #5101, #5107 | The bounded #5093 null-space work merged; the chapter-template linter stays held until the owner names its scope and owner. |
