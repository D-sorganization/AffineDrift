---
issue: 6195
summary: "Harden affine_control.so3_rotation_vector input coercion and angle unwrapping to fail closed with ValueError on nested booleans, non-real NumPy dtypes (timedelta64, datetime64, void, complex, object), cyclic sequences, and float64 step/accumulation overflow (#6195)"
---
