#!/usr/bin/env python3
"""Branch-local MathML SSR prototype for Theory Part 1 (#5253).

Renders ``articles/theory-part1.qmd`` without editing ``_quarto.yml``.
The SSR variant passes ``-M html-math-method:mathml`` and then removes the
client MathJax loader from that rendered HTML only. Production stays on MathJax.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[1]
THEORY_RELATIVE = Path("articles") / "theory-part1.qmd"
SITE_HTML = Path("_site") / "articles" / "theory-part1.html"
SSR_METADATA = "html-math-method:mathml"
CURRENT_LABEL = "current_mathjax"
SSR_LABEL = "ssr_mathml"
CLIENT_MATH_MARKERS = (
    "adloadmathjax",
    "tex-chtml.js",
    "equation-runtime-gate.js",
    "cdn.jsdelivr.net/npm/mathjax",
)
SCRIPT_BLOCK = re.compile(r"<script\b[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL)


def strip_client_math_runtime(html: str) -> str:
    """Remove client MathJax runtime tags from one rendered page.

    Preconditions: ``html`` is a Quarto HTML document.
    Postcondition: script blocks that load MathJax or the equation gate are gone.
    """

    def _keep(match: re.Match[str]) -> str:
        block = match.group(0)
        if any(marker in block.lower() for marker in CLIENT_MATH_MARKERS):
            return ""
        return block

    return SCRIPT_BLOCK.sub(_keep, html)


def render_command(metadata: str | None) -> list[str]:
    """Quarto command for Theory Part 1. ``metadata`` is the SSR override only."""
    source = REPO_ROOT / THEORY_RELATIVE
    if not source.is_file():
        raise FileNotFoundError(f"missing source file: {source}")
    command = [
        "quarto",
        "render",
        THEORY_RELATIVE.as_posix(),
        "--to",
        "html",
        "--no-cache",
    ]
    if metadata is not None:
        command.extend(["-M", metadata])
    return command


def _quarto_available() -> bool:
    return shutil.which("quarto") is not None


def render_variant(metadata: str | None) -> float:
    """Render Theory Part 1 into ``_site`` and return wall-clock seconds."""
    if not _quarto_available():
        raise RuntimeError("quarto is not on PATH; install Quarto to render the prototype")
    command = render_command(metadata)
    logger.info("rendering Theory Part 1 metadata=%s", metadata)
    start = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    elapsed = time.perf_counter() - start
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout)[-2000:]
        raise RuntimeError(f"quarto render failed: {detail}")
    return elapsed


def prepare_ssr_page(html_path: Path) -> None:
    """Strip client MathJax from an SSR render and require MathML output."""
    if not html_path.is_file():
        raise FileNotFoundError(f"missing rendered page: {html_path}")
    stripped = strip_client_math_runtime(html_path.read_text(encoding="utf-8"))
    if "<math" not in stripped.lower():
        raise RuntimeError("SSR render did not emit MathML; production math was left unchanged")
    html_path.write_text(stripped, encoding="utf-8")


def variant_payload(label: str, seconds: float, html_path: Path) -> dict[str, object]:
    """JSON summary for one timed render. Production config is never switched."""
    metadata = SSR_METADATA if label == SSR_LABEL else None
    return {
        "label": label,
        "seconds": seconds,
        "html": html_path.as_posix(),
        "production_switched": False,
        "ssr_metadata": metadata,
    }


def build_delta(current_seconds: float, ssr_seconds: float) -> dict[str, float]:
    """Return labelled wall times and the SSR-minus-current delta."""
    return {
        CURRENT_LABEL: current_seconds,
        SSR_LABEL: ssr_seconds,
        "delta_seconds": ssr_seconds - current_seconds,
    }


def _selected_variant(args: list[str]) -> str:
    if "--variant" not in args:
        raise ValueError("pass --variant current|ssr or --dry-run")
    index = args.index("--variant")
    if index + 1 >= len(args):
        raise ValueError("missing variant name")
    return args[index + 1]


def run_variant(name: str) -> dict[str, object]:
    """Render one variant. SSR also strips the client MathJax loader."""
    html_path = REPO_ROOT / SITE_HTML
    if name == "current":
        return variant_payload(CURRENT_LABEL, render_variant(None), html_path)
    if name == "ssr":
        seconds = render_variant(SSR_METADATA)
        prepare_ssr_page(html_path)
        return variant_payload(SSR_LABEL, seconds, html_path)
    raise ValueError(f"unknown variant: {name}")


def _emit(payload: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(payload, indent=2) + "\n")


def main(argv: list[str] | None = None) -> int:
    """CLI entry. ``--dry-run`` prints commands; ``--variant`` renders one build."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = sys.argv[1:] if argv is None else argv
    if "--dry-run" in args:
        _emit(
            {
                "current_command": render_command(None),
                "ssr_command": render_command(SSR_METADATA),
                "production_switched": False,
            }
        )
        return 0
    try:
        _emit(run_variant(_selected_variant(args)))
    except ValueError as exc:
        logger.error("%s", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
