"""Verify Tools pins cited by the green-simulation article (#5601)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.cli_output import write_stderr, write_stdout
from src.tools.green_simulation_provider_pins import (
    GREEN_SIMULATION_TOOLS_PINS,
    article_pin_findings,
    verify_source_pins,
)

ROOT = Path(__file__).resolve().parent.parent
ARTICLE = ROOT / "articles" / "green-simulation.qmd"


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint.

    Pre: ``--root`` contains ``articles/green-simulation.qmd``.
    Post: return 0 only when every governed pin commit is cited and, unless
    ``--skip-remote``, every sourced needle is present in the pinned file.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--skip-remote",
        action="store_true",
        help="Check the article citation only; do not fetch pinned Tools files.",
    )
    args = parser.parse_args(argv)
    article = args.root / "articles" / "green-simulation.qmd"
    try:
        text = article.read_text(encoding="utf-8")
        findings = article_pin_findings(text, GREEN_SIMULATION_TOOLS_PINS)
        if not args.skip_remote:
            findings.extend(verify_source_pins(GREEN_SIMULATION_TOOLS_PINS))
    except (OSError, ValueError) as error:
        write_stderr(str(error))
        return 1
    if findings:
        for line in findings:
            write_stderr(line)
        return 1
    write_stdout(f"green-simulation Tools pins verified: {len(GREEN_SIMULATION_TOOLS_PINS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
