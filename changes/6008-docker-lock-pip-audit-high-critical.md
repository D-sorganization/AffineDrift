---
issue: 6008
summary: "Clear the High/Critical pip-audit findings in the Docker lockfile"
next_step: "Independent exact-head review, then merge; weekly-deps lane owns the residual bumps."
---

`pip-audit` of `requirements-docker.lock` -- the hash-locked transitive closure
the Docker image actually installs -- reported 127 distinct advisories across 16
packages for RM#3193 Phase 0, including two Critical: `anyio` TLS hostname-check
bypass (GHSA-82r6-8w77-94w6) and `certifi` compromised emSign roots
(GHSA-6q48-6c7w-9gw2). Only the twelve packages carrying High or Critical
findings were raised, so the `requirements.txt` direct pins stay unchanged and
the `ci-standard.yml` pip-audit gate is unaffected. `cargo audit` is not
applicable: the repository has no Cargo manifest or lockfile.

`tests/test_docker_lock_security_floor.py` pins advisory-derived floors so a
future lock refresh cannot silently regress them. Residual Low/Moderate findings
(`bleach`, `idna`, `pip`) are deliberately left to the weekly-deps lane to keep
this diff security-triage-sized.
