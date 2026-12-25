---
issue: 5597
summary: "Adds src/tools/pog_constraint_operator_notation.py, a standalone Physics of Golf lint that keeps the constraint Jacobian J_c, its Schur complement K_c, the constrained operator H_M and the metric glyphs W/P_W free of the superseded A/K/P/W spellings (pog-a F8, pog-c F2, pog-d F2), judging web and print sources alike and pinning the four claim-audit-bound Ch. 6/Ch. 8 sources byte-for-byte so their deferred rename cannot rot."
next_step: "Re-review lane renames A to J_c in Ch. 6 and Ch. 8 (both editions), re-signs the claim-audit routes, then deletes the four pins in _PIN_TABLE."
title: "Feat(Notation): Guard the PoG Constraint-Operator Glyphs"
paths: "src/tools/pog_constraint_operator_notation.py tests/notation/test_pog_constraint_operator_notation_5597.py"
---

Guard ships with 63 tests at 96% module coverage. Ch. 6/Ch. 8 prose rename is deferred: those four files are pinned under signed evidence in data/trust/claim_audit_inventory.json, so an implementation lane cannot change them without expiring a scientific review. Pins are re-verified on every scan and a moved byte turns the deferral into pog-deferral-expired.
