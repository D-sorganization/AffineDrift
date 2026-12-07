---
issue: 5597
summary: "Notation gate reads its forbidden patterns from data/agent/symbol_registry.json instead of hard-coding them; baseline support kept, gate fails closed on a rule-free registry"
dl_state: "in_review"
next_step: "independent exact-head review"
branch: "qwen-ogl-4/ad-5597-notation-registry-gate"
paths: "scripts/check_notation.py,src/tools/notation_symbol_registry.py,schemas/notation-symbol-registry-v1.schema.json,data/agent/symbol_registry.json,tests/test_check_notation.py,tests/test_notation_symbol_registry.py"
---

Refs #5597 bounded registry-gate slice only; chapter-level collision fixes remain with the cursor-agent claim on #5597.
