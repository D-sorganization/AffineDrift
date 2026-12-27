---
issue: 6401
summary: "Publish the machine-readable Stage-1 preregistration for the Directional Torque Authority track: a digest-pinned thresholds file (geometric moment-arm null with null-result policy, held-out swing split, S_j pulse tolerances, contact-switch and missing-impact exclusions, pre-declared dead-zone fraction) plus a fail-closed Stage-2 ancestry gate that refuses publication until protocol_revision is an ancestor of every registered real-swing UpstreamDrift revision. Contracts live under data/research_protocols/directional_torque_authority/ so the review-bound datasets catalog stays byte-identical. Theory article and bibliography remain in a follow-up slice."
title: "Directional Torque Authority Stage-1 Preregistration and Ancestry Gate"
branch: "feat/affinedrift-6401-live"
paths: "data/research_protocols/directional_torque_authority/stage1.json data/research_protocols/directional_torque_authority/thresholds.json src/affine_control/directional_torque_protocol.py scripts/check_directional_torque_authority_stage1.py tests/test_directional_torque_authority_stage1.py .github/workflows/ci-standard.yml"
---
