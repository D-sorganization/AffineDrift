---
issue: 5989
summary: "Bind grip-angle unary minus after exponentiation so -2**2 equals -4."
dl_state: "in_review"
next_step: "independent exact-head review."
branch: "cursor-ad/5989-parsepower-unary-minus"
paths: "src/tools/wrist_universal_joint/grip_angle_polynomial_evaluator.js, tests/grip-angle-polynomial-evaluator.test.js"
---

Jest covers -2\*\*2 and a parenthesized base through evaluatePolynomialExpression.
