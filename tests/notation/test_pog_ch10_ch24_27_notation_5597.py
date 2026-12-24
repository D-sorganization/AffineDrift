"""Failing-first notation contract for PoG Ch. 10 and Ch. 24-27 (Refs #5597).

NOTATION.md reserves uppercase $G(x)$ for the control-affine input map
(NOTATION.md:203), lowercase $g(q)$ for generalized gravity (NOTATION.md:213),
$d$ for the sensorimotor delay and $T_a$ for the activation time constant
(NOTATION.md:523-524). These tests pin the lint that keeps Ch. 10 and
Ch. 24-27 from re-introducing the drift those reservations forbid.
"""

from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

import pytest

from src.tools.pog_ch10_ch24_27_notation import (
    AuditReport,
    NotationContractError,
    NotationFinding,
    audit_chapter_text,
    audit_repo_slice,
    extract_math_spans,
    main,
    validate_discount_factor,
    validate_time_param,
    verify_notation_md_reservations,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
CH10 = "ch10_energy_transfer.qmd"
CH25_SOURCE = REPO_ROOT / "articles/The_Physics_of_Golf/quarto/ch25_motor_learning.qmd"


def _pinned_ch25_body() -> str:
    """Return a Ch. 25 body carrying only the pinned line, at its pinned position."""
    line = CH25_SOURCE.read_text(encoding="utf-8").splitlines()[214]
    return "\n" * 214 + line + "\n"


def _ids(findings: tuple[NotationFinding, ...]) -> set[str]:
    return {f.rule_id for f in findings}


def test_ch10_rejects_uppercase_G_gravity_in_eom() -> None:
    sample = "$$\nM(q)\\ddot{q} + h(q,\\dot{q}) + G = \\tau\n$$\n"
    findings = audit_chapter_text(CH10, sample)
    assert [f.rule_id for f in findings] == ["pog-ch10-upper-G-gravity"]
    assert findings[0].line == 2


def test_ch10_rejects_the_unspaced_compact_eom_form() -> None:
    sample = "Two links give $M\\ddot q+h+G=\\tau$ below.\n"
    findings = audit_chapter_text(CH10, sample)
    assert [f.rule_id for f in findings] == ["pog-ch10-upper-G-gravity"]
    assert findings[0].line == 1


def test_ch10_accepts_canonical_lowercase_g_gravity() -> None:
    sample = "$$\nM(q)\\dot{v} + C(q,v)v + g(q) = B(q)u\n$$\n"
    assert audit_chapter_text(CH10, sample) == ()


def test_ch10_keeps_reserved_control_affine_G_unflagged() -> None:
    sample = "The plant is $\\dot x=f(x)+G(x)u$ with gravity $g(q)$.\n"
    assert audit_chapter_text(CH10, sample) == ()


def test_ch25_rejects_bare_G_delivery_map_and_bare_g_goal() -> None:
    sample = "Map $y = G(x_{\\mathrm{rel}})$ hits goal $g = y^*$ with delay $L = 0.08$.\n"
    rule_ids = _ids(audit_chapter_text("ch25_motor_learning.qmd", sample))
    assert {"pog-ch25-delivery-G", "pog-ch25-goal-g", "pog-ch24-27-delay-drift"} <= rule_ids


def test_ch25_goal_cue_is_required_so_gravity_stays_clean() -> None:
    sample = "Range follows $R=v_0^2\\sin(2\\alpha)/g$ and $V_g=\\sum_i m_i g_0 y_i$.\n"
    assert audit_chapter_text("ch25_motor_learning.qmd", sample) == ()


def test_ch24_27_rejects_tau_a_and_td_error_index_drift() -> None:
    sample = (
        "Activation $\\tau_a \\dot{a} = e - a$, delay $\\Delta = 0.05$, "
        "TD error $\\delta_k = r_k + \\gamma V(s_{k+1}) - V(s_k)$ with $\\gamma \\le 1$.\n"
    )
    rule_ids = _ids(audit_chapter_text("ch24_optimal_control.qmd", sample))
    assert {
        "pog-ch24-27-activation-tau-a",
        "pog-ch24-27-delay-drift",
        "pog-ch24-25-td-reward-rk",
        "pog-ch24-25-discount-le-one",
    } <= rule_ids


_TAU_A_CHAPTERS = ("ch24_optimal_control.qmd", "ch27_passive_distributed_control.qmd")


@pytest.mark.parametrize("chapter", _TAU_A_CHAPTERS)
@pytest.mark.parametrize(
    "symbol",
    [
        "\\tau_a",
        "\\tau_{a}",
        "\\tau_{ a }",
        "\\tau_{a,i}",
        "\\tau_{a_i}",
        "\\tau_{\\mathrm{a}}",
        "\\tau_{\\text{a}}",
        "\\tau_\\mathrm{a}",
    ],
)
def test_ch24_27_rejects_every_spelling_of_tau_a(chapter: str, symbol: str) -> None:
    sample = f"Activation constant ${symbol} = 0.08$.\n"
    findings = audit_chapter_text(chapter, sample)
    assert [f.rule_id for f in findings] == ["pog-ch24-27-activation-tau-a"]


@pytest.mark.parametrize("chapter", _TAU_A_CHAPTERS)
@pytest.mark.parametrize(
    "symbol",
    [
        "\\tau_{ankle}",
        "\\tau_{ag}",
        "\\tau_{ant}",
        "\\tau_{act}",
        "\\tau_{ankle,i}",
        "\\tau_{\\mathrm{ankle}}",
        "\\tau_{\\text{act}}",
    ],
)
def test_ch24_27_accepts_legitimate_tau_symbols_that_only_start_with_a(
    chapter: str, symbol: str
) -> None:
    sample = f"Joint torque ${symbol} = 12$.\n"
    assert audit_chapter_text(chapter, sample) == ()


def test_discount_qualified_by_a_declared_episode_is_accepted() -> None:
    sample = (
        "Using time index $t$ within an episode,\n\n$$\n"
        "\\delta_t=R_{t+1}+\\gamma V(\\chi_{t+1})-V(\\chi_t),\\qquad 0\\leq\\gamma\\leq1.\n"
        "$$\n"
    )
    assert audit_chapter_text("ch25_motor_learning.qmd", sample) == ()


def test_loss_function_L_is_not_mistaken_for_a_delay() -> None:
    sample = "For a predictor $\\hat y=w^T\\phi$ and target $y$, set $\\mathcal L=\\tfrac12 e^2$.\n"
    assert audit_chapter_text("ch24_optimal_control.qmd", sample) == ()


@pytest.mark.parametrize(
    ("opening", "inner", "closing"),
    [
        ("```python", "", "```"),
        ("~~~", "", "~~~"),
        ("````markdown", "```", "````"),
        ("~~~~", "~~~", "~~~~~"),
    ],
)
def test_code_blocks_and_frontmatter_do_not_false_positive(
    opening: str, inner: str, closing: str
) -> None:
    drift = "$M\\ddot q + h + G = \\tau$"
    sample = f"---\ntitle: {drift}\n---\n{opening}\n{inner}\n{drift}\n{closing}\n{drift}\n"
    assert [s.line for s in extract_math_spans(sample)] == [8]
    assert [f.line for f in audit_chapter_text(CH10, sample)] == [8]


def test_equation_environments_are_scanned_and_keep_line_numbers() -> None:
    text = (
        "Before $x$ prose\n"
        "\\begin{align}\n"
        "M\\ddot q + h + G &= \\tau \\\\\n"
        "\\end{align}\n"
        "\\begin{equation}y = f(x)+G=q\\end{equation}\n"
    )
    assert [s.line for s in extract_math_spans(text)] == [1, 3, 5]
    assert [f.line for f in audit_chapter_text(CH10, text)] == [3, 5]


def test_extract_math_spans_preserves_one_based_lines() -> None:
    text = "---\ntitle: $x$=1\n---\nprose $a$ then\n$$\nb=c\n$$\n"
    spans = extract_math_spans(text)
    assert [(s.line, s.content.strip()) for s in spans] == [(4, "a"), (6, "b=c")]
    assert all(s.line >= 1 for s in spans)


@pytest.mark.content_lint
def test_notation_md_reserves_G_input_map_and_g_gravity() -> None:
    verify_notation_md_reservations(REPO_ROOT / "NOTATION.md")
    with pytest.raises(NotationContractError, match=r"G\(x\)"):
        verify_notation_md_reservations(None, raw_text="Only $g(q)$ is listed.")
    with pytest.raises(NotationContractError, match=r"g\(q\)"):
        verify_notation_md_reservations(None, raw_text="Only $G(x)$ is listed.")


def test_notation_md_requires_the_reservation_sentence_not_only_the_glyph() -> None:
    with pytest.raises(NotationContractError, match="control-affine"):
        verify_notation_md_reservations(
            None, raw_text="| `G` | $G(x)$ | Map |\n| `g` | $g(q)$ | reserved for gravity |\n"
        )
    with pytest.raises(NotationContractError, match="gravity reservation"):
        verify_notation_md_reservations(
            None, raw_text="| `G` | $G(x)$ | uppercase G input map |\n| `g` | $g(q)$ | Vector |\n"
        )


def test_notation_md_rejects_missing_or_non_file_path(tmp_path: Path) -> None:
    with pytest.raises(NotationContractError):
        verify_notation_md_reservations(tmp_path / "absent.md")
    with pytest.raises(NotationContractError):
        verify_notation_md_reservations(tmp_path)


@pytest.mark.content_lint
def test_repo_slice_passes_with_only_the_pinned_ch25_deferral() -> None:
    report = audit_repo_slice(REPO_ROOT)
    assert report.passed is True, f"Unresolved notation drift: {report.findings}"
    assert [(f.path, f.rule_id) for f in report.deferred] == [
        ("articles/The_Physics_of_Golf/quarto/ch25_motor_learning.qmd", "pog-ch25-goal-g")
    ]


_RESERVATIONS = """| Key | Symbol | Name | Convention |
| --- | --- | --- | --- |
| `G` | $G(x)$ | Input map G(x) | uppercase G throughout control-affine equations |
| `g` | $g(q)$ | Gravity vector g(q) | lowercase g is reserved for gravity |
"""


def _mini_repo(tmp_path: Path, drift: dict[str, str] | None = None) -> Path:
    """Build a repo slice whose Ch. 25 still carries the pinned goal drift."""
    (tmp_path / "NOTATION.md").parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / "NOTATION.md").write_text(_RESERVATIONS, encoding="utf-8")
    quarto = tmp_path / "articles" / "The_Physics_of_Golf" / "quarto"
    quarto.mkdir(parents=True, exist_ok=True)
    bodies = {
        "ch10_energy_transfer": "",
        "ch24_motor_control_brain": "",
        "ch25_motor_learning": _pinned_ch25_body(),
        "ch26_remarkable_brain": "",
        "ch27_passive_distributed_control": "",
    }
    bodies.update(drift or {})
    for stem, body in bodies.items():
        (quarto / f"{stem}.qmd").write_text(body, encoding="utf-8")
    return tmp_path


