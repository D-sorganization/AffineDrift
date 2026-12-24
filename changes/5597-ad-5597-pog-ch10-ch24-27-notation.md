---
issue: 5597
summary: "Adds src/tools/pog_ch10_ch24_27_notation.py, a standalone math-span lint that keeps uppercase G reserved for the control-affine input map, g for gravity, d for the sensorimotor delay, T_a for the activation time constant, R_t+1 for the shared TD reward and a stated episode condition for gamma at most 1, with 78 tests including numeric DbC guards and a checked deferral pin for the ch25 goal symbol."
title: "Feat(Notation): Guard PoG Ch. 10 and Ch. 24-27 Reserved Symbols"
branch: "feat/affinedrift-5597-slice-2958"
paths: "src/tools/pog_ch10_ch24_27_notation.py tests/notation/test_pog_ch10_ch24_27_notation_5597.py"
---

Guard shipped; ch25 goal g-star fix deferred because it moves a claim_audit_inventory.json evidence digest and needs a human re-sign.
