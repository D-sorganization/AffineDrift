#!/usr/bin/env python3
"""CLI for the CF/CP explorer payload projection (#5917, WP-6).

The projection lives in ``src/tools/build_cf_cp_explorer_payload.py`` so the
article build and the explorer can import it; this wrapper only exposes it on
the command line. It refuses to emit anything unless the bundle is the
owner-approved one recorded on #5915.
"""

from __future__ import annotations

import sys

from src.tools.build_cf_cp_explorer_payload import main

if __name__ == "__main__":
    sys.exit(main())
