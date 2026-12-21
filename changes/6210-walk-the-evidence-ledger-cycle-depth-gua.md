---
issue: 6210
summary: "Walk the evidence-ledger cycle/depth guard by abstract container interface so custom Sequence and Set payloads can no longer escape it, with an explicit MAX_PAYLOAD_NODES width budget that refuses over-wide caller containers instead of materialising them, a shared memoised twin whose recorded descendant depth is revalidated at every reuse so visit order cannot launder an over-deep path, one snapshot per caller container so a lazily produced or one-shot collection is never guarded on one read and consumed from another, and a refusal of any array leaf whose member count exceeds the remaining node budget before its tuple exists so a wide array keeps exiting 2 instead of raising an uncaught MemoryError"
---