def test_repo_slice_reports_fresh_drift(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path, {"ch26_remarkable_brain": "Delay $\\tau_d = 0.05$.\n"})
    report = audit_repo_slice(root)
    assert report.passed is False
    assert {f.rule_id for f in report.findings} == {"pog-ch24-27-delay-drift"}
    assert report.findings[0].line == 1
    assert [f.rule_id for f in report.deferred] == ["pog-ch25-goal-g"]


def test_repo_slice_defers_only_the_pinned_ch25_drift(tmp_path: Path) -> None:
    report = audit_repo_slice(_mini_repo(tmp_path))
    assert report.passed is True
    assert [(f.path, f.rule_id) for f in report.deferred] == [
        ("articles/The_Physics_of_Golf/quarto/ch25_motor_learning.qmd", "pog-ch25-goal-g")
    ]


def test_repo_slice_fails_when_a_pin_no_longer_matches(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path, {"ch25_motor_learning": "The policy takes y_goal.\n"})
    report = audit_repo_slice(root)
    assert report.passed is False
    assert [f.rule_id for f in report.findings] == ["pog-deferral-expired"]


def test_repo_slice_rejects_a_second_drift_of_the_pinned_rule(tmp_path: Path) -> None:
    body = _pinned_ch25_body() + "The desired outcome is $g^\\star$ again.\n"
    report = audit_repo_slice(_mini_repo(tmp_path, {"ch25_motor_learning": body}))
    assert report.passed is False
    assert [(f.line, f.rule_id) for f in report.findings] == [(216, "pog-ch25-goal-g")]
    assert [f.line for f in report.deferred] == [215]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("\n" + _pinned_ch25_body(), id="moved"),
        pytest.param(_pinned_ch25_body().rstrip() + " Also $g^\\star$.\n", id="edited"),
    ],
)
def test_repo_slice_expires_a_moved_or_edited_pin(tmp_path: Path, body: str) -> None:
    report = audit_repo_slice(_mini_repo(tmp_path, {"ch25_motor_learning": body}))
    assert report.passed is False
    assert {f.rule_id for f in report.findings} == {"pog-ch25-goal-g", "pog-deferral-expired"}
    assert report.deferred == ()


