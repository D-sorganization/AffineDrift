---
issue: 5597
summary: "Adds src/tools/pog_free_moment_notation.py, a standalone math-span lint for the PoG free (contact couple) moment: pins the eight measured alias lines (ch14 mu_k, ch15 M_{C,z}, ch18 T_{rm free}) to exact digests, reserves M_{rm free} as the canonical glyph, keeps mu_k as the Ch. 32 friction coefficient, expires a moved pin, and pins the signed NOTATION.md digest so the declaration cannot be skipped; 46 tests including forged-record and python -O parity."
next_step: "Re-review lane: paste render_free_moment_declaration_section() into NOTATION.md, rename the eight chapter lines, re-sign the claim-audit routes and delete DEFERRED_PINS."
branch: "feat/affinedrift-5597-free-moment-12231344"
paths: "src/tools/pog_free_moment_notation.py tests/notation/test_pog_free_moment_notation_5597.py"
---
