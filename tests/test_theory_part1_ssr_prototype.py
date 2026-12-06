"""#5253: branch-local MathML SSR prototype for Theory Part 1."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.theory_part1_ssr_prototype import (
    CURRENT_LABEL,
    SSR_LABEL,
    SSR_METADATA,
    build_delta,
    main,
    prepare_ssr_page,
    render_command,
    strip_client_math_runtime,
)

LOADER = (
    "<script>\n"
    "function adLoadMathJax() {\n"
    '  const mathjax = "https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-chtml.js";\n'
    "}\n"
    "</script>"
)
GATE = '<script src="/js/equation-runtime-gate.js"></script>'
BOOTSTRAP = '<script src="/site_libs/bootstrap/bootstrap.min.js"></script>'
MATHML = '<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>x</mi></math>'


def test_ssr_override_is_pandoc_mathml_and_leaves_production_config() -> None:
    root = Path(__file__).resolve().parents[1]
    quarto = (root / "_quarto.yml").read_text(encoding="utf-8")
    assert SSR_METADATA == "html-math-method:mathml"
    assert "=" not in SSR_METADATA
    assert "method: mathjax" in quarto
    assert "html-math-method:mathml" not in quarto


def test_strip_removes_client_math_runtime_and_keeps_mathml() -> None:
    page = f"<head>{LOADER}{GATE}{BOOTSTRAP}</head><body>{MATHML}</body>"
    stripped = strip_client_math_runtime(page)
    assert "adLoadMathJax" not in stripped
    assert "equation-runtime-gate.js" not in stripped
    assert "tex-chtml.js" not in stripped
    assert "bootstrap.min.js" in stripped
    assert "<math" in stripped


def test_prepare_ssr_page_writes_stripped_html(tmp_path: Path) -> None:
    html_path = tmp_path / "theory-part1.html"
    html_path.write_text(f"<head>{LOADER}</head><body>{MATHML}</body>", encoding="utf-8")
    prepare_ssr_page(html_path)
    written = html_path.read_text(encoding="utf-8")
    assert "adLoadMathJax" not in written
    assert "<math" in written


def test_prepare_ssr_page_rejects_output_without_mathml(tmp_path: Path) -> None:
    html_path = tmp_path / "theory-part1.html"
    html_path.write_text(
        f"<head>{LOADER}</head><body><span class='math'>$x$</span></body>", encoding="utf-8"
    )
    with pytest.raises(RuntimeError, match="MathML"):
        prepare_ssr_page(html_path)


def test_render_command_adds_mathml_only_for_the_prototype() -> None:
    current = render_command(None)
    prototype = render_command(SSR_METADATA)
    assert "-M" not in current
    assert prototype[prototype.index("-M") + 1] == SSR_METADATA
    assert "_quarto.yml" not in prototype


def test_build_delta_is_ssr_minus_current() -> None:
    delta = build_delta(12.0, 14.5)
    assert delta[CURRENT_LABEL] == 12.0
    assert delta[SSR_LABEL] == 14.5
    assert delta["delta_seconds"] == pytest.approx(2.5)


def test_dry_run_prints_commands_without_rendering() -> None:
    with patch("scripts.theory_part1_ssr_prototype.render_variant") as render_mock:
        exit_code = main(["--dry-run"])
    assert exit_code == 0
    render_mock.assert_not_called()


@patch("scripts.theory_part1_ssr_prototype.prepare_ssr_page")
@patch("scripts.theory_part1_ssr_prototype.render_variant", return_value=3.25)
def test_ssr_variant_strips_after_render(render_mock: object, prepare_mock: object) -> None:
    exit_code = main(["--variant", "ssr"])
    assert exit_code == 0
    render_mock.assert_called_once_with(SSR_METADATA)
    prepare_mock.assert_called_once()


@patch("scripts.theory_part1_ssr_prototype.subprocess.run")
def test_render_variant_raises_when_quarto_fails(run_mock: object) -> None:
    from scripts.theory_part1_ssr_prototype import render_variant

    run_mock.return_value = subprocess.CompletedProcess(
        args=[],
        returncode=1,
        stdout="",
        stderr="render failed",
    )
    with patch("scripts.theory_part1_ssr_prototype._quarto_available", return_value=True):
        with pytest.raises(RuntimeError, match="render failed"):
            render_variant(None)
