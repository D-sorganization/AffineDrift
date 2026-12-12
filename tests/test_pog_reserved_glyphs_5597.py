"""Reserved-glyph harmonization across Physics of Golf chapters (Refs #5597).

``NOTATION.md`` reserves lowercase ``g`` for the gravity generalized force
(``g_0`` is gravitational acceleration), ``r_i`` for a COM distance (``c`` is
the velocity-bias vector), and ``N`` for a null-space basis. Chapters 10, 14,
15 and 23 are checked against those rows, and the symbol registry gate must
enforce the COM-distance rule so a later edit cannot reintroduce ``c_i``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from scripts.check_notation import BANNED, scan
from src.core.constants import GRAVITY_M_S2
from src.tools.code_quality.pattern_checker import check_magic_numbers
from src.tools.notation_symbol_registry import SYMBOL_REGISTRY_PATH, load_symbol_registry

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles" / "The_Physics_of_Golf"
POG_CHAPTERS_DIR = POG / "chapters"
POG_QUARTO_DIR = POG / "quarto"
NOTATION = ROOT / "NOTATION.md"

EXPECTED_POG_ANCHOR = "/pages/notation.html#pog-multibody-symbols"


def _compile_registry_forbidden_patterns(
    *entry_ids: str,
) -> list[tuple[str, re.Pattern[str], str]]:
    """Compile the registry ``forbidden_patterns`` of ``entry_ids`` as (id, regex, rule)."""
    registry = load_symbol_registry(SYMBOL_REGISTRY_PATH.read_text(encoding="utf-8"))
    compiled: list[tuple[str, re.Pattern[str], str]] = []
    for entry_id in entry_ids:
        entry = next(s for s in registry.symbols if s.id == entry_id)
        for rule in entry.forbidden_patterns:
            compiled.append((entry_id, re.compile(rule.pattern), rule.rule))
    return compiled


COM_DISTANCE_RULES = _compile_registry_forbidden_patterns("com-distance-r")
GRAVITY_RULES = _compile_registry_forbidden_patterns("gravity-g")


def first_match(rules: list[tuple[str, re.Pattern[str], str]], text: str) -> tuple[str, str] | None:
    """Return the first (entry id, pattern) matching ``text``, or None."""
    return next(((entry_id, rx.pattern) for entry_id, rx, _ in rules if rx.search(text)), None)


def both(stem: str) -> tuple[Path, Path]:
    """The Quarto and LaTeX mirrors of one chapter."""
    return POG / "quarto" / f"{stem}.qmd", POG / "chapters" / f"{stem}.tex"


CH10 = both("ch10_energy_transfer")
CH14 = both("ch14_complete_swing")
CH15 = both("ch15_ground_reaction_forces")
CH23 = both("ch23_dof_urdf_models")


@pytest.mark.parametrize("path", CH10 + CH23, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_com_distance_is_r_i_not_the_velocity_bias_c_i(path: Path) -> None:
    """NOTATION.md: "Lowercase $r_i$, not $c_i$" for a COM distance."""
    text = path.read_text(encoding="utf-8")
    assert "r_i=L_i/2" in text
    assert first_match(COM_DISTANCE_RULES, text) is None


@pytest.mark.parametrize("path", CH15, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_gravity_acceleration_is_g_0_not_bare_g(path: Path) -> None:
    """NOTATION.md reserves lowercase g for the gravity generalized force."""
    text = path.read_text(encoding="utf-8")
    assert r"\bm{g}_0" in text
    assert f"g_0={GRAVITY_M_S2}" in text
    assert first_match(GRAVITY_RULES, text) is None


@pytest.mark.parametrize("path", CH14, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_ch14_declares_n_is_the_coordinate_rate_map(path: Path) -> None:
    """A local reuse of N must be declared, as Chapter 21 already does."""
    text = path.read_text(encoding="utf-8")
    assert r"\dot q=N(q)v" in text
    assert "not a null-space basis" in text


def test_registry_enforces_com_distance_not_c_i() -> None:
    registry = load_symbol_registry(SYMBOL_REGISTRY_PATH.read_text(encoding="utf-8"))
    com_rules = [
        rule for rule in registry.reserved("r").forbidden_patterns if "COM distance" in rule.rule
    ]
    assert com_rules
    assert all("r_i" in rule.fix for rule in com_rules)
    assert {rule.pattern for rule in registry.forbidden_patterns()} == {
        pattern for pattern, _, _ in BANNED
    }
    assert "com-distance" in registry.reserved("c").forbidden_roles
    assert "velocity-bias" in registry.reserved("r").forbidden_roles


def test_gate_flags_com_distance_written_as_c_i(tmp_path: Path) -> None:
    source = tmp_path / "articles" / "ch.qmd"
    source.parent.mkdir(parents=True)
    source.write_text("Let $c_i=L_i/2$.\n", encoding="utf-8")
    findings = scan(tmp_path)
    assert len(findings) == 1
    assert "COM distance" in str(findings[0]["rule"])


def test_this_file_passes_the_magic_number_gate() -> None:
    """Static checks (code_quality_check) must pass on this file.

    Regression for PR #6037: a raw gravity literal inside a document-text
    assertion was flagged as a magic number.
    """
    path = Path(__file__)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert check_magic_numbers(lines, path) == []


def test_notation_documents_the_glyph_rules() -> None:
    text = NOTATION.read_text(encoding="utf-8")
    assert "### Physics of Golf Multibody Symbols (All Chapters)" in text
    assert "### Physics of Golf Part I Multibody Symbols (Ch. 3–9)" not in text
    assert "not only Ch. 3–9" in text
    assert "V = m g_0 y" in text
    assert "coordinate-rate map, not a null-space basis" in text

    registry = load_symbol_registry(SYMBOL_REGISTRY_PATH.read_text(encoding="utf-8"))
    by_id = {symbol.id: symbol for symbol in registry.symbols}
    for symbol_id in ("com-distance-r", "velocity-bias-c"):
        assert by_id[symbol_id].source_anchor == EXPECTED_POG_ANCHOR
        assert by_id[symbol_id].notation_heading == "pog-multibody-symbols"


def test_registry_forbidden_patterns_catch_concrete_c_and_bare_g() -> None:
    """Fails until symbol_registry.json expands forbidden_patterns beyond c_i=L_i/2 and g(x)."""
    rules = _compile_registry_forbidden_patterns("com-distance-r", "gravity-g")

    should_match = [
        "c_1 = L_1/2",
        r"c_2 = \frac{L_2}{2}",
        "m_1 c_1 + m_2 c_2",
        "I_1 + m_1 c_1^2",
        f"g = {GRAVITY_M_S2}",
        r"m\bm{g}",
    ]
    for sample in should_match:
        assert any(
            rx.search(sample) for _, rx, _ in rules
        ), f"Registry forbidden_patterns failed to flag violation: {sample!r}"

    should_allow = [
        "r_1 = L_1/2",
        r"r_2 = \frac{L_2}{2}",
        "m_1 r_1 + m_2 r_2",
        "I_1 + m_1 r_1^2",
        f"g_0 = {GRAVITY_M_S2}",
        r"m\bm{g}_0",
        r"c_1 = -m_2 L_1 r_2 \sin q_2 (2\dot{q}_1 + \dot{q}_2)",
    ]
    for sample in should_allow:
        matches = [(entry_id, rx.pattern) for entry_id, rx, _ in rules if rx.search(sample)]
        assert not matches, f"False positive on valid notation {sample!r}: {matches}"


def test_ch10_and_ch23_use_g0_not_bare_g_in_gravity_equations() -> None:
    """Fails until ch10 generalized torques and ch23 potential energy replace bare g with g_0."""
    for ext, folder in (("tex", POG_CHAPTERS_DIR), ("qmd", POG_QUARTO_DIR)):
        ch10 = (folder / f"ch10_energy_transfer.{ext}").read_text(encoding="utf-8")
        assert r"g\sin q_1" not in ch10
        assert r"g\sin(q_1+q_2)" not in ch10
        assert r"g_0\sin q_1" in ch10
        assert r"g_0\sin(q_1+q_2)" in ch10

        ch23 = (folder / f"ch23_dof_urdf_models.{ext}").read_text(encoding="utf-8")
        assert "V=g[" not in ch23 and "V = g[" not in ch23
        assert re.search(r"V\s*=\s*g_0\[", ch23)


@pytest.mark.parametrize("chapter", ("ch10_energy_transfer", "ch23_dof_urdf_models"))
def test_ch10_and_ch23_tex_qmd_symbol_count_parity(chapter: str) -> None:
    """Exact occurrence-count parity for r_1, r_2, r_i, g_0 and \\bm{g}_0 between .tex and .qmd."""
    tex_lines = (POG_CHAPTERS_DIR / f"{chapter}.tex").read_text(encoding="utf-8").splitlines()
    qmd_lines = (POG_QUARTO_DIR / f"{chapter}.qmd").read_text(encoding="utf-8").splitlines()

    tokens = {
        "r_1": re.compile(r"(?<![A-Za-z_\\])r_1(?![0-9A-Za-z_])"),
        "r_2": re.compile(r"(?<![A-Za-z_\\])r_2(?![0-9A-Za-z_])"),
        "r_i": re.compile(r"(?<![A-Za-z_\\])r_i(?![0-9A-Za-z_])"),
        "g_0": re.compile(r"(?<![A-Za-z_\\])g_0(?![0-9A-Za-z_])"),
        "bm_g_0": re.compile(r"(?:\\bm|\\mathbf)\{?g\}?_0(?![0-9A-Za-z_])"),
    }

    counts_tex = {
        name: sum(len(rx.findall(line)) for line in tex_lines) for name, rx in tokens.items()
    }
    counts_qmd = {
        name: sum(len(rx.findall(line)) for line in qmd_lines) for name, rx in tokens.items()
    }

    assert (
        counts_tex == counts_qmd
    ), f"{chapter} .tex vs .qmd symbol count mismatch: tex={counts_tex}, qmd={counts_qmd}"
    assert counts_tex["g_0"] >= (2 if chapter == "ch10_energy_transfer" else 1)
