"""PoG Part IV (Ch. 24-27) reserved-symbol lint and path-scoped rules (Refs #5597).

NOTATION.md reserves bare $N$ for a null-space basis of $\\ker J$ and $B(q)$
for the actuation map. Ch. 26 counted discrete command schedules as bare $N$,
and nothing stopped a Part IV chapter from writing the control-affine input
map as $B(x)$. Elsewhere in the book $N$ legitimately names an MPC horizon, so
the count rule must be scoped to Ch. 24-27; registry rules therefore gain an
optional ``paths`` glob list that ``scripts/check_notation.py`` honours.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.check_notation import REPO_ROOT, scan
from src.tools.notation_symbol_registry import (
    SYMBOL_REGISTRY_PATH,
    ForbiddenPattern,
    load_symbol_registry,
)

pytestmark = pytest.mark.content_lint

PART4_GLOB = "articles/The_Physics_of_Golf/*/ch2[4-7]_*"
CH26_SOURCES = (
    REPO_ROOT / "articles/The_Physics_of_Golf/quarto/ch26_remarkable_brain.qmd",
    REPO_ROOT / "articles/The_Physics_of_Golf/chapters/ch26_remarkable_brain.tex",
)


def _committed_rules() -> tuple[ForbiddenPattern, ...]:
    registry = load_symbol_registry(SYMBOL_REGISTRY_PATH.read_text(encoding="utf-8"))
    return registry.forbidden_patterns()


def _write(root: Path, relative: str, body: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def _registry_with(entry: dict[str, object]) -> str:
    payload = json.loads(SYMBOL_REGISTRY_PATH.read_text(encoding="utf-8"))
    payload["symbols"][0]["forbidden_patterns"] = [entry]
    return json.dumps(payload)


class TestPathScopedRules:
    def test_unscoped_rule_applies_everywhere(self) -> None:
        rule = ForbiddenPattern(pattern="x", rule="r", fix="fix")
        assert rule.applies_to("articles/any/ch.qmd")

    def test_scoped_rule_applies_only_to_matching_paths(self) -> None:
        rule = ForbiddenPattern(pattern="x", rule="r", fix="fix", paths=(PART4_GLOB,))
        assert rule.applies_to("articles/The_Physics_of_Golf/quarto/ch26_remarkable_brain.qmd")
        assert rule.applies_to("articles/The_Physics_of_Golf/chapters/ch24_motor.tex")
        assert not rule.applies_to("articles/The_Physics_of_Golf/quarto/ch21_mpc.qmd")
        assert not rule.applies_to("articles/The_Geometry_of_Motion/ch26_x.qmd")

    def test_loader_parses_paths(self) -> None:
        entry = {"pattern": "W", "rule": "r", "fix": "use V", "paths": [PART4_GLOB]}
        registry = load_symbol_registry(_registry_with(entry))
        assert registry.forbidden_patterns()[0].paths == (PART4_GLOB,)

    def test_loader_rejects_empty_paths(self) -> None:
        entry = {"pattern": "W", "rule": "r", "fix": "use V", "paths": []}
        with pytest.raises(ValueError, match="JSON Schema"):
            load_symbol_registry(_registry_with(entry))


class TestPart4Rules:
    def test_schedule_count_as_bare_n_is_caught_only_in_part4(self, tmp_path: Path) -> None:
        body = "$$\nN=(7^{200})^{30},\\qquad \\log_{10}N=6000\\log_{10}7\n$$\n"
        _write(tmp_path, "articles/The_Physics_of_Golf/quarto/ch26_x.qmd", body)
        _write(tmp_path, "articles/The_Physics_of_Golf/quarto/ch21_x.qmd", body)
        hits = {str(f["file"]) for f in scan(tmp_path)}
        assert hits == {"articles/The_Physics_of_Golf/quarto/ch26_x.qmd"}

    def test_null_basis_and_units_are_not_flagged(self, tmp_path: Path) -> None:
        body = "$\\dot q=N(q)\\nu$ with $K=50$ N m/rad and $N_{\\text{sched}}=7^{6000}$.\n"
        _write(tmp_path, "articles/The_Physics_of_Golf/quarto/ch27_x.qmd", body)
        assert scan(tmp_path) == []

    def test_input_map_written_as_actuation_b_is_caught(self, tmp_path: Path) -> None:
        _write(tmp_path, "articles/ch.qmd", "$$\\dot{x} = f(x) + B(x)u$$\n")
        findings = scan(tmp_path)
        assert len(findings) == 1
        assert "B(x)" in str(findings[0]["rule"])

    def test_committed_registry_scopes_the_count_rule_to_part4(self) -> None:
        scoped = [rule for rule in _committed_rules() if rule.paths]
        ch31_glob = "articles/The_Physics_of_Golf/*/ch31_*"
        assert [rule.paths for rule in scoped] == [
            ("articles/The_Physics_of_Golf/*/ch25_*",),  # Ch. 25 delivery map (pog-d F3)
            ("articles/The_Physics_of_Golf/*",),  # Ch. 10 gravity vector (0,-g_0)
            (PART4_GLOB,),
            (ch31_glob,),  # Ch. 31 spin loft sigma_L (pog-d F1)
            (ch31_glob,),  # Ch. 31 contact event psi (pog-d F1)
            (ch31_glob,),  # Ch. 31 wind v_w (pog-d F1)
        ]


@pytest.mark.parametrize("path", CH26_SOURCES, ids=lambda p: p.suffix)
def test_ch26_schedule_count_uses_n_sched(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert r"N_{\text{sched}}=(7^{200})^{30}" in text
    assert r"\log_{10}N_{\text{sched}}" in text
    assert "\nN=(7^{200})" not in text
