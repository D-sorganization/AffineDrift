"""Generate the committed, SHA-256 pinned GRF rank bundle.

The rank cases are the stacked contact maps of @tbl-grf-heel-lift in both
frames, with one column per independent load component. Each carries the exact
rational rank and nullity as its expectation, so the floating-point
singular-value rank in the bundle is an independent check on the symbolic
count rather than a copy of it.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from scripts.grf_observability.constants import ARTIFACT_DIR, FRAMES
from scripts.grf_observability.contacts import (
    FULL_WRENCH,
    heel_lift_sequence,
    independent_contact_map,
)
from scripts.grf_observability.rank_bundle_provenance import (
    RankCaseSpec,
    build_rank_reproducibility_bundle,
    pinned_upstream_commit,
)

BUNDLE_NAME = "rank-bundle.json"
_COUNTS_NAME = "nullspace-counts.json"
_ARTICLE = ("articles", "grf-observability-and-loop-decoupling.qmd")


def heel_lift_rank_cases() -> tuple[RankCaseSpec, ...]:
    """One float64 contact map per heel-lift phase, in frame then phase order."""
    cases = []
    for frame in FRAMES:
        for row in heel_lift_sequence(frame):
            exact = independent_contact_map(frame, FULL_WRENCH, trail_model=row.trail_model)
            cases.append(
                RankCaseSpec(
                    name=f"{frame}_trail_{row.trail_model}",
                    matrix=np.array(exact.tolist(), dtype=np.float64),
                    expected_rank=row.balance_rank,
                    expected_nullity=row.nullity,
                )
            )
    return tuple(cases)


def write_rank_bundle(repo_root: Path | None = None) -> Path:
    """Write ``rank-bundle.json`` beside the artifacts it pins and return its path.

    Preconditions: ``nullspace-counts.json`` and the schematic already exist
    under the artifact directory of ``repo_root``.
    """
    root = Path(__file__).resolve().parents[2] if repo_root is None else Path(repo_root)
    directory = root.joinpath(*ARTIFACT_DIR)
    out_path = directory / BUNDLE_NAME
    build_rank_reproducibility_bundle(
        directory / _COUNTS_NAME,
        heel_lift_rank_cases(),
        directory,
        pinned_upstream_commit(root.joinpath(*_ARTICLE)),
        out_path,
        repo_root=root,
    )
    return out_path
