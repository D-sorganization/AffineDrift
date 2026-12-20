"""Audit 3042 regressions for PR 5977: hardcoded path, clearance, fail-open, slug."""

from __future__ import annotations

import unittest
from pathlib import Path

CALCS = Path(__file__).resolve().parent
ALPHA_WAR = CALCS.parent
SUITE = CALCS / "alpha_war_sensitivity_suite.py"
README = CALCS / "README.md"
PENDING = ALPHA_WAR / "CLEARANCE_PENDING.md"
SOURCE_CLEARANCE_TEST = CALCS / "test_alpha_war_source_clearance.py"
CORPUS_TEST = CALCS / "test_corpus_gitignore.py"


class TestAudit3042Regressions(unittest.TestCase):
    """P0 defects from audit 3042 must stay fixed."""

    def test_no_hardcoded_local_upstream_path(self) -> None:
        for path in (SUITE, README):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("/home/", text, msg=str(path))
            self.assertNotIn("dieterolson", text, msg=str(path))
            self.assertNotIn("C:\\Users\\", text, msg=str(path))

    def test_suite_resolves_upstream_root_from_env(self) -> None:
        text = SUITE.read_text(encoding="utf-8")
        self.assertIn("UPSTREAMDRIFT_ROOT", text)
        self.assertIn("_resolve_upstream_drift_root", text)

    def test_register_covers_clr02_to_clr05(self) -> None:
        register = PENDING.read_text(encoding="utf-8").split("## Clearance status register")[1]
        for clr_id in ("CLR-02", "CLR-03", "CLR-04", "CLR-05"):
            row = next(ln for ln in register.splitlines() if ln.startswith(f"| {clr_id} "))
            self.assertIn("not cleared", row, msg=clr_id)

    def test_no_fail_open_git_skip(self) -> None:
        for path in (SOURCE_CLEARANCE_TEST, CORPUS_TEST):
            self.assertNotIn("skipTest", path.read_text(encoding="utf-8"), msg=str(path))

    def test_no_private_slug_bypass(self) -> None:
        text = SOURCE_CLEARANCE_TEST.read_text(encoding="utf-8")
        self.assertNotIn("_PRIVATE_SLUG", text)
        self.assertNotIn('join(("post"', text)


if __name__ == "__main__":
    unittest.main()
