"""Expose the §8.1 claim-scope wording guard to repository pytest (#5463)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_CALCS_TEST = (
    Path(__file__).resolve().parents[1]
    / "research/alpha-war/calcs/test_alpha_war_section8_claim_scope_5463.py"
)
_spec = importlib.util.spec_from_file_location("alpha_war_section8_claim_scope_tests", _CALCS_TEST)
if _spec is None or _spec.loader is None:
    raise ImportError(f"Unable to load Alpha War §8.1 claim-scope tests from {_CALCS_TEST}")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

TestAlphaWarSection81ClaimScope = _mod.TestAlphaWarSection81ClaimScope
