---
issue: 5597
summary: "Adds src/tools/pog_ch29_damping_stability_notation.py, a standalone Ch. 29 lint that keeps uppercase G reserved for the control-affine input map and C for the Coriolis matrix in the linear perturbation model, and fails closed when the chapter loses its per-chapter declaration of Gamma (gyroscopic), D (frozen damping), G(x), C(q, q-dot) and xi versus the full state x."
title: "Feat(Notation): Guard the Ch. 29 Damping/Stability Declaration"
branch: "feat/affinedrift-5597-slice-12231344"
paths: "src/tools/pog_ch29_damping_stability_notation.py tests/notation/test_pog_ch29_damping_stability_notation_5597.py"
---

Guard shipped for pog-c F3. NOTATION.md still does not declare Gamma, and it is not edited here: the file sits under signed claim-audit routes (data/trust/claim_audit_inventory.json), so the Gamma/D declaration stays chapter-local for the re-review lane.
