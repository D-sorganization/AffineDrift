---
issue: 6216
summary: "Resolve closes-link fences, code spans and comments positionally: blockquotes stripped before the scan so quoted markers cannot swallow later author prose, indented closers close, longer closer runs close, comment markers inside code spans stay inert (single left-to-right scan); a captured target list stops at the first non-target character so trailing prose cannot invalidate a valid link, and the pinned target contract refuses a glued ascii suffix (#6174abc) while a declaration with one valid member counts and records the rejected ones (#0, foreign org, out-of-range id)"
next_step: "Review PR; base is PR #6206 head until it merges, #6206 lands first."
branch: "ad-6216-closes-grammar/fence-comment-grammar"
paths: "scripts/check_closes_link.py,tests/test_check_closes_link_6216_fence_grammar.py,tests/test_check_closes_link_6216_target_termination.py"
---
