---
issue: 6234
summary: "Bind citation registry symbol source_anchor to upstream_sha and reject inverted line ranges"
---

A symbol `source_anchor` in the citation registry must now name the registry `upstream_sha` (`UPSTREAM_SHA_MISMATCH`) and carry a forward line range (`INVALID_LINE_RANGE`), using the same predicates as citation anchors. Both exit 13 as registry contract errors.
