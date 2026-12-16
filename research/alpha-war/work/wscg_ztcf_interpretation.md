---
title: "Alpha War v1: WSCG Provenance and Pointwise ZTCF Interpretation"
draft: true
listing: false
status: do-not-publish
---

# WSCG Provenance and Pointwise ZTCF Interpretation (`CLM-MCH-04`)

## 1. Model Tier and Evidence Provenance

The WSCG two-hand dataset (`base.csv`, `ztcf.csv`, `delta.csv`) originates from a **project-originated planar** simulation in `D-sorganization/UpstreamDrift`, not an independent empirical laboratory study or an external peer-reviewed replication.

- **Upstream simulation commit:** `b700e58941205af6f673f13ebbffcd30f8cca9d8`
- **WSCG legacy evidence audit commit:** `938df10ac8c2bd6c0aef119e4450dd48c5322a33`
- **Audit path:** `docs/research/proximal_distal_energy_transfer/WSCG_2024_LEGACY_EVIDENCE_AUDIT.md` in `D-sorganization/UpstreamDrift` at `938df10ac8c2bd6c0aef119e4450dd48c5322a33`
- **Pinned input SHA-256 checksums:**
  - `base.csv`: `cc80319575493f5868b8d1b9b5b5e6bc3edfbe12dc86d19e8326a88a0ff0832b`
  - `ztcf.csv`: `f557e510da33b4e38b9a1d5c7f51e0fceaf51b67d559dcf76b69559b58461ac3`
  - `delta.csv`: `7bf77908c87c98159f7068eadd89354e7632ae56b7a39d710bcd276623bb762f`

## 2. What Pointwise ZTCF Computes vs. What Remains Active

In the pointwise Zero-Torque Counterfactual (ZTCF) diagnostic, **all applied joint torques are disabled** at the instantaneous state (per `WSCG_2024_LEGACY_EVIDENCE_AUDIT.md` at `938df10ac8c2bd6c0aef119e4450dd48c5322a33`). Kinematic constraints, gravitational terms, inertial/velocity-product coupling, and shaft-flex compliance remain active in the equations of motion. Consequently, ZTCF isolates the instantaneous zero-torque dynamic response at a fixed state rather than removing all physical or structural coupling.

## 3. Pointwise Same-State Modeled Signed-Component Comparison

Both couples below are computed using the single consistent `_midhand_alpha_couple_nm` definition (`alpha_war_sensitivity_suite.py`, `study_2_couple_vs_sum_of_moments.snapshots[7]` in `alpha_war_calculations.json`) at `t = 0.2151` s (distinct from `base.csv`'s raw `equivalent_midpoint_couple_local_source_z_nm` column `-22.786` N·m, which would yield `86.15%`):

- `ztcf_passive_couple_mid_nm`: `-19.6294255258038` N·m (`-19.6294` N·m)
- `total_hand_couple_mid_nm`: `-22.814765666163648` N·m (`-22.8148` N·m)
- Magnitude ratio (`|-19.6294255258038| / |-22.814765666163648| * 100`): **86.04%**

This `86.04%` figure is a **same-state modeled signed-component** comparison between the pointwise ZTCF couple and the baseline modeled couple at `t = 0.2151` s. It is a model-internal diagnostic ratio, not an empirical measurement of human muscle torque.

## 4. Distinction Between Diagnostic Regimes

Pointwise ZTCF must be kept distinct from:

1. **Forward torque-cut simulations**, where zeroing wrist torque over a finite time window alters the subsequent state trajectory, kinematics, and clubhead speed.
2. **Physiological relaxed-grip trials**, where human neuromuscular compliance, grip-interface mechanics, and 3D musculoskeletal redundancy differ from a planar rigid/flex-shaft simulation.

## 5. Claim Adjudication

- **Claim ID:** `CLM-MCH-04`
- **Adjudication:** **Qualified (Model-Scenario Diagnostic)**

Under this adjudication, the WSCG two-hand pointwise ZTCF result supports a scoped model-scenario diagnostic statement about instantaneous zero-torque coupling in the project-originated planar simulation, and must not be generalized beyond its modeled assumptions.
