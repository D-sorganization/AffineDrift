#!/usr/bin/env python3
"""CLI for the MORAD CF/CP bundle ingestion gate (#5915).

The gate itself lives in ``src/tools/morad_cf_cp_bundle.py`` so articles and the
explorer can import it; this wrapper only exposes it on the command line.
"""

from __future__ import annotations

import sys

from src.tools.morad_cf_cp_bundle import main

if __name__ == "__main__":
    sys.exit(main())
