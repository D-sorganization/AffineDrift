"""Print the golden nullspace table and write the schematic artifacts."""

from __future__ import annotations

from scripts.grf_observability.artifacts import write_artifacts
from scripts.grf_observability.counts import nullspace_table
from scripts.grf_observability.rank_bundle import write_rank_bundle


def main() -> int:
    """Write the rank table, the JSON and SVG artifacts, then the bundle pinning them."""
    for row in nullspace_table():
        print(
            f"{row.frame:7} {row.configuration:16} "
            f"nullity={row.nullity:<2} checks={row.redundant_checks:<2} "
            f"channels={row.measured_channels}"
        )
    print(write_artifacts())
    print(write_rank_bundle())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
