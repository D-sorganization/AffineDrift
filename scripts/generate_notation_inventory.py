#!/usr/bin/env python3
"""Write data/agent/notation_inventory.json from NOTATION.md (#5596).

python3 -m scripts.generate_notation_inventory
``python3 -m scripts.check_agent_registries --check`` fails when it is stale.
"""

from __future__ import annotations

import logging
import sys

from src.tools import notation_inventory

logger = logging.getLogger(__name__)


def main() -> int:
    """Regenerate the inventory file."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    path = notation_inventory.INVENTORY_PATH
    path.write_text(notation_inventory.expected_inventory(), encoding="utf-8", newline="\n")
    logger.info("wrote %s", path.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
