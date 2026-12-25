"""Reserved-glyph lint for PoG Ch. 25 delivery and Ch. 31 launch symbols (Refs #5597).

pog-d F1/F3 were harmonised in the chapter prose (delivery map ``\\mathcal{D}``,
spin loft ``\\sigma_L``, contact event ``\\psi``, wind ``v_w``), but the
registry lint in ``data/agent/symbol_registry.json`` did not enforce those
reservations, so a reintroduction would pass ``check_notation`` silently.
These tests forge the superseded forms in a scratch tree and require the
fixed ``scan`` to recompute the verdict from the forged text.
"""

from __future__ import annotations

from pathlib import Path

from scripts.check_notation import REPO_ROOT, scan
from src.tools.notation_symbol_registry import SYMBOL_REGISTRY_PATH, load_symbol_registry

CH25 = "articles/The_Physics_of_Golf/quarto/ch25_motor_learning.qmd"
CH31 = "articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd"


def _write(root: Path, relative: str, body: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def _rules(findings: list[dict[str, object]]) -> list[str]:
    return [str(f["rule"]) for f in findings]


class TestForgedRecords:
    """The lint recomputes its verdict from forged text, not fixture labels."""

    def test_delivery_map_written_as_input_map_g_is_detected(self, tmp_path: Path) -> None:
        _write(tmp_path, CH25, r"let delivery be $\bm{y}=G(\bm{x},c)$." + "\n")
        findings = scan(tmp_path)
        assert any("delivery map" in rule for rule in _rules(findings))

    def test_spin_loft_written_as_transition_matrix_phi_is_detected(self, tmp_path: Path) -> None:
        _write(tmp_path, CH31, r"Spin loft is $\Phi=\arccos(n^T\hat v)$." + "\n")
        findings = scan(tmp_path)
        assert any("spin loft" in rule for rule in _rules(findings))

    def test_contact_event_written_as_gravity_g_is_detected(self, tmp_path: Path) -> None:
        _write(tmp_path, CH31, r"For a transverse contact event $g(x(T))=0$." + "\n")
        findings = scan(tmp_path)
        assert any("contact event" in rule for rule in _rules(findings))

    def test_wind_written_as_face_weight_w_is_detected(self, tmp_path: Path) -> None:
        _write(tmp_path, CH31, r"$v_r=v_B-w(r_B,t)$ is the air-relative velocity." + "\n")
        findings = scan(tmp_path)
        assert any("wind" in rule for rule in _rules(findings))

    def test_harmonised_forms_pass(self, tmp_path: Path) -> None:
        _write(tmp_path, CH25, r"let delivery be $\bm{y}=\mathcal{D}(\bm{x},c)$." + "\n")
        _write(
            tmp_path,
            CH31,
            r"$\sigma_L=\arccos(n^T\hat v)$, $\psi(x(T))=0$, $v_r=v_B-v_w(r_B,t)$." + "\n",
        )
        assert [f for f in scan(tmp_path) if f["file"] in {CH25, CH31}] == []

    def test_ch31_rules_do_not_fire_outside_their_chapter(self, tmp_path: Path) -> None:
        other = "articles/The_Physics_of_Golf/quarto/ch10_energy_transfer.qmd"
        _write(tmp_path, other, r"Spin loft is $\Phi=\arccos(n^T\hat v)$." + "\n")
        assert [f for f in scan(tmp_path) if f["file"] == other] == []


def test_registry_carries_the_ch25_ch31_rows() -> None:
    registry = load_symbol_registry(SYMBOL_REGISTRY_PATH.read_text(encoding="utf-8"))
    assert registry.reserved("sigma_L").tex == r"$\sigma_L$"
    assert registry.reserved("psi").tex == r"$\psi$"
    assert registry.reserved("v_w").tex == r"$v_w$"


def test_real_ch25_ch31_chapters_have_no_new_lint_findings() -> None:
    findings = [f for f in scan(REPO_ROOT) if f["file"] in {CH25, CH31}]
    assert findings == []
