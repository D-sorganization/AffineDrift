---
title: "The Alpha War: Master Claim Matrix and Adjudication (UNPUBLISHED DRAFT)"
draft: true
listing: false
status: do-not-publish
---

# The Alpha War: Master Claim Matrix & Technical Adjudication

**Document Status:** Pass 1 (Stage 2b) Reference Document — Comprehensive Claim Matrix  
**Working Title:** _The Alpha War: Master Claim Matrix, Mechanical Taxonomy, and Technical Adjudication_  
**Date:** November 2026  
**Context:** Workspace `~/staff-repos/aw-thesis/research/alpha-war/` (Quarto draft series)  
**Primary Author/Compiler:** Antigravity / Fleet Biomechanics Research Core  
**Governing Standard:** Fleet Standards v1.2.0; Design by Contract; Formal Wrench Mechanics; Putnam (1991/1993) Interaction Formalism

---

## Executive Summary & Guide to the Claim Matrix

The "Alpha War" (2014–2026) was an intense, decade-long dispute within golf biomechanics regarding the kinetic interaction between the golfer's hands and the club in the final tens of milliseconds prior to ball impact. The debate centered on a seemingly simple binary question:

> **The Alpha Question:** In the final 40–50 milliseconds of the downswing leading into impact, do the golfer's hands apply a **positive** in-plane torque ("alpha torque") that actively accelerates the clubhead toward the ball, or does the net torque **reverse negative**, resisting the club's rotation and meaning the golfer is effectively "holding on" or "coasting" while momentum and passive forces carry the club through impact?

This document provides the definitive, comprehensive **Claim Matrix** extracting, categorizing, and adjudicating every distinct empirical, mathematical, mechanical, and coaching claim made across the corpus of literature, private/public Facebook debates (Golf Biomechanists and Post Modern Golf), webinar archives, and computational modeling repos.

### Key Findings of the Adjudication

