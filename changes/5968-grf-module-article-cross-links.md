---
issue: 5968
summary: "GRF slice: link the verification module and its artifacts from the article, cite article anchors from the module, and pin article/module/artifact agreement with cross-link invariant tests"
---

The GRF observability article now links `scripts/grf_observability` and its
generated artifacts, and embeds the plate schematic with alt text. The module
docstrings name the article sections they implement, and
`tests/test_grf_observability_cross_links.py` pins the headline table, the
committed artifacts and the decoupling direct sum to the module output.
