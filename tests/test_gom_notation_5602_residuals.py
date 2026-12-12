"""Residual Geometry of Motion notation checks for #5602.

Covers the constrained-dynamics symbols (gom-c F2, gom-d F6) in Chapters 3, 7
and 9, the Chapter 3b
inverse-inertia label, and the chapter-local notes for Volume 0 Chapters 1-2
(gom-a F3) and Volume I Chapter 5 (gom-d F7). Each check reads the web
(Quarto) and print (LaTeX) sources together so they cannot drift apart.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from shared_scripts.changes_fragment import load_fragment
from shared_scripts.development_log import ACTIVE_STATES
from tests.helpers.fragment_collation import assert_collated_devlog_entry_is_terminal

REPO_ROOT = Path(__file__).resolve().parents[1]
GOM = REPO_ROOT / "articles" / "The_Geometry_of_Motion"

FRAGMENT = REPO_ROOT / "changes" / "5602-com-and-constrained-operator-notation.md"

# The chapter artifacts the #5602 residual slice rewrites. A fragment may claim a
# path only when this slice actually rewrote it: NOTATION.md is bound as review
# evidence for /pages/notation.html and stays unedited until the `\ell_{c,i}`
# registry row lands under #5597, and the Chapter 3 Quarto twin already carried
# the projector bridge on `main`.
SLICE_EDITS = frozenset(
    {
        "articles/The_Geometry_of_Motion/Volume_0/chapters/ch10_articulated_body_algorithm.tex",
        "articles/The_Geometry_of_Motion/Volume_I/chapters/ch03_superposition.tex",
        "articles/The_Geometry_of_Motion/Volume_0/chapters/ch02_state_space.tex",
        "articles/The_Geometry_of_Motion/quarto/vol0_ch02_state_space.qmd",
        "articles/The_Geometry_of_Motion/quarto/vol0_ch10_articulated_body_algorithm.qmd",
        "articles/The_Physics_of_Golf/chapters/ch08_triple_pendulum.tex",
        "articles/The_Physics_of_Golf/quarto/ch08_triple_pendulum.qmd",
    }
)


def _paired(quarto_name: str, tex_rel: str) -> list[Path]:
    return [GOM / "quarto" / quarto_name, GOM / tex_rel]


CH03 = _paired("ch03_superposition.qmd", "Volume_I/chapters/ch03_superposition.tex")
CH03B = _paired(
    "ch03b_induced_acceleration_biomechanics.qmd",
    "Volume_I/chapters/ch03b_induced_acceleration_biomechanics.tex",
)
CH07 = _paired("ch07_counterfactuals.qmd", "Volume_I/chapters/ch07_counterfactuals.tex")
CH09 = _paired(
    "ch09_parallel_mechanisms_constrained_dynamics.qmd",
    "Volume_I/chapters/ch09_parallel_mechanisms_constrained_dynamics.tex",
)
CH04 = _paired("ch04_contraction.qmd", "Volume_I/chapters/ch04_contraction.tex")
CH05 = _paired("ch05_optimal_control.qmd", "Volume_I/chapters/ch05_optimal_control.tex")
VOL0_CH01 = _paired("vol0_ch01_linear_algebra.qmd", "Volume_0/chapters/ch01_linear_algebra.tex")
VOL0_CH02 = _paired("vol0_ch02_state_space.qmd", "Volume_0/chapters/ch02_state_space.tex")
VOL0_CH10 = _paired(
    "vol0_ch10_articulated_body_algorithm.qmd",
    "Volume_0/chapters/ch10_articulated_body_algorithm.tex",
)


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


def _constraint_section(text: str) -> str:
    start = text.index("Reaction Forces Depend on the Input")
    end = text.index("Ground contact adds inequalities")
    return text[start:end]


@pytest.mark.parametrize("path", CH03, ids=lambda p: p.suffix)
def test_ch03_constraint_section_uses_canonical_symbols(path: Path) -> None:
    section = _constraint_section(_read(path))
    for canonical in (r"J_c=\partial\phi/\partial q", r"\gamma=\dot J_cv", r"K_c=J_cM^{-1}J_c^T"):
        assert canonical in section
    assert r"\Pi_M=I-M^{-1}J_c^TK_c^{-1}J_c" in section
    for legacy in (r"\kappa", "W=JM^{-1}J^T", "W^{-1}", "P=I-M^{-1}", "J=q^T"):
        assert legacy not in section


@pytest.mark.parametrize("path", CH03, ids=lambda p: p.suffix)
def test_ch03_bridges_pi_m_to_the_ch09_projectors(path: Path) -> None:
    """gom-b F2 / gom-d F6: both editions state the Pi_M / P_v / H_M relation."""
    section = _constraint_section(_read(path))
    assert r"$\Pi_M$ is the same matrix as the velocity projector $P_v$" in section
    assert r"$\mathcal{H}_M:=\Pi_M M^{-1}$" in section


def test_ch03_print_edition_names_the_force_space_projector() -> None:
    """The print edition carries the $P_F=P_v^{\\mathsf T}$ half of the duality too."""
    section = _constraint_section(_read(CH03[1]))
    assert r"$P_v^{\mathsf T}=P_F$" in section


@pytest.mark.parametrize("path", VOL0_CH10, ids=lambda p: p.suffix)
def test_vol0_ch10_separates_projector_from_acceleration_operator(path: Path) -> None:
    """gom-c F2: the constrained torque-to-acceleration slope is not a projector.

    $\\mathcal{H}_M=P_M M^{-1}$ is the operator; $P_M$ stays the idempotent
    mass-metric projector that NOTATION.md registers.
    """
    text = _read(path)
    assert r"\delta\dot\nu=\mathcal{H}_M\delta\tau" in text
    assert r"\mathcal{H}_M=P_M M^{-1}" in text
    assert r"=M^{-1}-M^{-1}J^T(JM^{-1}J^T)^{-1}JM^{-1}" in text
    assert r"P_M=I-M^{-1}J^T(JM^{-1}J^T)^{-1}J" in text
    assert r"P_M=M^{-1}-M^{-1}J^T" not in text


@pytest.mark.parametrize("path", CH03B, ids=lambda p: p.suffix)
def test_ch03b_labels_kc_as_inverse_inertia(path: Path) -> None:
    text = _read(path)
    assert "operational-space inertia $K_c" not in text
    assert r"constraint inverse inertia $K_c=J_cM^{-1}J_c^{\mathsf T}$" in text
    assert r"$\Lambda_c=K_c^{-1}$" in text


@pytest.mark.parametrize("path", CH03B, ids=lambda p: p.suffix)
def test_ch03b_constrained_ledger_uses_hm(path: Path) -> None:
    text = _read(path)
    assert r"\ddot q=\sum_k \mathcal{H}_M Q_k+a_c" in text
    assert r"lower input block by $\mathcal{H}_M B$" in text
    assert r"or $\mathcal{H}_M\Delta Q$ in the constrained case" in text
    for legacy in (r"W&=AM^{-1}A^{\mathsf T}", "$PQ_0+a_c$", r"$P\Delta Q$", "JPQ_k"):
        assert legacy not in text
    # Print used A q'' = b with b = -A' v; the worked example's b=2 is gamma=-2.
    assert r"$J_c=(1,1)$ and $\gamma=-2$" in text


@pytest.mark.parametrize("path", CH07, ids=lambda p: p.suffix)
def test_ch07_constrained_fields_use_canonical_symbols(path: Path) -> None:
    text = _read(path)
    assert r"a_0^c&=-P_vM^{-1}h-M^{-1}J_c^T K_c^{-1}\gamma" in text
    assert r"B_a^c&=P_vM^{-1}B" in text
    assert r"\lambda=-K_c^{-1}\{\gamma+J_cM^{-1}(Bu-h)\}" in text
    for legacy in (r"\Lambda&=(AM^{-1}A^T)^{-1}", r"$A\dot v=-b$", r"$Av+\varphi_t=0$"):
        assert legacy not in text


@pytest.mark.parametrize("path", CH09, ids=lambda p: p.suffix)
def test_ch09_constrained_acceleration_uses_ch07_symbols(path: Path) -> None:
    """gom-d F6: Chapter 9 names the constrained acceleration fields as Chapter 7 does.

    $a_0^c$ is the constrained acceleration and $B_a^c$ its input map; the bare
    $f$ and $G$ are reserved for the first-order state field and input map.
    """
    text = _read(path)
    for canonical in (
        r"a_0^c(q,v)+B_a^c(q)u",
        r"P_vM^{-1}h-M^{-1}J_c^\top K_c^{-1}\gamma",
        r"B_a^c",
        r"P_vM^{-1}B",
        r"b=a_d-a_0^c",
        r"\operatorname{range}B_a^c",
        r"(B_a^c)^+b+(I-(B_a^c)^+B_a^c)z",
        r"\bar B_a^c=(1,1)",
    ):
        assert canonical in text
    for legacy in (
        "f(q,v)+G(q)u",
        "f=-P_vM^{-1}h",
        "f&=-P_vM^{-1}h",
        "G=P_vM^{-1}B",
        "G&=P_vM^{-1}B",
        "a_d-f",
        r"\operatorname{range}G",
        "G^+b",
        r"\bar G=",
        "effective acceleration map $G$",
        r"J_cf=-\gamma",
        "(0,G_i(q))",
        "(v,f)",
    ):
        assert legacy not in text


def test_notation_md_drops_retired_ch03_alias() -> None:
    text = _read(REPO_ROOT / "NOTATION.md")
    assert "Chapter 3 Superposition writes $\\Pi_M$ as $P$" not in text


@pytest.mark.parametrize("path", CH04, ids=lambda p: p.suffix)
def test_ch04_note_points_at_ch03_kc(path: Path) -> None:
    text = _read(path)
    assert "Schur complement called $W$" not in text
    assert "constraint inverse inertia $K_c$" in text


@pytest.mark.parametrize("path", CH05, ids=lambda p: p.suffix)
def test_ch05_hamiltonian_distinct_from_control_hessian(path: Path) -> None:
    text = _read(path)
    assert r"\mathcal H_k=\ell_k+\lambda_{k+1}^{T}f_k" in text
    assert r"With $H_k=\ell_k" not in text
    assert "Notation Note." in text
    assert "cross-weight $N_k$" in text
    assert "feedforward $k_k$" in text


@pytest.mark.parametrize("path", VOL0_CH02, ids=lambda p: p.suffix)
def test_vol0_ch02_force_law_is_distinct_from_the_vector_field(path: Path) -> None:
    """gom-a F3: ``F`` collided as force law and as the state vector field.

    The point-mass example now writes the applied force as ``F_{\\rm ext}``;
    bare ``F`` is reserved for ``\\dot x=F(x,u,t)`` in both editions.
    """
    text = _read(path)
    assert r"F_{\rm ext}(q,v,u,t)/m" in text
    assert r"F(q,v,u,t)" not in text
    note = text[text.index("Notation Note.") :][:1200]
    assert r"$F_{\rm ext}$" in note


@pytest.mark.parametrize(
    ("path", "symbols"),
    [(p, ("mass matrix", "measurement matrix", "Coriolis", "inertia tensor")) for p in VOL0_CH01]
    + [(p, ("$F$", "volumetric flows", "Lyapunov", "rotor inertia")) for p in VOL0_CH02],
    ids=lambda v: v.name if isinstance(v, Path) else "",
)
def test_vol0_chapter_declares_local_overloads(path: Path, symbols: tuple[str, ...]) -> None:
    text = _read(path)
    assert "Notation Note." in text
    note = text[text.index("Notation Note.") :][:1200]
    for symbol in symbols:
        assert symbol in note
    assert "NOTATION.md" in note or "Notation reference" in note


ROTATION_NOTE = GOM / "quarto" / "_includes" / "gom_rotation_notation_note.qmd"
VOLUME2_NOTE = GOM / "quarto" / "_includes" / "gom_volume2_control_affine_notation_note.qmd"


def test_rotation_note_declares_the_local_reuse_of_u_phi_and_xi() -> None:
    """gom-a F2: the canonical table alone does not name the cross-chapter collisions.

    ``u`` is a rotation vector, the SLERP fraction and a point-velocity field in
    different chapters, ``\\varphi`` is both a roll angle and the rotation
    vector, and ``\\xi`` is an integrated coordinate rather than the twist of
    NOTATION.md.
    """
    note = _read(ROTATION_NOTE)
    for token in ("SLERP fraction", "Euler roll angle", "integrated exponential coordinate"):
        assert token in note


def test_volume2_note_declares_input_columns_and_bias_names() -> None:
    """gom-e F5/F6: ``G_j`` are the input columns and the bias has one name."""
    note = _read(VOLUME2_NOTE)
    for token in ("G_j=G(x)e_j", "gravity", "h(q,v)", r"h_{\mathrm{dyn}}", "b_y"):
        assert token in note
    assert "gom_volume2_control_affine_notation_note.qmd" in _read(GOM / "quarto" / "volume2.qmd")


def test_ch12_adjoint_declares_fixed_integration_times() -> None:
    """gom-b F6: the terminal loss fixes the times, not the endpoint states."""
    text = _read(GOM / "quarto" / "vol0_ch12_machine_learning.qmd")
    assert "fixed integration times" in text
    assert "fixed endpoints" not in text


def test_ch03_pendulum_damping_has_one_symbol_and_one_unit() -> None:
    """gom-c F12: the upper-block pendulum uses the same damping as its rows."""
    text = _read(GOM / "quarto" / "ch03_superposition.qmd")
    assert r"-c_\tau/I" in text
    assert r"-d/I" not in text


def test_ch02_impulse_response_uses_the_causal_kernel_interval() -> None:
    """gom-c F14: an impulse at 0.25 s observed at 0.5 s is ``Phi(0.5,0.25)``."""
    text = _read(GOM / "quarto" / "ch02_variational.qmd")
    assert r"\Phi(0.5,0.25)BJ_\tau=\Phi(0.25,0)BJ_\tau" in text
    assert "by time invariance" in text


def test_5602_fragment_claims_only_paths_the_slice_rewrote() -> None:
    r"""Every path in the change fragment must be an artifact this slice edited.

    Precondition: DL-#5602 is already shipped, so a residual slice declares no
    active development-log state (the collate step refuses to move a terminal
    entry). Postcondition: the declared paths stay within ``SLICE_EDITS``, and
    a fragment may list ``NOTATION.md`` only once it carries the `\ell_{c,i}`
    registry row, which is the part of this work held open by #5597. Once the
    fragment is collated away, the DL-#5602 entry carries the terminal-state
    and provenance guarantees instead.
    """
    if not FRAGMENT.is_file():
        assert_collated_devlog_entry_is_terminal(REPO_ROOT, 5602)
        return
    fragment = load_fragment(FRAGMENT)
    assert fragment.issue == 5602
    assert fragment.dl_state not in ACTIVE_STATES
    declared = {
        entry.strip().strip("`") for entry in (fragment.paths or "").split(",") if entry.strip()
    }
    assert (
        declared <= SLICE_EDITS
    ), f"fragment claims untouched paths: {sorted(declared - SLICE_EDITS)}"
    if "NOTATION.md" in declared:
        assert r"\ell_{c,i}" in _read(REPO_ROOT / "NOTATION.md")
