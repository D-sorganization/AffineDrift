---
issue: 5186
summary: "Add SE(3) hat/vee, Lie-bracket and adjoint-rate operators with TDD checks for the time-varying trivialisation rule"
next_step: "Merge after independent exact-head review; the article half stays behind the publication gate."
branch: "fix/5186-se3-adjoint-operators"
paths: "src/tools/se3_tangent_transform.py,tests/test_se3_tangent_transform.py"
---

Code-only slice of #5186: the merged SO(3) work (#5562) is extended to SE(3) without touching articles/.