1. **Resolution of the Central Controversy (The Definitional Cleave):**
   Much of the "war" was fought over two different physical quantities sharing the same colloquial name ("alpha torque"):

   - **Quantity A — Pure Grip Couple ($\mathbf{C}_h$ or $\mathbf{M}_H$):** The equal-and-opposite force couple applied by the hands at the grip interface. Across all validated 3D inverse-dynamics studies (MacKenzie, Kwon, Nesbit's scratch golfer), instrumented handle sensors (Koike et al. 2006), and forward-dynamics models (Grober 2020, UpstreamDrift), this quantity **reverses negative** (opposing club uncocking) approximately 25–50 ms prior to impact in skilled full swings.
   - **Quantity B — Total Moment About the Club Center of Mass ($\mathbf{M}_G = \mathbf{C}_h + \mathbf{r}_{G/H} \times \mathbf{F}_g = I_G \boldsymbol{\alpha}$):** The net angular rate of change of momentum of the club about its mass center. Because the net grip force $\mathbf{F}_g$ is massive (200–500+ N directed inward/upward toward the golfer's hub) and acts on a lever arm $\mathbf{r}_{G/H} \approx 0.5$–$0.6$ m, its moment $\mathbf{r}_{G/H} \times \mathbf{F}_g$ is heavily positive (+30 to +60+ N·m), easily overwhelming the $-10$ to $-25$ N·m negative grip couple. Thus, **the total moment about the COM $\mathbf{M}_G$ frequently remains positive through impact**.
   - **Adjudication:** Camp A (Jacobs 3D / Manzella) was frequently plotting, analyzing, or referring to the total moment about the COM ("Alpha Sum of the Moments") or a pivot point, while asserting it represented golfer muscular action ("applied torque"). Camp B (MacKenzie, Kwon, Tutelman, Sinclair) was analyzing the distal joint torque / grip couple $\mathbf{C}_h$. When separated, **both empirical measurements are physically compatible, but Camp A's mechanical attribution to active muscular wrist driving at impact is refuted.**

2. **The Mechanism of Reversal is Multi-Factorial:**
   The negative couple is not a single phenomenon:

   - **Kinematic Inability (Concentric Limit):** Club angular velocity exceeds 1500–2500 deg/s near impact, outrunning the isometric/concentric force-velocity capability of wrist muscles (Nesbit 2005; Sprigings & MacKenzie 2000).
   - **Passive Dynamic Coupling / Interaction Forces:** In a multi-link linked system (Putnam 1991/1993; Grober 2020; Olson 2022), accelerating the distal segment's pivot inward and across generates a massive passive kinematic reaction wrench that decelerates the hinge.
   - **Shaft Elastic Rebound:** Flexible shafts bend near impact, and the resulting grip loads are model- and scenario-dependent. In the matched reduced-order 3-link rollout stored in `research/alpha-war/calcs/alpha_war_calculations.json` (Table 7.10), the shaft deflection is $-3.58^\circ$, the shaft elastic moment $+5.00\text{ N}\cdot\text{m}$ and the proximal interface-force norm $56.4\text{ N}$ (a Euclidean norm, not a transverse component). The $11^\circ$ / $465\text{ N}$ / $+10\text{ N}\cdot\text{m}$ scenario attributed to Olson (Dec 2023) is the hypothetical Table 7.11 bookkeeping example: its inputs are assumed, with no stated $EI$, effective length or boundary conditions, so it is not evidence about wrist muscular capacity or the sign of the net hand couple (#5463).

3. **Closed-Loop Indeterminacy:**
   Two hands on a single rigid handle form a closed kinematic chain. Club motion alone **cannot** resolve individual hand contributions. High-speed visual cues (e.g. trail arm/wrist flexing or "snapping") reflect internal constraint forces and individual limb kinematics, which cannot be equated to the net wrench applied to the club.

---

## 1. Mechanical Taxonomy & Reference Standards

To prevent semantic conflation, every claim in this matrix is mapped against the following rigorous physical specifications:

### 1.1 Physical Quantities

```
+---------------------------------------------------------------------------------------------------+
| Notation         | Physical Description                             | Typical Impact Values       |
+---------------------------------------------------------------------------------------------------+
| F_g              | Net linear force applied to club by hands        | +200 to +500+ N (Centripetal)|
| C_h (or M_H)     | Pure hand couple (resultant moment at mid-hands) | -5 to -30 N*m (Negative)    |
| r_{G/H} x F_g    | Moment of net grip force about club COM G        | +20 to +60+ N*m (Positive)  |
| M_G (Sum Mom)    | Total moment about club COM (= I_G * alpha)      | +10 to +40 N*m (Positive)   |
| tau_w            | Anatomical wrist joint torque (single equivalent)| -5 to -20 N*m (Negative)    |
| F_L, F_T         | Individual lead and trail hand contact forces    | Indeterminate from club ODE |
| M_bend           | Shaft elastic bending moment at handle           | -15 to -35 N*m (Forward bend)|
+---------------------------------------------------------------------------------------------------+
```

### 1.2 Reference-Point Transport Identity

For a rigid club with center of mass $G$ and grip reference point $H$ ($H$ may be grip butt $H_{\text{butt}}$, mid-hands $H_{\text{mid}}$, or wrist joint center $J_w$), the resultant moment transforms as:

$$\mathbf{M}_G = \mathbf{M}_H + (\mathbf{r}_H - \mathbf{r}_G) \times \mathbf{F}_g = \mathbf{M}_H - \mathbf{r}_{G/H} \times \mathbf{F}_g$$

$$\mathbf{M}_H = \mathbf{M}_G + \mathbf{r}_{G/H} \times \mathbf{F}_g$$

Where $\mathbf{r}_{G/H} = \mathbf{r}_G - \mathbf{r}_H$ is the position vector pointing from the grip point to the club center of mass along the shaft ($|\mathbf{r}_{G/H}| \approx 0.5$–$0.6$ m).

> **Crucial Sign Transformation:** Because $\mathbf{F}_g$ is dominated by the large centripetal pull directed from $G$ toward $H$ (inward along the shaft) and forward along the hand path, the vector product $\mathbf{r}_{G/H} \times \mathbf{F}_g$ produces a **large positive in-plane torque**. Consequently, even when the pure hand couple $\mathbf{M}_H$ is significantly negative (e.g., $-20$ N·m), $\mathbf{M}_G$ can easily remain positive (e.g., $-20 + 45 = +25$ N·m).

### 1.3 Coordinate Frame Conventions

```
+-------------------+----------------------------+---------------------------+---------------------------+
| System / Camp     | Alpha Axis (\alpha)        | Beta Axis (\beta)         | Gamma Axis (\gamma)       |
+-------------------+----------------------------+---------------------------+---------------------------+
| Camp A (Jacobs)   | Normal to clubface         | Along face / out the toe  | Down long axis of shaft   |
|                   | (In-plane bending/rotation)| (Out-of-plane / lead-lag) | (Face rotation / closure) |
+-------------------+----------------------------+---------------------------+---------------------------+
| Camp B (Tutelman) | In functional swing plane  | Out of swing plane        | About the shaft axis      |
|                   | (Uncocking / swing plane)  | (Lead / droop)            | (Torsion / squaring)      |
+-------------------+----------------------------+---------------------------+---------------------------+
| Kwon 3D (FSP)     | Normal to Functional Plane | In FSP, transverse        | Longitudinal along shaft  |
|                   | (In-plane rotation)        | (Plane deviation)         | (Shaft twist)             |
+-------------------+----------------------------+---------------------------+---------------------------+
| Fixed Global      | Fixed laboratory X         | Fixed laboratory Y        | Fixed laboratory Z        |
+-------------------+----------------------------+---------------------------+---------------------------+
```

### 1.4 Adjudication Status Definitions

- **Settled (Empirical):** Directly verified by peer-reviewed published kinematics, direct sensor measurements, and consensus mathematics.
- **Settled (Mathematical):** Direct consequence of Newton-Euler equations, coordinate transformation, or wrench reduction identities.
- **Definitional / Frame Artifact:** Dispute arose solely from conflicting coordinate systems, axis definitions, or conflating distinct physical quantities.
- **Measurement / Filtering Artifact:** Results affected or contaminated by signal processing (filter cutoff, edge effects, shock waves across impact).
- **Open Mechanism Question:** The empirical observation is accepted, but the precise partition of physical causes (muscle force-velocity vs. passive coupling vs. shaft dynamics) remains unsettled.
- **`[VERIFY]` Tag:** Identifies specific historical claims, webinar statements, proprietary numbers, or private group assertions requiring direct primary-source verification.

---

## 2. Master Claim Matrix: Summary Tables

### Table 1: Core Kinetic Sign & Magnitude Claims Near Impact

| Claim ID       | Core Assertion                                                                           | Claimant / Camp                                  | Physical Quantity & Reference Point                             | Frame / Convention              | Status / Resolution                                                                                                          |
| -------------- | ---------------------------------------------------------------------------------------- | ------------------------------------------------ | --------------------------------------------------------------- | ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| **CLM-SGN-01** | Golfer's hands apply positive alpha torque through impact                                | Camp A (Jacobs, Manzella)                        | Pure hand couple $\mathbf{C}_h$ at mid-hands                    | Club-fixed / Swing plane        | **Unverified - convention mapping required** [VERIFY webinars] _(Adjudicated by: Stage 5 Panel th_bb97958bf095, 2026-11-03)_ |
| **CLM-SGN-02** | Net alpha couple reverses negative 20–50 ms before impact in skilled swings              | Camp B (Kwon, MacKenzie, Tutelman, Sinclair)     | Pure hand couple $\mathbf{C}_h$ at mid-hands                    | Grip frame / Swing plane        | **Settled (Empirical & Mathematical)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_                                |
| **CLM-SGN-03** | Total alpha moment about club COM ($\mathbf{M}_G$) remains positive to impact            | Camp A (Manzella 2021) & Camp B (MacKenzie 2009) | Total moment $\mathbf{M}_G = I_G \boldsymbol{\alpha}$ about COM | Club principal axes / FSP       | **Settled (Empirical & Mathematical)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_                                |
| **CLM-SGN-04** | Trail hand exerts positive torque ("snapping") at release                                | Popular Instruction / Camp A                     | Right hand isolated couple / force $\mathbf{C}_R, \mathbf{F}_R$ | Hand anatomical axes            | **Unprovable / Closed-Loop Artifact** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_                                 |
| **CLM-SGN-05** | A +30 N·m pure force couple requires ~88.5 lbf opposed shear per hand (Box 3.1 geometry) | Olson (2020)                                     | Differential contact force $F_d$; force couple $C_{F,M}$        | Mid-hands ($s \approx 0.076$ m) | **Bounded Hypothesis (Static Grip Geometry)** _(Revised #5464; not impossibility proof)_                                     |
| **CLM-SGN-06** | Peak positive alpha torque occurs early in downswing, decaying to zero/negative          | Consensus (Camp A & Camp B)                      | Torque magnitude $\lvert\mathbf{M}_H(t)\rvert$                  | Grip frame                      | **Settled (Consensus)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_                                               |

---

### Table 2: Foundational Literature & Sample Interpretation Claims

| Claim ID       | Core Assertion                                                                           | Claimant / Camp                   | Physical Quantity & Reference Point        | Frame / Convention           | Status / Resolution                                                                                                             |
| -------------- | ---------------------------------------------------------------------------------------- | --------------------------------- | ------------------------------------------ | ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| **CLM-LIT-01** | Nesbit (2005) Figure 11 proves skilled golfers apply positive alpha at impact            | Camp A (Jacobs, Manzella)         | Alpha torque component in Fig 11           | Club-fixed frame             | **Refuted (Misreading of Source)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_                                       |
| **CLM-LIT-02** | Nesbit (2005) explicitly documents "free hinge" and negative torque for scratch golfer   | Camp B (Tutelman, Sinclair)       | Alpha torque & 3D components for Subject 4 | Club-fixed frame             | **Settled (Textual & Empirical Fact)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_                                   |
| **CLM-LIT-03** | Nesbit & McGinnis (2009) proves inward hub pull unconditionally increases clubhead speed | Golf Instructors / Camp A         | Hub path curvature & normal acceleration   | Planar 2D hub frame          | **Overgeneralized / Qualified** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_                                          |
| **CLM-LIT-04** | MacKenzie's 3D model is merely "2-1/2D" and invalid                                      | Camp A (Jacobs/Manzella critique) | Complete 3D inverse/forward dynamics       | 3D Grip-fixed frame          | **Refuted (Balen/MacKenzie Audit)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_                                      |
| **CLM-LIT-05** | Kwon 3D and 2D models yield identical negative-couple reversal timing                    | Kwon (cited via Tutelman 2018)    | In-plane couple $\tau_{\alpha}$ at grip    | Functional Swing Plane (FSP) | **Unverified - primary source check required (VRF-04b)** [VERIFY] _(Adjudicated by: Stage 5 Panel th_bb97958bf095, 2026-11-03)_ |
| **CLM-LIT-06** | Grober (2020) analytically derives negative couple from double pendulum physics          | Grober (2020 arXiv:2006.11778)    | Hinge torque $\tau_h$ balancing distal COM | 2D Planar Lagrangian frame   | **Settled (Mathematical Derivation)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_                                    |

---

### Table 3: Coordinate Frames, Reference Transport & Multi-Hand Mechanics

| Claim ID       | Core Assertion                                                                       | Claimant / Camp                    | Physical Quantity & Reference Point                                              | Frame / Convention             | Status / Resolution                                                                           |
| -------------- | ------------------------------------------------------------------------------------ | ---------------------------------- | -------------------------------------------------------------------------------- | ------------------------------ | --------------------------------------------------------------------------------------------- |
| **CLM-REF-01** | Shifting reference point from grip butt to COM flips moment sign                     | Olson (2022–2026), UpstreamDrift   | Moment transport: $\mathbf{M}_G = \mathbf{M}_H - \mathbf{r} \times \mathbf{F}_g$ | Rigid body wrench reduction    | **Settled (Mathematical Identity)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_    |
| **CLM-REF-02** | Conflation of pure couple $\mathbf{C}_h$ and COM moment $\mathbf{M}_G$ drove the war | Olson (2022), Manzella (2020–2022) | Distinction between $\mathbf{C}_h$ and $\mathbf{M}_G$                            | All frames                     | **Settled (Definitional Artifact)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_    |
| **CLM-REF-03** | Switching from fixed global to club-fixed frame inverts apparent torque signs        | Sinclair (2020), Tutelman (2018)   | Torque projection onto moving axes                                               | Global vs. Club-Fixed          | **Settled (Kinematic Artifact)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_       |
| **CLM-REF-04** | Two-hand closed kinematic chain makes individual hand forces indeterminate           | Olson (2022–2024, UpstreamDrift)   | Lead vs. Trail contact forces $\mathbf{F}_L, \mathbf{F}_T$                       | Two-hand closed loop           | **Settled (Rigid Mechanics Identity)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_ |
| **CLM-REF-05** | Wrist modeled as universal joint generates non-working constraint torques            | Olson (Jan 2025)                   | Constraint wrench $\mathbf{\lambda}^\top \mathbf{J} \dot{\mathbf{q}} = 0$        | Anatomical wrist joint (2-DOF) | **Settled (Kinematic Modeling)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_       |

---

### Table 4: Physical Mechanisms of Torque Reversal

| Claim ID       | Core Assertion                                                                                                                                                                                                                                                         | Claimant / Camp                          | Physical Quantity & Reference Point                                                                              | Frame / Convention                  | Status / Resolution                                                                                                                       |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------- | ----------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| **CLM-MCH-01** | Torque reversal is caused by muscle force-velocity concentric limits                                                                                                                                                                                                   | Nesbit (2005), Sprigings (2000)          | Hill-type muscle contractile velocity                                                                            | Forearm flexor/extensor units       | **Supported / Partial Mechanism** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_                                                  |
| **CLM-MCH-02** | Reversal is purely an interaction-force reaction in a linked system                                                                                                                                                                                                    | Putnam (1991/1993), Grober (2020), Olson | Coriolis and centrifugal coupling terms                                                                          | Multi-body equations of motion      | **Settled (Sufficient Mechanism)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_                                                 |
| **CLM-MCH-03** | Flexible-shaft strain energy can produce **retarding** grip couples via rebound loads; magnitude is model- and scenario-dependent                                                                                                                                      | Olson (Dec 2023), Tutelman (2018)        | Elastic restoring moment $\mathbf{M}_{\text{bend}}$; interface resultant vs. hypothetical $-sF$ scalings         | Flexible shaft models               | **Qualified (Mechanism Plausible; Magnitude Scenario-Dependent)** _(Revised #5463)_                                                       |
| **CLM-MCH-04** | Pointwise **wrist-command-off** persistence: at $t=0.2151\text{ s}$ on the bundled WSCG trajectory, $\lvert C_{\alpha,\text{ZTCF}}\rvert/\lvert C_{\alpha,\text{BASE}}\rvert=\mathbf{86.04\%}$ (same-state **modeled** magnitude ratio; **not** measured muscle share) | Olson (2022, 2026 UpstreamDrift)         | ZTCF vs BASE couple (`alpha_war_calculations.json`; `generation_provenance.wscg_input_sha256`; audit `938df10a`) | Two-hand constrained **simulation** | **Qualified (Model-Scenario Diagnostic)** _(ZTCF torque-cut on project planar WSCG bundle; not a physiological relaxed-grip field trial)_ |

---

### Table 5: Measurement, Signal Processing & Sensor Evidence

| Claim ID       | Core Assertion                                                                     | Claimant / Camp                   | Physical Quantity & Reference Point                                                 | Frame / Convention          | Status / Resolution                                                                             |
| -------------- | ---------------------------------------------------------------------------------- | --------------------------------- | ----------------------------------------------------------------------------------- | --------------------------- | ----------------------------------------------------------------------------------------------- |
| **CLM-DAT-01** | Direct instrumented-grip sensors confirm negative couple of -10 N·m                | Koike et al. (2006, 2016)         | Measured handle strain/load cell wrench                                             | Physical grip coordinates   | **Settled (Empirical Evidence)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_         |
| **CLM-DAT-02** | Low-pass filter cutoff (<15 Hz) smooths impact discontinuity into downswing        | Methodological Consensus / Camp A | Filter frequency response $H(f)$                                                    | Time-domain filtering       | **Valid Risk / Methodological Artifact** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_ |
| **CLM-DAT-03** | Aerodynamic drag on driver head accounts for 9–10 N·m of negative moment           | Olson (May 2020)                  | Aerodynamic force moment $\mathbf{r}_{\text{aero}} \times \mathbf{F}_{\text{drag}}$ | Clubhead center of pressure | **Settled (Physical Correction)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_        |
| **CLM-DAT-04** | Post-impact visual evidence (follow-through) is valid proof of pre-impact kinetics | Popular Coaching / Camp A         | High-speed photography / visual shaft bend                                          | Post-impact visual frame    | **Refuted (Physical Inadmissibility)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_   |

---

### Table 6: Motor Control, Counterfactual Optimization & Coaching

| Claim ID       | Core Assertion                                                                     | Claimant / Camp                       | Physical Quantity & Reference Point        | Frame / Convention            | Status / Resolution                                                                           |
| -------------- | ---------------------------------------------------------------------------------- | ------------------------------------- | ------------------------------------------ | ----------------------------- | --------------------------------------------------------------------------------------------- |
| **CLM-CCH-01** | "Coasting through impact" / "Freewheeling" is optimal for delivery consistency     | Olson (Dec 2023), Bobby Jones         | Motor control schedule / torque derivative | Stochastic trajectory control | **Open Coaching Hypothesis** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_           |
| **CLM-CCH-02** | Active distal driving ("pushing through impact") enhances compression and speed    | Camp A Instructors (Jacobs, Manzella) | Commanded muscular joint torque            | Neuromuscular intention       | **Disputed / Biomechanically Unsound** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_ |
| **CLM-CCH-03** | Restraining distal torque schedule (`early_restrain`) improves tail clubhead speed | UpstreamDrift (Ch 13 / Ch 06d)        | Nondominated multi-objective schedule      | Planar moving-base model      | **Settled (Model Verification)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_       |
| **CLM-CCH-04** | Golfer subjective feel is diametrically opposed to measured joint kinetics         | Olson (2020–2024), Croker (2019)      | Perceptual effort vs. Newton-Euler wrench  | Sensorimotor integration      | **Settled (Motor Learning Principle)** _(Adjudicated by: Thesis Review Audit v1, 2026-11-03)_ |

---

## 3. Detailed Claim-by-Claim Adjudication Dossier

```
====================================================================================================
CLAIM DOSSIER: CORE KINETIC SIGN & MAGNITUDE CLAIMS
====================================================================================================
```

### Claim CLM-SGN-01: Net Alpha Torque at Impact is Positive in Skilled Swings

1. **Claim Statement:**
   In skilled golf swings, the golfer's hands actively exert a net positive in-plane torque ("alpha torque") on the club through the ball impact zone, continuously adding forward angular acceleration to the clubhead until contact.
2. **Claimant / Camp:**
   Camp A: Michael Jacobs, Brian Manzella, Jacobs 3D coaching narrative (2014–2020).
3. **Physical Quantity & Reference Point:**
   Colloquially claimed as "golfer-applied alpha torque." Rigorously evaluated as the pure hand couple $\mathbf{C}_h = \mathbf{M}_H$ about the mid-hands grip point $H_{\text{mid}}$.
4. **Coordinate Frame & Sign Convention:**
   Club-fixed coordinate system where the positive alpha axis is normal to the clubface pointing forward in the swing direction (positive rotates the clubhead forward, uncocking the wrists).
5. **Evidence / Basis Cited:**
   - Visual interpretation of Nesbit & Serrano (2005) Figure 11 (two of four subjects ending with positive alpha torque curves).
   - Proprietary Jacobs 3D motion capture inverse-dynamics software graphs.
   - Kinesthetic intuition of players and instructors who "feel" hard hitting with the hands/arms through the ball.
6. **Technical Assessment & Resolution Status:**
   **Unverified - convention mapping required.** _(Adjudicated by: Stage 5 Panel th_bb97958bf095, 2026-11-03)_  
   While published peer-reviewed inverse-dynamics studies (MacKenzie, Kwon) and direct grip sensor measurements (Koike et al.) report a negative mid-hands couple $\mathbf{C}_h$ ($-5$ to $-30$ N·m) near impact in skilled swings, whether Camp A's positive curves reflect a reference-point transport ($\mathbf{M}_G$ vs. $\mathbf{C}_h$), a club-fixed frame rotation, or filter smoothing cannot be treated as settled without an explicit convention mapping against Jacobs 3D's proprietary definitions.  
   _[VERIFY]:_ Access to archived Jacobs 3D webinar graphs is required to verify the exact mathematical definition implemented in their software (whether their "alpha torque" is $\mathbf{M}_H$, $\mathbf{M}_G$, or an off-center pivot moment).

---

### Claim CLM-SGN-02: Pure Hand Couple Reverses to Negative Prior to Impact in Skilled Swings ("Free Hinge")

1. **Claim Statement:**
   In skilled full golf swings, the in-plane couple applied by the hands to the club passes through zero and reverses to a negative value approximately 20 to 50 milliseconds prior to ball impact. The hands resist or drag behind the club's rotation, and the club unhinges like a free hinge powered by momentum and centripetal force.
2. **Claimant / Camp:**
   Camp B: Steven M. Nesbit (textual analysis, 2005), Sasho MacKenzie (2009, 2020), Young-Hoo Kwon (2012–2020), Dave Tutelman (2018), Jon Sinclair (2020), Robert D. Grober (2020), Dieter Olson (2020–2026).
3. **Physical Quantity & Reference Point:**
   Pure resultant hand couple $\mathbf{C}_h$ (or wrist joint torque $\tau_w$ in 2D planar reductions) evaluated at the grip mid-point $H_{\text{mid}}$ or distal forearm boundary.
4. **Coordinate Frame & Sign Convention:**
   Grip coordinate frame / Functional Swing Plane (FSP) frame. Negative sign indicates a torque vector opposing the forward rotational uncocking of the club ($\mathbf{C}_h \cdot \boldsymbol{\omega}_c < 0$).
5. **Evidence / Basis Cited:**
   - Nesbit & Serrano (2005) Subject 4 (scratch player, highest clubhead speed) data and textual description (p. 528).
   - MacKenzie & Sprigings (2009) 3D forward/inverse dynamics models; MacKenzie (2020 Vimeo `3dkineticsgripframe`) showing couple dropping to $-15$ to $-20$ N·m starting ~40 ms pre-impact.
   - Kwon 3D full-body driver models (reversal ~25 ms before impact).
   - Koike et al. (2006, 2016) direct strain-gauge measurements showing $-10$ N·m couple at impact.
   - Grober (2020 arXiv) analytical double-pendulum derivation.
   - UpstreamDrift MATLAB/Simulink multi-body simulation runs.
6. **Technical Assessment & Resolution Status:**
   **Settled (Empirical & Mathematical Consensus).**  
   The negative couple reversal in skilled swings is an undeniable physical and biomechanical reality across all valid inverse-dynamics and experimental pipelines.

---

### Claim CLM-SGN-03: Total Alpha Moment About the Club Center of Mass ($\mathbf{M}_G$) Remains Positive Through Impact

1. **Claim Statement:**
   The total in-plane moment acting on the club evaluated about its center of mass ($G$)—representing the net rate of change of angular momentum $I_G \boldsymbol{\alpha}$—remains positive up to or through impact in many skilled swings, even while the hand couple is negative.
2. **Claimant / Camp:**
   Both Camps: Formulated explicitly by Brian Manzella and Michael Jacobs in Post Modern Golf (July 2020, March 2021) as "Alpha Sum of the Moments"; independently documented by Sasho MacKenzie (2009, 2020), Dave Tutelman (2018), and Dieter Olson (2022).
3. **Physical Quantity & Reference Point:**
   Total resultant moment $\mathbf{M}_G = \mathbf{C}_h + \mathbf{r}_{G/H} \times \mathbf{F}_g = I_G \boldsymbol{\alpha}$ about the club center of mass $G$.
4. **Coordinate Frame & Sign Convention:**
   Club principal axis frame or swing plane normal. Positive indicates net angular acceleration of the clubhead toward the ball ($\dot{\omega}_c > 0$).
5. **Evidence / Basis Cited:**
   - Moment transport mathematics: $\mathbf{F}_g \approx 200$–$500$ N acting at lever arm $r \approx 0.5$ m creates $+30$ to $+60$ N·m, exceeding the $-15$ to $-25$ N·m hand couple.
   - MacKenzie (2020 Vimeo) showing one elite major champion whose total moment remains positive right up to impact while the couple is $-20$ N·m.
   - Manzella (March 12, 2021 PMG post: "The War Summed Up in One Graph").
6. **Technical Assessment & Resolution Status:**
   **Settled (Mathematical and Empirical Fact).**  
   This claim is mathematically true and accounts for the primary point of confusion in the Alpha War. The total moment about $G$ is driven positive by the enormous linear grip force levered across the center of mass, completely decoupling $\mathbf{M}_G$ from the sign of the muscular grip couple $\mathbf{C}_h$.

---

### Claim CLM-SGN-04: Trail Hand "Snapping" or Flexing in Photos Demonstrates Net Positive Hand Torque

1. **Claim Statement:**
   Visual evidence of the trail wrist, hand, or bicep flexing vigorously through impact (or the trail hand snapping forward when a club slips out of the hands in the rain) proves that the golfer's hands are exerting positive alpha torque on the club.
2. **Claimant / Camp:**
   Camp A / Popular Instruction: Matthew Rose (Palmer photo analysis), popular coaching interpretations, video analysis of the "rain release" swing (Jan 2024).
3. **Physical Quantity & Reference Point:**
   Isolated right-hand contact wrench $(\mathbf{F}_R, \mathbf{C}_R)$ vs. net handle wrench $(\mathbf{F}_g, \mathbf{C}_h)$.
4. **Coordinate Frame & Sign Convention:**
   Anatomical joint axes (right wrist flexion/extension).
5. **Evidence / Basis Cited:**
   - Photographs of Arnold Palmer flexing his right arm/wrist into impact.
   - High-speed video of a golfer accidentally releasing a club in wet conditions, where the right hand rapidly snaps into flexion once the club slips free.
6. **Technical Assessment & Resolution Status:**
   **Refuted / Closed-Loop Indeterminacy Artifact.**  
   In a closed two-hand kinematic loop, the motion of the club is governed strictly by the _net_ wrench. An active right-hand forward push can be completely resisted or overpowered by the lead hand pulling back (or by the club's inertia and shaft rebound), resulting in a net negative couple. Furthermore, when the club slips free in the rain, releasing the constraint reaction force allows the compressed right-wrist musculature to accelerate the unburdened hand forward—which proves that prior to release, the club was pushing _backward_ against the hand (Newton's Third Law), directly confirming a negative reaction couple on the hands!

---

### Claim CLM-SGN-05: +30 N·m Pure Force Couple vs. Opposed Hand Shear (Box 3.1 Geometry)

1. **Claim Statement:**
   Applying a **force-generated** in-plane couple of $+30$ N·m through opposed transverse shear alone (zero common mode, zero free wrist torque) requires differential shear $|F_{d,y}| \approx 394$ N and **equal** $\approx 88.5$ lbf per hand—not half the differential magnitude.
2. **Claimant / Camp:**
   Dieter Olson (Golf Biomechanists, May 16, 2020 post).
3. **Physical Quantity & Reference Point:**
   Differential contact force $F_{d,y} = \tfrac{1}{2}(F_{L,y} - F_{T,y})$ with $C_{F,M} = -s F_{d,y}$ at mid-hands ($s = 0.0762$ m).
4. **Coordinate Frame & Sign Convention:**
   Planar grip couple mechanics (Box 3.1).
5. **Evidence / Basis Cited:**
   - Static moment equilibrium under pure force-couple assumptions: $|F_{d,y}| = |C_{F,M}|/s$.
   - Olson static-hold anecdote (~28 N·m) as ergonomic context, not a dynamic proof.
   - Hill-type force–velocity limits cited only under CLM-MCH-01 with explicit $\omega_{\text{rel}}$ and validated parameters—not by substituting club $\omega$ alone.
6. **Technical Assessment & Resolution Status:**
   **Bounded Hypothesis (Static Grip Geometry).**  
   Per-hand shear magnitudes follow Box 3.1 algebra; dynamic impossibility of $>+30$ N·m is **not** settled without instrumented capacity data. See `research/alpha-war/calcs/alpha_war_hand_force_bounds.py` (#5464).

---

```
====================================================================================================
CLAIM DOSSIER: FOUNDATIONAL LITERATURE & SAMPLE CLAIMS
====================================================================================================
```

### Claim CLM-LIT-01: Nesbit (2005) Figure 11 Proves Skilled Golfers Apply Positive Alpha at Impact

1. **Claim Statement:**
   Steven M. Nesbit's seminal 2005 paper ("Work and Power Analysis of the Golf Swing") demonstrated that elite golfers apply positive alpha torque at impact, providing scientific proof for the positive-alpha position.
2. **Claimant / Camp:**
   Camp A: Michael Jacobs, Brian Manzella (2014–2020 debates).
3. **Physical Quantity & Reference Point:**
   Alpha torque curve plotted in Figure 11 of Nesbit & Serrano (2005).
4. **Coordinate Frame & Sign Convention:**
   Club-fixed coordinate system.
5. **Evidence / Basis Cited:**
   Visual inspection of Figure 11, where two of the four graphed subjects show curves ending in positive territory at impact.
6. **Technical Assessment & Resolution Status:**
   **Refuted (Misrepresentation of Primary Literature).**  
   Nesbit & Serrano (2005) analyzed a non-homogeneous sample of four amateur golfers with handicaps of 0 (scratch), 5, 13, and 18. Figure 11 shows:
   - Subject 1 (Handicap 5): Positive alpha torque (~+15 N·m).
   - Subject 2 (Handicap 13): Positive alpha torque (~+22 N·m).
   - Subject 3 (Handicap 18): Near zero alpha torque (~0 N·m).
   - Subject 4 (Handicap 0 / Scratch): **Decidedly negative alpha torque (~$-22$ N·m)**.  
     The scratch golfer—who generated the highest clubhead speed (109 mph, 5 mph faster than any other subject)—was the _only_ golfer exhibiting substantial negative alpha torque. Existence of positive torque in mid-to-high handicappers does not establish it as a hallmark of skilled performance.

---

### Claim CLM-LIT-02: Nesbit (2005) Text Explicitly Validates the "Free Hinge" Model for the Scratch Golfer

1. **Claim Statement:**
   The textual analysis of Nesbit & Serrano (2005) explicitly states that in the scratch golfer (Subject 4), all torque components pass through zero prior to impact, the wrists approximate a "free hinge," and negative work is done on the club by the wrists.
2. **Claimant / Camp:**
   Steven M. Nesbit (2005); cited by Dave Tutelman (2018, 2020), Jon Sinclair (2020), Dieter Olson (2022).
3. **Physical Quantity & Reference Point:**
   Tri-axial wrist torque components and rotational work at the grip interface.
4. **Coordinate Frame & Sign Convention:**
   Club-fixed orthogonal axes.
5. **Evidence / Basis Cited:**
   Verbatim text from Nesbit & Serrano (2005, p. 528):
   > _"The torques about all three axes pass through zero prior to impact for Subject 4... the wrists approximate a free hinge with the golfer merely holding on as momentum carries the club... all torque components have reversed, doing negative work because the wrists cannot keep up with the club's rotational speed."_
6. **Technical Assessment & Resolution Status:**
   **Settled (Historical and Textual Fact).**  
   The founding document of modern 3D golf kinetics explicitly authored and championed the "free hinge" negative-torque paradigm for high-speed skilled swings.

---

### Claim CLM-LIT-03: Nesbit & McGinnis (2009) Proves Inward Hub Pull Unconditionally Accelerates the Clubhead

1. **Claim Statement:**
   Nesbit & McGinnis (2009) proved that pulling the hub path inward sharply in the late downswing is an independent, universally optimal mechanism for maximizing clubhead speed.
2. **Claimant / Camp:**
   Golf instruction community; widely cited in Camp A coaching materials.
3. **Physical Quantity & Reference Point:**
   Hub path radius of curvature, normal hub acceleration, and hand-path kinetics.
4. **Coordinate Frame & Sign Convention:**
   Planar 2D hub path coordinate frame (tangential and normal directions).
5. **Evidence / Basis Cited:**
   Constrained numerical optimization of four subject swings in Nesbit & McGinnis (2009, _JSSM_).
6. **Technical Assessment & Resolution Status:**
   **Qualified / Overgeneralized.**  
   As audited in the technical reviews (`moving-base-review.md`, PD-CLAIM-027/028):
   - The optimization altered the hand path and the club uncocking trajectory **jointly**, within subject-specific bounds derived from single selected swings of four subjects.
   - It did not isolate an uncoupled inward pull intervention holding everything else constant.
   - Re-analysis shows that while parametric hub acceleration can enhance energy transfer via parametric excitation, human neuromuscular limits and hand-path geometries make this a subject-specific coordination strategy, not a universal prescription.

---

### Claim CLM-LIT-04: MacKenzie's 3D Kinetics Model is Merely "2-1/2D" and Fails to Capture 3D Torque

1. **Claim Statement:**
   Sasho MacKenzie's published inverse-dynamics and forward-dynamics models are "only 2-1/2D" and therefore cannot accurately compute 3D club torque components like alpha and beta.
2. **Claimant / Camp:**
   Camp A: Michael Jacobs, Brian Manzella (in Golf Biomechanists and Post Modern Golf debates, 2015–2020).
3. **Physical Quantity & Reference Point:**
   Full 6-DOF wrench computation at the club grip.
4. **Coordinate Frame & Sign Convention:**
   Grip-fixed 3D coordinate system.
5. **Evidence / Basis Cited:**
   Informal critique regarding planar swing approximations.
6. **Technical Assessment & Resolution Status:**
   **Refuted.**  
   Independent mathematical audit by biomechanist Teague Balen (May 2020) and published equations in MacKenzie & Sprigings (2009) confirmed that MacKenzie's formulation is a complete, rigorous 3-dimensional Newton-Euler implementation using full 3D transformation matrices. The dismissal was an unfounded rhetorical tactic.

---

### Claim CLM-LIT-06: Grober (2020) Derives Negative Couple from Pure Double-Pendulum Physics

1. **Claim Statement:**
   In a classic double pendulum modeling the golf swing, the distal hinge torque _must_ reverse negative near impact to balance the linear inertia of the club's accelerating center of mass, proving the negative couple is a fundamental feature of linked-system mechanics.
2. **Claimant / Camp:**
   Robert D. Grober (June 2020, arXiv:2006.11778, "Forces and Torques Near to Impact in the Golf Swing").
3. **Physical Quantity & Reference Point:**
   Distal hinge torque $\tau_h$ acting between arm and club.
4. **Coordinate Frame & Sign Convention:**
   Planar 2D Lagrangian generalized coordinates $(\theta_1, \theta_2)$.
5. **Evidence / Basis Cited:**
   Closed-form derivation of the equations of motion for a double pendulum driven to replicate realistic kinematic trajectories of the golf swing.
6. **Technical Assessment & Resolution Status:**
   **Settled (Mathematical Derivation).**  
   Grober's derivation provides independent first-principles proof that when the distal link reaches high angular velocity, sustaining forward angular acceleration while its pivot moves along a curved path requires a negative reaction torque at the hinge unless an unrealistic external force is applied.  
   _[VERIFY]:_ Distinguish Grober's arXiv theoretical calculation from his separate MEMS/accelerometer experimental patents.

---

```
====================================================================================================
CLAIM DOSSIER: COORDINATE FRAMES, TRANSPORT & MULTI-HAND MECHANICS
====================================================================================================
```

### Claim CLM-REF-01: Moment Reference Point Transport Flips the Sign of Reported Torque

1. **Claim Statement:**
   For the identical physical force-and-couple system acting on a golf club at impact, reporting the moment about the grip butt ($H_{\text{butt}}$) yields a negative value, while reporting the moment about the club center of mass ($G$) yields a positive value.
2. **Claimant / Camp:**
   Dieter Olson (2022–2026), Dave Tutelman (2018), UpstreamDrift Companion Chapter 13.
3. **Physical Quantity & Reference Point:**
   Rigid body moment transport: $\mathbf{M}_G = \mathbf{M}_H - \mathbf{r}_{G/H} \times \mathbf{F}_g$.
4. **Coordinate Frame & Sign Convention:**
   Declared common inertial frame or swing plane normal.
5. **Evidence / Basis Cited:**
   Standard classical mechanics identity. Verified in `ch13_negative_torque.qmd` with manufactured numerical test:
   - Grip point $H$: $\mathbf{r} = (0, 1, 0)$ m, $\mathbf{v}_H = (2, 0, 0)$ m/s, $\boldsymbol{\omega}_c = (0, 0, 3)$ rad/s.
   - Force $\mathbf{F} = (10, 0, 0)$ N, Moment $\mathbf{M}_H = (0, 0, -2)$ N·m.
   - Result at COM $G$: $\mathbf{M}_G = (0, 0, +8)$ N·m.
   - Total mechanical power is invariant ($+14$ W), but the moment component flips from $-2$ N·m to $+8$ N·m!
6. **Technical Assessment & Resolution Status:**
   **Settled (Rigorous Mathematical Proof).**  
   Moment sign is fundamentally reference-point dependent for any non-zero net force. Neglecting to specify the moment center renders any sign claim meaningless.

---

### Claim CLM-REF-02: Conflation of Grip Couple $\mathbf{C}_h$ and COM Moment $\mathbf{M}_G$ Was the Core Cause of the Alpha War

1. **Claim Statement:**
   The entire 10-year Alpha War was fundamentally a semantic and definitional error caused by Camp A measuring or discussing the total moment about the COM ($\mathbf{M}_G$, "Alpha Sum of the Moments"), while Camp B was measuring the pure hand couple ($\mathbf{C}_h$, "Wrist Torque").
2. **Claimant / Camp:**
   Brian Manzella (PMG, Aug 9, 2020 & March 12, 2021); Dieter Olson (Golf Biomechanists, 2022); Dave Tutelman (2018).
3. **Physical Quantity & Reference Point:**
   $\mathbf{C}_h$ (at hands) versus $\mathbf{M}_G$ (at club COM).
4. **Coordinate Frame & Sign Convention:**
   In-plane rotational axis.
5. **Evidence / Basis Cited:**
   - Post Modern Golf archive: Manzella's graphics defining "Alpha Torque" as applied torque and "Alpha Sum of the Moments" as total rotational effect.
   - March 12, 2021 PMG post: Manzella explicitly states: "The war is summed up in this one graph: one side is plotting one line [the couple], and we are plotting the other [the sum of the moments]."
6. **Technical Assessment & Resolution Status:**
   **Settled (Definitional Artifact).**  
   Once the two quantities are differentiated, 90% of the apparent factual conflict dissolves. The residual conflict is purely whether the couple $\mathbf{C}_h$ alone can ever be positive in skilled swings (settled: no) and how to coach release.

---

### Claim CLM-REF-04: Closed-Loop Mechanics Precludes Inferring Individual Hand Contributions from Club Kinetics

1. **Claim Statement:**
   Because two hands grasp the club simultaneously, forming an indeterminate closed kinematic loop with the handle, motion-capture inverse dynamics on the club can only measure the _net_ wrench $(\mathbf{F}_g, \mathbf{C}_h)$. It is physically impossible to determine whether the lead or trail hand is pushing or pulling without independent sensors on each hand.
2. **Claimant / Camp:**
   Dieter Olson (Golf Biomechanists, Jan 27, 2024 post; UpstreamDrift Chapter 5/13).
3. **Physical Quantity & Reference Point:**
   Individual contact wrenches $(\mathbf{F}_L, \mathbf{M}_L)$ and $(\mathbf{F}_T, \mathbf{M}_T)$ vs. net wrench $(\mathbf{F}_g, \mathbf{M}_H)$.
4. **Coordinate Frame & Sign Convention:**
   Dual-contact multi-body boundary.
5. **Evidence / Basis Cited:**
   - Newton-Euler boundary equations:
     $$\mathbf{F}_g = \mathbf{F}_L + \mathbf{F}_T$$
     $$\mathbf{M}_H = \mathbf{M}_L + \mathbf{M}_T + (\mathbf{r}_L - \mathbf{r}_H) \times \mathbf{F}_L + (\mathbf{r}_T - \mathbf{r}_H) \times \mathbf{F}_T$$
     Infinitely many combinations of $\mathbf{F}_L$ and $\mathbf{F}_T$ yield the identical $\mathbf{F}_g$ and $\mathbf{M}_H$.
6. **Technical Assessment & Resolution Status:**
   **Settled (Classical Multi-Body Mechanics).**  
   Any coaching assertion that "the right hand is pushing" based solely on clubhead motion or net torque graphs is an unsubstantiated inference.

---

### Claim CLM-REF-05: Wrist Modeled as Universal Joint Generates Non-Working Constraint Torques

1. **Claim Statement:**
   The human wrist functions kinematically as a 2-DOF universal joint (flexion/extension and radial/ulnar deviation) rather than a 3-DOF spherical joint. Driving two axes induces non-working internal constraint torques on the third axis that transmit forces efficiently without performing joint work.
2. **Claimant / Camp:**
   Dieter Olson (Golf Biomechanists, Jan 7, 2025 post).
3. **Physical Quantity & Reference Point:**
   Orthogonal constraint wrench $\boldsymbol{\lambda}^\top \mathbf{J} \dot{\mathbf{q}} = 0$ at the wrist joint interface.
4. **Coordinate Frame & Sign Convention:**
   Non-orthogonal anatomical wrist joint coordinate system.
5. **Evidence / Basis Cited:**
   - Multibody constrained dynamics theory (Modern Robotics, Lynch & Park).
   - Olson's two-rod pendulum simulation (Instagram Post 888) showing induced torque arising purely from universal-joint kinematics.
   - Grip geometry deduction: placing the grip deep in the fingers aligns constraint torques with the high-inertia alpha plane, whereas palmar grips route constraint torques into shaft twist (gamma).
6. **Technical Assessment & Resolution Status:**
   **Settled (Theoretical Kinematics) / Open Experimental Verification.**  
   The mathematical derivation of universal joint constraint torques is sound. Controlled empirical testing varying grip geometry and measuring face angle dispersion is required to validate the coaching corollary.

---

```
====================================================================================================
CLAIM DOSSIER: PHYSICAL MECHANISMS OF TORQUE REVERSAL
====================================================================================================
```

### Claim CLM-MCH-01: Reversal is Caused by Muscle Force-Velocity Limits (Concentric Overrun)

1. **Claim Statement:**
   The primary reason hand torque reverses negative prior to impact is physiological: the club's uncocking angular velocity (>1500–2000 deg/s) exceeds the maximum shortening velocity of the wrist flexor/extensor muscles, preventing them from applying positive force and turning them into passive viscous dampers.
2. **Claimant / Camp:**
   Steven M. Nesbit (2005), Sasho MacKenzie & Sprigings (2000, 2009), Dave Tutelman (2018).
3. **Physical Quantity & Reference Point:**
   Muscle-tendon unit contractile velocity $v_{\text{ce}}$ and force $F_{\text{ce}}$ governed by Hill's equation:
   $$(F + a)(v + b) = (F_0 + a)b$$
4. **Coordinate Frame & Sign Convention:**
   Anatomical wrist joint rotation.
5. **Evidence / Basis Cited:**
   Hill-type muscle modeling in forward-dynamics simulations (Sprigings & MacKenzie 2000); known physiological limits where active torque drops to zero as contraction velocity approaches $v_{\max}$.
6. **Technical Assessment & Resolution Status:**
   **Supported / Incomplete Mechanism.**  
   Force-velocity limits explain why muscles _cannot maintain_ high positive torque, but they do not fully explain why the torque actively turns _substantially negative_ ($-15$ to $-30$ N·m), which requires positive resistive load from interaction forces or elastic shaft rebound.

---

### Claim CLM-MCH-02: Reversal is Explained by Interaction Forces in a Linked System (Putnam Framework)

1. **Claim Statement:**
   The negative couple at impact is primarily a passive mechanical phenomenon arising from dynamic interaction forces between linked segments (Putnam 1991/1993 framework). Accelerating the arms and hands inward naturally induces an opposing reactive moment on the distal club.
2. **Claimant / Camp:**
   Dieter Olson (Golf Biomechanists, Sep 26, 2022; Oct 8, 2022; Aug 11, 2026); Robert D. Grober (2020); Carol Putnam (1991, 1993 foundational theory).
3. **Physical Quantity & Reference Point:**
   Equations of motion interaction terms: $\mathbf{M}_{\text{interaction}} = \mathbf{M}_{\text{Coriolis}} + \mathbf{M}_{\text{centrifugal}} + \mathbf{M}_{\text{linear accel}}$.
4. **Coordinate Frame & Sign Convention:**
   Multibody linked segment frames.
5. **Evidence / Basis Cited:**
   - Putnam (1991, 1993) segment interaction torque decompositions in throwing/striking.
   - Grober (2020) Lagrangian double-pendulum equations.
   - Olson's forward-dynamics MATLAB/Simulink linked model (Oct 8, 2022): rotating the proximal arm at 500 deg/s with **zero applied wrist torque** produces a passive push/pull alpha couple transition to negative at $t \approx 0.17$ s.
6. **Technical Assessment & Resolution Status:**
   **Settled (Sufficient Mechanical Mechanism).**  
   Rigorous multibody dynamics proves that zero commanded torque produces a pronounced negative interaction couple. Active muscle driving is not required to create the observed kinetics.

---

### Claim CLM-MCH-03: Shaft Deflection and Elastic Rebound as a Grip-Couple Mechanism

1. **Claim Statement:**
   Flexible shafts store bending strain energy that can unload near impact, producing **large** grip contact loads and a **retarding** contribution to the net hand couple in some models and swings. A **hypothetical** bookkeeping row ($11^\circ$, $\sim 460\text{–}470\text{ N}$ opposed shear, $-sF$ couple) is **not** interchangeable with the matched reduced-order rollout interface force in `alpha_war_calculations.json` (#5463) and does **not**, by itself, prove universal ``overwhelming'' dominance or a guaranteed net couple sign.
2. **Claimant / Camp:**
   Dieter Olson (Golf Biomechanists, Dec 21, 2023 post); Dave Tutelman (2018).
3. **Physical Quantity & Reference Point:**
   Elastic restoring moment $\mathbf{M}_{\text{bend}} = E I \kappa$ at the shaft butt transmitting differential forces to lead/trail hands; bilateral net wrench must avoid double-counting reactions already inside a full forward model.
4. **Coordinate Frame & Sign Convention:**
   Club shaft coordinate frame (in-plane lead/lag bending).
5. **Evidence / Basis Cited:**
   - Olson's 12-segment flexible shaft model in MATLAB (Dec 21, 2023):
     - Configured at impact position with 11° total lead deflection.
     - Commanded input: $+10$ N·m positive right-wrist muscular torque.
     - **Illustrative** opposed-hand force magnitude $\sim 460\text{–}470\text{ N}$ with a scalar $-sF$ couple $\approx -35\text{ N·m}$ used in forum-era bookkeeping—requires full beam/contact derivation to stand as an independent empirical prediction.
     - Identical rigid-shaft model with $+10$ N·m input yielded a net couple of $+9.2$ N·m in that same MATLAB scenario (contrast of flexible vs. rigid **in that model**, not a population proof).
   - High-speed phantom cameras universally documenting forward shaft bend prior to impact.
6. **Technical Assessment & Resolution Status:**
   **Qualified (Mechanism Plausible; Magnitude Scenario-Dependent).**  
   Shaft elasticity is a **credible** contributor to late-downswing grip kinetics, but headline scalars must be tied to stated $EI$, boundary conditions, and the net wrench budget—see Study 6, Table 7.10 vs. Table 7.11 separation (#5463).

---

```
====================================================================================================
CLAIM DOSSIER: MEASUREMENT, FILTERING & SENSOR EVIDENCE
====================================================================================================
```

### Claim CLM-DAT-01: Direct Instrumented Grip Sensors Measure Negative In-Plane Couple at Impact

1. **Claim Statement:**
   Direct, physical measurement of forces and torques at the hands-club interface using multi-axis strain-gauge load cells confirms that the in-plane hand couple drops negative 30–50 ms before impact, reaching approximately $-10$ N·m at contact.
2. **Claimant / Camp:**
   Koike et al. (2006, 2016); cited by Dave Tutelman (2018).
3. **Physical Quantity & Reference Point:**
   Measured contact wrench directly recorded by piezoelectric / strain-gauge sensors embedded in an instrumented club handle.
4. **Coordinate Frame & Sign Convention:**
   Sensor coordinate frame aligned with club shaft and grip.
5. **Evidence / Basis Cited:**
   - Koike et al. (2006), "An Instrumented Grip Handle for Golf Clubs," _Engineering of Sport 6_.
   - Replication in 2016 study.
   - Shows trail hand ceases forward pushing well before impact; lead hand pulls back; net couple crosses zero at ~40 ms pre-impact and reaches $-10$ N·m.
6. **Technical Assessment & Resolution Status:**
   **Settled (Direct Empirical Proof).**  
   Direct physical sensor measurements eliminate any possibility that the negative couple is merely an artifact of motion-capture camera noise, numerical differentiation, or rigid-body modeling assumptions.

---

### Claim CLM-DAT-02: Low-Pass Filtering Across Impact Distorts Pre-Impact Torque Calculations

1. **Claim Statement:**
   Applying standard bidirectional low-pass Butterworth filters (e.g., 10–20 Hz cutoff) across the violent shock of ball impact (which produces accelerations of 2000+ g) smears the post-impact deceleration backward in time, artificially creating or exaggerating the pre-impact negative torque reading.
2. **Claimant / Camp:**
   Camp A critiques of Camp B; biomechanics signal processing literature.
3. **Physical Quantity & Reference Point:**
   Filtered marker trajectories $\hat{x}(t)$ and resulting angular acceleration $\boldsymbol{\alpha}(t) = \ddot{\theta}(t)$.
4. **Coordinate Frame & Sign Convention:**
   Time-series frequency domain filtering.
5. **Evidence / Basis Cited:**
   Signal processing theory: infinite impulse response (IIR) and zero-phase Butterworth filters have non-local impulse responses that propagate transient shock discontinuities backward by $1.5 / f_c$ seconds (~50–100 ms for a 15 Hz filter).
6. **Technical Assessment & Resolution Status:**
   **Valid Methodological Risk / Refuted as Sole Cause of Reversal.**  
   While improper filtering across impact will severely distort pre-impact kinetics, rigorous researchers (MacKenzie, Kwon, Grober) explicitly truncate trajectory data 5–10 ms _before_ ball contact before filtering, or extrapolate using causal spline fits. Furthermore, instrumented handle data (Koike) and forward-dynamics models show the reversal starting 40 ms pre-impact, well outside the shock smearing zone.

---

### Claim CLM-DAT-03: Aerodynamic Drag on the Clubhead Accounts for 9–10 N·m of the Negative Moment

1. **Claim Statement:**
   Near impact, aerodynamic drag on a driver clubhead moving at 100+ mph exerts approximately 10 N of retarding force, which over a ~1 m moment arm creates a negative aerodynamic moment of 9–10 N·m. Inverse-dynamics pipelines that omit aerodynamic drag overstate the negative couple applied by the golfer.
2. **Claimant / Camp:**
   Dieter Olson (Golf Biomechanists, May 13, 2020 post).
3. **Physical Quantity & Reference Point:**
   Aerodynamic drag force $\mathbf{F}_{\text{drag}} = \frac{1}{2} 
ho v^2 C_D A$ and moment $\mathbf{r}_{\text{aero}} \times \mathbf{F}_{\text{drag}}$.
4. **Coordinate Frame & Sign Convention:**
   Opposing clubhead velocity vector in swing plane.
5. **Evidence / Basis Cited:**
   - Standard aerodynamic drag calculation: driver head area $A \approx 0.011\text{ m}^2$, $C_D \approx 0.6$–$0.8$, $v \approx 45$–$50\text{ m/s}$, air density $
ho \approx 1.2\text{ kg/m}^3$.
   - Yields $F_{\text{drag}} \approx 8$–$12$ N.
   - Multiplied by club length $r \approx 1.1$ m, moment $\approx 9$–$11$ N·m resisting rotation.
6. **Technical Assessment & Resolution Status:**
   **Settled (Physical Mechanics Correction).**  
   If an inverse dynamics pipeline attributes all angular deceleration to the grip wrench without including aerodynamic drag, the calculated golfer negative couple will be exaggerated by ~9–10 N·m. (e.g., a calculated $-20$ N·m couple is physically a $-10$ N·m golfer couple plus $-10$ N·m aero drag).

---

```
====================================================================================================
CLAIM DOSSIER: MOTOR CONTROL, OPTIMIZATION & COACHING
====================================================================================================
```

### Claim CLM-CCH-01: "Coasting Through Impact" / "Freewheeling" is the Optimal Motor Control Strategy

1. **Claim Statement:**
   Actively trying to apply muscular hand torque through impact is counterproductive. The optimal motor control strategy for accuracy and speed is to "coast" or "freewheel" (as described by Bobby Jones), allowing stored momentum and passive forces to release the club while hand torque magnitude drops to near zero.
2. **Claimant / Camp:**
   Dieter Olson (Golf Biomechanists, Dec 13, 2023 post); Bobby Jones ("freewheeling" concept); Nesbit (2005).
3. **Physical Quantity & Reference Point:**
   Motor control execution; derivative of applied wrench $\dot{\mathbf{M}}_H \to 0$; terminal state dispersion.
4. **Coordinate Frame & Sign Convention:**
   Stochastic optimal control framework.
5. **Evidence / Basis Cited:**
   - Dimensional analysis: Force/torque is the time rate of change of momentum ($F = \dot{p}, M = \dot{L}$). If the objective is repeatable clubhead momentum at ball strike, applied force/torque should be minimal at the release point to minimize sensitivity to timing errors.
   - Grip pressure studies showing trail-hand grip pressure drops toward zero in elite "high-overtaking" release styles.
6. **Technical Assessment & Resolution Status:**
   **Open Coaching Hypothesis / Plausible Physical Principle.**  
   While physically sound from a sensitivity and perturbation perspective, its universal instructional efficacy remains unproven. Different release styles (e.g. non-overtaking "handle-draggers" vs. overtaking "flippers/snappers") exhibit different grip pressure profiles.

---

### Claim CLM-CCH-03: Restraining Distal Torque Schedule (`early_restrain`) Yields High Clubhead Speed

1. **Claim Statement:**
   In synthetic moving-base multi-body forward simulation, a distal torque schedule that actively restrains/opposes uncocking in the mid-downswing (`early_restrain`) achieves a higher 10th-percentile endpoint clubhead speed than a schedule that drives torque late (`late_drive`).
2. **Claimant / Camp:**
   UpstreamDrift Architecture Core (`reports/technical-review/negative-torque-review.md`, Companion Ch 13, Ch 06d).
3. **Physical Quantity & Reference Point:**
   Sampled 10th-percentile endpoint speed $q_{10}$ under bounded uncertainty across 6 parameter draws.
4. **Coordinate Frame & Sign Convention:**
   Planar moving-base two-hand flexible-club model.
5. **Evidence / Basis Cited:**
   Numerical simulation of eight candidate schedules:
   - `early_restrain`: $q_{10} = 4.706$ m/s (speed proxy), mean face/path error $5.44^\circ$.
   - `late_drive`: $q_{10} = 4.417$ m/s, mean face/path error $1.58^\circ$.
   - All 8 candidates are Pareto-nondominated across five objectives (speed quantile, face/path error, peak hand force, torque effort, speed dispersion).
6. **Technical Assessment & Resolution Status:**
   **Settled (Model Verification).**  
   Proves mathematically within a moving-base synthetic model that restraining schedules can produce competitive speed outcomes via dynamic energy transfer, but introduces a tradeoff with face/path orientation error.

---

## 4. Synthesis: What is Settled vs. Open

```
+---------------------------------------------------------------------------------------------------+
| DIMENSION                     | STATUS                    | RESOLUTION CONSENSUS                  |
+---------------------------------------------------------------------------------------------------+
| 1. Pure Grip Couple (C_h)     | SETTLED (EMPIRICAL)       | Reverses negative (-5 to -25 N*m)     |
|    Sign at Impact             |                           | 20-50 ms before impact in pro swings  |
+---------------------------------------------------------------------------------------------------+
| 2. Total Moment about G (M_G) | SETTLED (MATHEMATICAL)    | Remains positive (+10 to +40 N*m)     |
|    Sign at Impact             |                           | due to inward net force moment arm    |
+---------------------------------------------------------------------------------------------------+
| 3. Cause of Alpha War         | SETTLED (DEFINITIONAL)    | Camp A plotted M_G (sum of moments);  |
|                               |                           | Camp B plotted C_h (pure grip couple) |
+---------------------------------------------------------------------------------------------------+
| 4. Nesbit 2005 Subject 4      | SETTLED (TEXTUAL FACT)    | Scratch golfer had negative alpha;    |
|    Interpretation             |                           | Nesbit championed "free hinge" text   |
+---------------------------------------------------------------------------------------------------+
| 5. Trail Hand "Snapping"      | SETTLED (MECHANICAL)      | Closed-loop indeterminacy; individual |
|    Indication of Net Torque   |                           | hand action != net handle wrench      |
+---------------------------------------------------------------------------------------------------+
| 6. Sensor Evidence (Koike)    | SETTLED (EMPIRICAL)       | Physical load cells confirm negative  |
|                               |                           | couple at impact (-10 N*m)            |
+---------------------------------------------------------------------------------------------------+
| 7. Reversal Mechanism         | OPEN / MULTI-FACTORIAL    | Combination of force-velocity cutoff, |
|    Partition                  |                           | passive interaction, and shaft rebound|
+---------------------------------------------------------------------------------------------------+
| 8. Optimal Coaching Cue       | OPEN (COACHING HYPOTHESIS)| "Coast" vs "drive" cues depend on     |
|    ("Coast" vs "Hit")         |                           | player release style & motor control  |
+---------------------------------------------------------------------------------------------------+
```

### The Decisive Experimental Tests Required to Close Remaining Gaps

1. **Same-Swing Dual-Pipeline Benchmark:**
   Pass the identical raw C3D optical motion-capture trial of an elite swing through both:
   - An open, revealed-methods inverse-dynamics pipeline (reporting $\mathbf{C}_h$, $\mathbf{r} \times \mathbf{F}_g$, and $\mathbf{M}_G$ with explicit coordinate frames).
   - The proprietary Jacobs 3D software pipeline.
     _Outcome:_ This will definitively confirm whether Jacobs 3D's "alpha torque" is $\mathbf{M}_G$, a pivot moment, or a distinct computational variant.
2. **Dual-Grip Force-Torque Measurement:**
   Instrument a club with split-handle 6-axis load cells (measuring lead hand and trail hand contact wrenches independently).
   _Outcome:_ Directly resolves the closed-loop indeterminacy and quantifies the exact contribution of each hand through release.
3. **Shaft Stiffness Transfer Matrix:**
   Test a single high-level ball striker using identical clubhead geometries with shafts spanning extreme flexibilities (from ultra-stiff steel to extremely flexible training shafts).
   _Outcome:_ Directly isolates and quantifies the elastic shaft rebound contribution to the negative grip couple.

---

_Authored for the Alpha War Thesis Project (`research/alpha-war/work/03_claims.md`). Preserved under workspace version control._
