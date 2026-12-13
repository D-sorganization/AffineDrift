---
issue: 5968
summary: "GRF slice: re-derive @tbl-grf-foot-models exactly in contacts.py, pin each row to the article, and cross-link the module"
title: "Exact Contact-Wrench Rank Account for the GRF Foot-Model Table"
paths: "scripts/grf_observability/contacts.py,tests/test_grf_observability_contact_models.py"
---

Adds an exact SymPy contact-wrench rank account (full wrench, two-point and point feet in 3D and the plane) and a NumPy oracle test; the article evidence ledger now cites contacts.py for @tbl-grf-foot-models. Articulated-leg torque consequences remain pending the UpstreamDrift golden test.
