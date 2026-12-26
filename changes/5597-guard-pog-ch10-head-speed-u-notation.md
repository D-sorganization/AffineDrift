---
issue: 5597
summary: "Adds src/tools/pog_ch10_head_speed_u_notation.py, a standalone Physics of Golf lint guarding against pre-impact clubhead/ball speeds written with reserved control-input glyph u_h/u_b (pog-b F6) across web and print chapters, byte-pinning the claim-audit-bound Ch. 10 web/print pair, verifying the 1D collision energy/momentum account, and rejecting forged reports."
next_step: "Re-review lane renames Ch. 10 pre-impact head speed u_h to v_{h,0} (both editions), re-signs the claim-audit route, then removes DEFERRED_SOURCES."
title: "Feat(Notation): Guard the PoG Chapter 10 Head-Speed Collision"
paths: "src/tools/pog_ch10_head_speed_u_notation.py tests/notation/test_pog_ch10_head_speed_u_notation_5597.py"
---

Guard covers all 68 Physics of Golf web and print chapters with 1D isolated head-ball collision momentum/energy checks, recomputed verdict verification, and self-expiring SHA-256 deferrals for the two claim-audit-bound Ch. 10 sources.
