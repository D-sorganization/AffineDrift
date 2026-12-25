#!/usr/bin/env python3
"""Synchronize canonical frontend assets to mirrored locations.

This repository has historical duplication across root/src/_site trees.
To control drift safely, we synchronize only explicitly-mapped files that are
expected to remain byte-identical.

Usage:
  python3 scripts/sync_frontend_assets.py           # apply sync
  python3 scripts/sync_frontend_assets.py --check   # fail on drift
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SyncMap:
    source: str
    mirrors: tuple[str, ...]


CANONICAL_JS_NAMES = (
    "accessibility.js",
    "bibliography.js",
    "cf-cp-explorer.js",
    "cf-cp-explorer-ui.js",
    "counterfactual-ledger-rollout.js",
    "counterfactual-ledger-ui.js",
    "dark-mode-toggle.js",
    "dataset-explorer.js",
    "dataset-explorer-ui.js",
    "dcr-visualizer.js",
    "dcr-visualizer-ui.js",
    "drift-control-sandbox.js",
    "drift-control-sandbox-ui.js",
    "equation-runtime-gate.js",
    "forms.js",
    "history.js",
    "home.js",
    "main.js",
    "metrics.js",
    "momentum-energy-ledger.js",
    "navigation.js",
    "notes-workspace.js",
    "page-feedback.js",
    "podcast-player.js",
    "rotation-converter.js",
    "rotation-converter-ui.js",
    "rotation-converter-viz.js",
    "search-maturity-badge.js",
    "search-lazy-loader.js",
    "section-fade.js",
    "arm-viewer.js",
    "arm-viewer-data.js",
    "motion-clip-viewer.js",
    "motion-clip-data.js",
    "swing-viewer.js",
    "swing-viewer-data.js",
    "service-worker-updates.js",
    "service-worker-utils.js",
    "symbol-hover.js",
    "ui-components.js",
    "utils.js",
    "ztcf-explorer.js",
    "ztcf-explorer-ui.js",
)


SYNC_MAPS: tuple[SyncMap, ...] = (
    SyncMap(source="css/rotation-converter.css", mirrors=("_site/css/rotation-converter.css",)),
    # css/ is the canonical source; _site/css/ is the Quarto-served mirror.
    # src/css/ has been removed (issue #1382); deploy_assets.py now reads from css/ directly.
    SyncMap(source="css/dcr-visualizer.css", mirrors=("_site/css/dcr-visualizer.css",)),
    SyncMap(
        source="css/drift-control-sandbox.css",
        mirrors=("_site/css/drift-control-sandbox.css",),
    ),
    SyncMap(source="css/ztcf-explorer.css", mirrors=("_site/css/ztcf-explorer.css",)),
    SyncMap(
        source="css/search-metrics.css",
        mirrors=("_site/css/search-metrics.css",),
    ),
    SyncMap(
        source="css/print.css",
        mirrors=("_site/css/print.css",),
    ),
    SyncMap(
        source="css/bibliography.css",
        mirrors=("_site/css/bibliography.css",),
    ),
    SyncMap(
        source="css/critics-corner.css",
        mirrors=("_site/css/critics-corner.css",),
    ),
    SyncMap(
        source="css/resources.css",
        mirrors=("_site/css/resources.css",),
    ),
    # NOTE: styles.css is NOT a byte-identical mirror. _site/styles.css is the
    # flattened CSS bundle produced by scripts/bundle_css.py (issue #3219): the
    # canonical styles.css keeps its modular @import graph, while the bundle
    # inlines that graph into a single render-blocking stylesheet. Bundle
    # freshness is validated by `python3 scripts/bundle_css.py --check`, not by
    # byte-equality here.
) + tuple(
    # js/ is canonical; every runtime module must reach the deploy mirror.
    SyncMap(source=f"js/{name}", mirrors=(f"_site/js/{name}",))
    for name in CANONICAL_JS_NAMES
)

# These are intentionally different architectures and are not synchronized.
# (The "script.js vs docs/script.js" entry was removed when the dead legacy
# monolith script.js was deleted in the 2026-06-09 quality audit.)
INTENTIONAL_DIVERGENCE: tuple[str, ...] = ()


def sha256(path: Path) -> str:
    """Return the SHA-256 hex digest of a file's contents.

    Parameters
    ----------
    path : Path
        File to hash.

    Returns
    -------
    str
        Lowercase hex-encoded SHA-256 digest.
    """
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sync_one(repo_root: Path, mapping: SyncMap, check_only: bool) -> list[str]:
    """Synchronize one source file to all its configured mirror paths.

    Parameters
    ----------
    repo_root : Path
        Absolute path to the repository root.
    mapping : SyncMap
        Source-to-mirrors mapping to apply.
    check_only : bool
        When True, report drift without copying files.

    Returns
    -------
    list[str]
        Human-readable status messages for each mirror checked.
    """
    source = repo_root / mapping.source
    if not source.exists():
        return [f"MISSING SOURCE: {mapping.source}"]

    issues: list[str] = []
    src_hash = sha256(source)

    for mirror_rel in mapping.mirrors:
        mirror = repo_root / mirror_rel
        mirror.parent.mkdir(parents=True, exist_ok=True)

        if not mirror.exists():
            if check_only:
                issues.append(f"MISSING MIRROR: {mirror_rel}")
            else:
                shutil.copy2(source, mirror)
                issues.append(f"SYNCED: {mapping.source} -> {mirror_rel}")
            continue

        mirror_hash = sha256(mirror)
        if mirror_hash != src_hash:
            if check_only:
                issues.append(f"DRIFT: {mapping.source} != {mirror_rel}")
            else:
                shutil.copy2(source, mirror)
                issues.append(f"SYNCED: {mapping.source} -> {mirror_rel}")

    return issues


def main() -> int:
    """Entry point: parse CLI args, run all sync maps, and return an exit code.

    Returns
    -------
    int
        0 if no drift (or drift was corrected); 1 if ``--check`` detected drift.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description="Sync canonical frontend assets")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check mode: report drift and exit non-zero without modifying files",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent

    logger.info("Canonical sync maps:")
    for m in SYNC_MAPS:
        logger.info("- %s -> %s", m.source, ", ".join(m.mirrors))

    logger.info("Intentional divergence (not synced):")
    for item in INTENTIONAL_DIVERGENCE:
        logger.info("- %s", item)

    findings: list[str] = []
    for mapping in SYNC_MAPS:
        findings.extend(sync_one(repo_root, mapping, check_only=args.check))

    if not findings:
        logger.info("No drift detected.")
        return 0

    logger.info("Findings:")
    for f in findings:
        logger.info("- %s", f)

    if args.check:
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