def test_repo_slice_refuses_a_missing_scoped_chapter(tmp_path: Path) -> None:
    root = _mini_repo(tmp_path)
    (root / "articles" / "The_Physics_of_Golf" / "quarto" / "ch25_motor_learning.qmd").unlink()
    with pytest.raises(NotationContractError, match="vacuously"):
        audit_repo_slice(root)


def test_cli_reports_drift_and_contract_errors(tmp_path: Path) -> None:
    assert main(["--repo-root", str(_mini_repo(tmp_path / "clean"))]) == 0
    dirty = _mini_repo(
        tmp_path / "dirty", {"ch24_motor_control_brain": "Delay $L = 0.05$ is the reflex.\n"}
    )
    assert main(["--repo-root", str(dirty)]) == 1
    assert main(["--repo-root", str(tmp_path / "absent")]) == 2


def test_audit_report_rejects_a_forged_passing_verdict() -> None:
    forged = NotationFinding(
        path="a.qmd", line=3, rule_id="pog-ch10-upper-G-gravity", snippet="x", message="m"
    )
    with pytest.raises(NotationContractError, match="verdict"):
        AuditReport(passed=True, findings=(forged,), deferred=())
    with pytest.raises(NotationContractError, match="verdict"):
        AuditReport(passed=True, findings=(), deferred=(forged,))


