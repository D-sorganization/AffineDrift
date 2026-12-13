"""Chapter 2 manifold and rotor-inertia symbols for #5602 (gom-a F3).

The configuration manifold was written ``Q`` in Chapter 2 but ``\\mathcal Q``
in Chapter 3, so the same object had two glyphs one chapter apart. The rotor
inertia was also ``J``, the letter the same chapter uses for the task Jacobian
``J(q)``. These checks read the web (Quarto) and print (LaTeX) sources together
so the two editions cannot drift apart.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.content_lint

REPO_ROOT = Path(__file__).resolve().parents[1]
GOM = REPO_ROOT / "articles" / "The_Geometry_of_Motion"
PAIR = [
    GOM / "quarto" / "vol0_ch02_state_space.qmd",
    GOM / "Volume_0" / "chapters" / "ch02_state_space.tex",
]

NOTE_WINDOW = 1200

# (stale binding, migrated binding) for every configuration-manifold reference in
# Chapter 2. The pendulum sentence was migrated first, which left the three
# generic sentences behind still using the bare glyph.
MANIFOLD_OCCURRENCES = [
    ("$Q=S^1$", r"\mathcal Q=S^1"),
    ("$TQ$", r"T\mathcal Q"),
    ("manifold $Q$", r"manifold $\mathcal Q$"),
    (r"\in TQ", r"\in T\mathcal Q"),
    ("point of $Q$", r"point of $\mathcal Q$"),
    ("T_qQ", r"T_q\mathcal Q"),
    (r"T_{(q,v)}TQ", r"T_{(q,v)}T\mathcal Q"),
]

# The motor energy balance (eq:motor_power) kept the bare glyph after the ODE,
# the A matrix and the numeric values had moved to ``J_m``, so one example bound
# ``J`` to both the task Jacobian and the rotor inertia.
STALE_ROTOR_ENERGY = r"\frac12J\omega^2"
MIGRATED_ROTOR_ENERGY = r"\frac12J_m\omega^2"

# Same collision restated as a disambiguation rule once the example no longer
# needs it.
STALE_NOTATION_BINDING = r"$J$ is the task Jacobian"

# Generic sweeps, so a bare form the enumerated pairs above never listed (a
# spaced ``T Q`` or ``T_q Q``, a stray ``$Q$`` manifold, a ``J\omega`` energy
# term without the ``\frac12`` prefix) still fails instead of passing because
# no listed string matched it. ``\mathcal Q`` never matches: the glyph after
# ``T`` is a backslash, not ``Q`` and not whitespace. The legitimate bare
# ``$Q$`` (the Lyapunov weight, named only in the Notation Note) and the
# subscripted tank flows ``Q_{\rm in}`` / ``Q_{12}`` / ``Q_o`` are outside the
# swept remainder / carry a subscript. ``J(q)`` stays legal: every rotor
# pattern requires ``J`` not followed by ``(`` or ``_``.
BARE_MANIFOLD_PATTERNS = [
    re.compile(r"\$Q\$"),
    re.compile(r"\$\s*Q\s*="),
    re.compile(r"(?<![A-Za-z])T\s*Q(?![A-Za-z_])"),
    re.compile(r"T_\{?q\}?\s*Q(?![A-Za-z_])"),
    re.compile(r"T_\{\(q,v\)\}\s*T\s*Q(?![A-Za-z_])"),
]
BARE_ROTOR_PATTERNS = [
    re.compile(r"\$J\$"),
    re.compile(r"(?<![A-Za-z_])J\s*(?:\\omega|\\dot)"),
    re.compile(r"/J(?![\w(])"),
]


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


def _note(text: str) -> str:
    assert "Notation Note." in text, "chapter has no Notation Note"
    return text[text.index("Notation Note.") :][:NOTE_WINDOW]


def _after_note(text: str) -> str:
    assert "Notation Note." in text, "chapter has no Notation Note"
    start = text.index("Notation Note.")
    return text[start + NOTE_WINDOW :]


def _assert_no_bare(text: str, patterns: list[re.Pattern[str]], path: Path, what: str) -> None:
    for pattern in patterns:
        match = pattern.search(text)
        assert match is None, f"{path.name} still binds {what} with bare form {match!r}"


@pytest.mark.parametrize("path", PAIR, ids=lambda p: p.suffix)
def test_configuration_manifold_uses_the_chapter_three_symbol(path: Path) -> None:
    """The pendulum manifold is ``\\mathcal Q``, as in Chapter 3."""
    text = _read(path)
    assert r"\mathcal Q=S^1" in text
    assert r"T\mathcal Q" in text
    assert "$Q=S^1$" not in text
    assert "$TQ$" not in text
    assert r"\mathcal Q" in _note(text)


@pytest.mark.parametrize("path", PAIR, ids=lambda p: p.suffix)
def test_configuration_manifold_glyph_covers_every_occurrence(path: Path) -> None:
    """No Chapter 2 sentence may bind the manifold with the bare glyph.

    Checking only the pendulum sentence let the generic tangent-bundle sentences
    keep ``$Q$``, ``TQ`` and ``T_qQ``, so the chapter contradicted its own
    Notation Note.
    """
    text = _read(path)
    for stale, migrated in MANIFOLD_OCCURRENCES:
        assert migrated in text, f"{path.name} never binds the manifold as {migrated!r}"
        assert stale not in text, f"{path.name} still uses the stale manifold form {stale!r}"


@pytest.mark.parametrize("path", PAIR, ids=lambda p: p.suffix)
def test_rotor_inertia_is_not_the_task_jacobian(path: Path) -> None:
    """``J_m`` is the motor inertia; ``J(q)`` stays the task Jacobian."""
    text = _read(path)
    assert r"J_m\dot\omega" in text
    assert r"K_t/J_m" in text
    assert r"-b/J_m" in text
    assert r"$J_m=.001$" in text
    assert r"J\dot\omega" not in text
    assert r"K_t/J&" not in text
    assert r"-b/J\end{bmatrix}" not in text
    assert STALE_ROTOR_ENERGY not in text
    assert MIGRATED_ROTOR_ENERGY in text
    note = _note(text)
    assert "rotor inertia" in note
    assert r"$J_m$" in note
    assert STALE_NOTATION_BINDING not in note


@pytest.mark.parametrize("path", PAIR, ids=lambda p: p.suffix)
def test_no_bare_manifold_form_beyond_the_enumerated_pairs(path: Path) -> None:
    r"""Generic sweep: no bare ``Q`` manifold form anywhere after the note.

    The enumerated pairs pass while a spaced ``T_q Q`` or a stray ``$Q$``
    manifold sentence slips through, because neither listed string occurs.
    The Notation Note itself is excluded: it legitimately names the bare
    ``$Q$`` Lyapunov weight alongside ``\mathcal Q``.
    """
    _assert_no_bare(_after_note(_read(path)), BARE_MANIFOLD_PATTERNS, path, "the manifold")


@pytest.mark.parametrize("path", PAIR, ids=lambda p: p.suffix)
def test_no_bare_rotor_inertia_form_beyond_the_enumerated_pairs(path: Path) -> None:
    r"""Generic sweep: ``J`` may appear only as ``J_m`` or as ``J(q)``.

    The enumerated assertions cover the ODE, matrix and ``\frac12`` energy
    strings; a bare ``J\omega`` energy or ``$J$`` inertia elsewhere in the
    motor example would rebind the rotor inertia to the task Jacobian letter.
    """
    _assert_no_bare(_read(path), BARE_ROTOR_PATTERNS, path, "the rotor inertia")
