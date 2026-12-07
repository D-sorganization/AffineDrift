"""Print the golden nullspace table and write the schematic artifacts."""

from __future__ import annotations

from scripts.grf_observability.artifacts import write_artifacts
from scripts.grf_observability.counts import nullspace_table


def main() -> int:
    """Write the user-facing rank table, then the JSON and SVG artifacts."""
    for row in nullspace_table():
        print(
            f"{row.frame:7} {row.configuration:16} "
            f"nullity={row.nullity:<2} checks={row.redundant_checks:<2} "
            f"channels={row.measured_channels}"
        )
    print(write_artifacts())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
