"""Render the private #5911 teaching views from one checked run, outside the site build."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.generate_counterfactual_ledger_view import _write_atomically
from scripts.generate_counterfactual_teaching_bundle import CONTRACT_ERRORS
from src.affine_control.counterfactual_ledger_view import project_ledger_view
from src.affine_control.counterfactual_teaching_bundle import (
    REPO_ROOT,
    TEACHING_BUNDLE_SETTINGS_PATH,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)

DRAFT = REPO_ROOT / "docs/development/counterfactual-views.qmd"
ASSETS = (
    "js/counterfactual-ledger-rollout.js",
    "js/counterfactual-ledger-ui.js",
    "docs/development/counterfactual-views.js",
    "css/tokens/colors.css",
    "css/tokens/spacing.css",
    "css/counterfactual-views.css",
)


def page_data(settings_path: Path) -> str:
    """Embed only the existing ledger and the corresponding single-run fields as inert JSON."""
    settings = load_teaching_bundle_settings(settings_path)
    bundle = build_teaching_bundle(settings)
    ledger = project_ledger_view(bundle, plant=settings.plant)
    fields = "provenance control_hold t q v u_ref u_rollout x_ref_0 x_rollout_0".split()
    payload = {"ledger": ledger, "trajectory": {key: bundle[key] for key in fields}}
    return json.dumps(payload, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")


def _render(payload: str) -> str:
    source = DRAFT.read_text(encoding="utf-8")
    marker = "__TEACHING_RUN__"
    if source.count(marker) != 1:
        raise ValueError("expected one teaching run in the draft template")
    with TemporaryDirectory(prefix="counterfactual-") as folder:
        stage = Path(folder)
        # Never inherit the website project's render hooks, even with a repo-local TMPDIR.
        (stage / "_quarto.yml").write_text("project: {type: default}\n", encoding="utf-8")
        for asset in ASSETS:
            shutil.copyfile(REPO_ROOT / asset, stage / Path(asset).name)
        draft = stage / DRAFT.name
        draft.write_text(source.replace(marker, payload), encoding="utf-8")
        subprocess.run(
            ["quarto", "render", draft.name, "--no-execute", "--quiet"],
            check=True,
            cwd=stage,
        )
        return draft.with_suffix(".html").read_text(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    """Build the offline HTML draft. Leave any previous output intact on failure."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", type=Path, default=TEACHING_BUNDLE_SETTINGS_PATH)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.out.suffix.lower() != ".html" or REPO_ROOT / "_site" in args.out.resolve().parents:
        parser.error("choose an .html draft outside _site")
    try:
        _write_atomically(args.out, _render(page_data(args.settings)))
    except (*CONTRACT_ERRORS, OSError, subprocess.CalledProcessError) as error:
        print(f"teaching views unavailable — {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