def test_audit_repo_slice_rejects_a_missing_root(tmp_path: Path) -> None:
    with pytest.raises(NotationContractError):
        audit_repo_slice(tmp_path / "nowhere")


@pytest.mark.parametrize(
    "bad_gamma",
    [True, False, float("nan"), float("inf"), float("-inf"), -0.01, 1.0, 1.05, "0.99", None],
)
def test_validate_discount_factor_rejects_invalid_inputs(bad_gamma: object) -> None:
    with pytest.raises(NotationContractError):
        validate_discount_factor(bad_gamma)  # type: ignore[arg-type]


def test_validate_discount_factor_accepts_valid_bounds() -> None:
    assert validate_discount_factor(0.0) == 0.0
    assert validate_discount_factor(0.99) == 0.99
    assert validate_discount_factor(1.0, episodic=True) == 1.0


@pytest.mark.parametrize(
    "bad_val", [True, False, float("nan"), float("inf"), float("-inf"), -0.001, 0.0, "0.02", None]
)
def test_validate_time_param_rejects_invalid_T_a(bad_val: object) -> None:
    with pytest.raises(NotationContractError):
        validate_time_param(bad_val, name="T_a", allow_zero=False)  # type: ignore[arg-type]


def test_validate_time_param_accepts_zero_delay_and_positive_T_a() -> None:
    assert validate_time_param(0.0, name="d", allow_zero=True) == 0.0
    assert math.isclose(validate_time_param(0.015, name="T_a", allow_zero=False), 0.015)


def test_numeric_guards_survive_python_O(tmp_path: Path) -> None:
    script = (
        f"import sys; sys.path.insert(0, {str(REPO_ROOT)!r})\n"
        "from src.tools.pog_ch10_ch24_27_notation import "
        "NotationContractError, validate_discount_factor, validate_time_param\n"
        "for call in (lambda: validate_discount_factor(True), "
        "lambda: validate_time_param(float('nan'), name='T_a', allow_zero=False)):\n"
        "    try:\n"
        "        call()\n"
        "    except NotationContractError:\n"
        "        pass\n"
        "    else:\n"
        "        raise SystemExit(1)\n"
    )
    probe = tmp_path / "probe.py"
    probe.write_text(script, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-O", str(probe)], capture_output=True, text=True, timeout=120
    )
    assert result.returncode == 0, result.stderr
