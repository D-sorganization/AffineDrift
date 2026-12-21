---
issue: 6209
summary: "Refuse an absolute _quarto.yml render glob in the #6209 anchor loader so a config the walker cannot honour fails closed with AnchorVerificationError (EXIT_CONTRACT_ERROR) instead of leaking pathlib NotImplementedError on Linux or silently matching nothing on Windows"
next_step: "Owner: wire the anchor mode into a published ledger once the review payload and its section anchors exist"
---
