# 0005. Durable Companion Lock Source

## Status

Accepted (Expert Panel th_25f407b2adca, Issue #1 and ADR 6 Part 1, 2026-12-01).

## Context

The active programming-companion lock recorded the UpstreamDrift manifest and
schema as GitHub Actions artifact URLs. UpstreamDrift `release.yml` uploads
`upstreamdrift-companion-<sha>` from `main` with `retention-days: 30`. The pin
for commit `d56e3709e65a01f70dbd1a8db86856a160a8559d` is artifact `13791484652`,
created `2026-11-10T18:48:46Z` and expiring `2026-12-10T18:48:42Z`. After that
time the URL in the lock cannot recover the bytes.

AffineDrift already stores those exact bytes in
`data/companion/snapshots/<commit>-<digest-prefix>/`. That committed snapshot
is this repository's durable artifact. UpstreamDrift's versioned GitHub Release
assets are the provider's durable channel, and they are published only for
`v*.*.*` tags. This pin came from a `main` push, so no release asset exists
for it.

## Decision

The active lock URLs name the committed snapshot. They do not name
`actions/artifacts`. `scripts/install_programming_companion.py --verify` checks
those URLs and the snapshot digests from a clean checkout, with no network
access. An Actions artifact remains an optional fetch transport while it is
still live. The acquisition receipt keeps the historical artifact id and the
verified attestation, sets `source_kind` to `committed-snapshot`, and records
`durable_snapshot`.

## Consequences

A clean checkout can verify the pin after the Actions artifact expires.
Replacing the pin still requires the exact active-lock digest. `--verify` does
not repeat `gh attestation verify`; it checks the recorded attestation and the
committed bytes.
