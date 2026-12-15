"""Chapter 10 stops writing its generalized speeds with the reserved control glyph.

``NOTATION.md`` reserves lowercase ``u`` for the declared control input
(``M\\ddot q = B(q)u + \\cdots``), and Chapters 8, 17, 23 and 30 already spell the
generalized velocity ``v = \\dot q``. Chapter 10 alone announced ``B(q)u`` as the
actuator effort and then, two sections later, opened its two-link energy
derivation with ``Let $u=\\dot q_1$, $w=\\dot q_2$``, so the load-bearing power
identity ``\\dot E = \\tau_1 u + \\tau_2 w`` -- torque times rate -- reads as
torque times *control input* to anyone following the reserved table. The same
letter additionally carries the pre-impact club speed ``u_h`` in the impact
section, which is a different quantity and a different finding (Refs #5597,
finding ``pog-b`` F6).

This module pins the harmonised form in both the Quarto web and the LaTeX print
mirrors and guards against over-renaming the control input itself.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles" / "The_Physics_of_Golf"
NOTATION = ROOT / "NOTATION.md"
INVENTORY = ROOT / "data" / "agent" / "notation_inventory.json"

CH10 = (
    POG / "quarto" / "ch10_energy_transfer.qmd",
    POG / "chapters" / "ch10_energy_transfer.tex",
)

# A bare ``u`` token: the lookarounds keep ``u_h`` (a speed label) and the tail of
# a macro such as ``\mu`` out of the count, which is exactly the distinction the
# finding turns on.
BARE_U = re.compile(r"(?<![A-Za-z_\\])u(?![A-Za-z_])")
BARE_W = re.compile(r"(?<![A-Za-z_\\])w(?![A-Za-z_])")
# ``Let $u=\dot q_1$`` / ``w=\dot q_2``: a rate declared with a non-rate glyph.
SPEED_UNDER_WRONG_GLYPH = re.compile(r"(?<![A-Za-z_\\])[uw]\s*=\s*\\dot q")
SPEED_COMPONENT = re.compile(r"(?<![A-Za-z_\\])v_[12](?![0-9A-Za-z_])")

# The only lines in Chapter 10 that may name the control input ``u``.
CONTROL_U_LINES = (
    r"=B(q)u+",
    r"actuator efforts $u$",
    r"$u$ stays reserved for the declared control input",
)

# Math content is byte-identical between the two editions; only the surrounding
# Quarto/LaTeX furniture differs, so one tuple covers both.
HARMONISED = (
    r"Write the generalized speeds $v_i=\dot q_i$",
    r"$v_1=\dot q_1$ and $v_2=\dot q_2$",
    r"K=\tfrac12a v_1^2+\tfrac12b(v_1+v_2)^2+d\cos q_2\,v_1(v_1+v_2).",
    r"The club rotates at $v_1+v_2$, not $v_2$.",
    r"$(I_1+m_1r_1^2)v_1^2/2$",
    r"$m_2L_1^2v_1^2/2$ contribution. Assigning only $bv_2^2/2$",
    r"h=\begin{bmatrix}-d\sin q_2(2v_1v_2+v_2^2)\\d\sin q_2v_1^2\end{bmatrix}.",
    r"\dot E=\tau_1v_1+\tau_2v_2.",
    r"\dot q^T h=-d\sin q_2\,v_1v_2(v_1+v_2)",
    r"\dot E_2=P_{F,2}+\tau_2(v_1+v_2),\qquad",
    r"\dot E_1=\tau_1v_1-P_{F,2}-\tau_2v_1.",
)


@pytest.mark.parametrize("path", CH10, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_reserved_control_glyph_no_longer_names_a_generalized_speed(path: Path) -> None:
    """Postcondition: every bare ``u`` is the control input, and ``w`` is unused.

    Precondition: the chapter still states the control-affine plant, so the
    assertion is not vacuous -- ``u`` must appear, just never as a rate.
    """
    text = path.read_text(encoding="utf-8")
    strays = [
        f"{number}: {line.strip()[:110]}"
        for number, line in enumerate(text.splitlines(), start=1)
        if BARE_U.search(line) and not any(marker in line for marker in CONTROL_U_LINES)
    ]
    assert strays == []
    assert BARE_W.findall(text) == []
    assert SPEED_UNDER_WRONG_GLYPH.search(text) is None
    assert r"=B(q)u+" in text, "u must survive as the control input"


@pytest.mark.parametrize("path", CH10, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_generalized_speeds_are_written_v_i(path: Path) -> None:
    """Each renamed site is pinned, including the prose that quotes the rates."""
    text = path.read_text(encoding="utf-8")
    for expression in HARMONISED:
        assert expression in text, expression
    assert len(SPEED_COMPONENT.findall(text)) >= 12


@pytest.mark.parametrize("token", ("v_1", "v_2", "v_i"))
def test_the_two_editions_agree_on_the_speed_tokens(token: str) -> None:
    """A rename that lands in one edition only would split the web/print record."""
    pattern = re.compile(rf"(?<![A-Za-z_\\]){token}(?![0-9A-Za-z_])")
    counts = {
        path: sum(
            len(pattern.findall(line)) for line in path.read_text(encoding="utf-8").splitlines()
        )
        for path in CH10
    }
    web, print_edition = (counts[path] for path in CH10)
    assert web == print_edition, f"{token}: quarto={web} print={print_edition}"
    assert web > 0, f"{token} never reached either edition"


def test_no_physics_of_golf_chapter_declares_a_speed_with_the_wrong_glyph() -> None:
    """Chapter 10 was the last chapter doing this; keep the corpus clean."""
    offenders = [
        path.relative_to(ROOT).as_posix()
        for path in sorted(POG.rglob("*"))
        if path.suffix in {".qmd", ".tex", ".md"}
        and SPEED_UNDER_WRONG_GLYPH.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_notation_declares_the_generalized_speed_row() -> None:
    """The multibody table must state the rate glyph, not leave it implied.

    Without a ``v_i`` row the control-versus-rate collision has no contract for a
    lint or a reader to check against.
    """
    block = NOTATION.read_text(encoding="utf-8").split("{#pog-multibody-symbols}", 1)[-1]
    rows = [line for line in block.splitlines() if "**$v_i$**" in line]
    assert rows, "no v_i row in the Physics of Golf multibody table"
    row = rows[0]
    assert r"\dot q_i" in row, row
    assert "control input" in row, row


def test_inventory_records_the_generalized_speed_row() -> None:
    """``data/agent/notation_inventory.json`` is generated from NOTATION.md."""
    payload = json.loads(INVENTORY.read_text(encoding="utf-8"))
    entries = [
        entry
        for entry in payload["symbols"]
        if entry["symbol"] == "$v_i$" and entry["anchor"] == "pog-multibody-symbols"
    ]
    assert entries, "notation_inventory.json is stale for the v_i row"
    assert "Generalized velocity" in entries[0]["columns"]["Meaning"]
