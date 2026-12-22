---
issue: 6223
summary: "Cap _reject_bool nesting depth at 100 to prevent raw RecursionError on cyclic or deeply nested inputs (F1) and use atan2 plus canonical largest-magnitude component positive sign extraction at 180 deg in _helical_axial_deg (F2) (Refs #5408)"
branch: "fix/6223-xfactor-recursion-helical-sign"
paths: "src/tools/xfactor_kinematic_sequence_5408.py,tests/test_xfactor_kinematic_sequence_5408.py"
---
