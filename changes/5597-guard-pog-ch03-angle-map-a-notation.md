---
issue: 5597
summary: "Adds src/tools/pog_ch03_angle_map_a_notation.py, a standalone Physics of Golf lint guarding against the joint-to-absolute angle-map matrix A collision (pog-a F8) across web and print chapters, byte-pinning the claim-audit-bound Ch. 3 web/print pair, verifying virtual-work and congruence mass-matrix invariants, and rejecting forged reports."
next_step: "Re-review lane renames Ch. 3's joint-to-absolute angle-map matrix A to T_q (both editions), re-signs the claim-audit route, then removes DEFERRED_SOURCES."
title: "Feat(Notation): Guard the PoG Chapter 3 Angle-Map Collision"
paths: "src/tools/pog_ch03_angle_map_a_notation.py tests/notation/test_pog_ch03_angle_map_a_notation_5597.py"
---

Guard covers all 68 Physics of Golf web and print chapters with Ch. 3 virtual-work/congruence physics checks, recomputed verdict verification, and self-expiring SHA-256 deferrals for the two claim-audit-bound Ch. 3 sources.
