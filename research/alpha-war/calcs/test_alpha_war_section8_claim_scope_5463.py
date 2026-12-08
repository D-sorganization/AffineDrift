"""§8.1 must not assert guaranteed or universal dominance of the hand couple (#5463)."""

from __future__ import annotations

import unittest
from pathlib import Path

CALCS_DIR = Path(__file__).resolve().parent
ALPHA_WAR_DIR = CALCS_DIR.parent


def _find_draft_path() -> Path:
    """Return alpha-war-v1.md if present, else alpha-war-v0.md."""
    v1 = ALPHA_WAR_DIR / "draft" / "alpha-war-v1.md"
    return v1 if v1.exists() else ALPHA_WAR_DIR / "draft" / "alpha-war-v0.md"


def _section_8_1_text() -> str:
    """Return the §8.1 body, from its heading up to the §8.2 heading."""
    draft = _find_draft_path().read_text(encoding="utf-8")
    start = draft.index("## 8.1")
    end = draft.index("## 8.2")
    return draft[start:end]


class TestAlphaWarSection81ClaimScope(unittest.TestCase):
    """Acceptance #5463: no 'guaranteeing'/'overpowers'/universal-sign rhetoric in §8.1."""

    def test_no_unconditional_dominance_phrasing(self) -> None:
        """§8.1 must not claim the transport moment always or universally wins."""
        section = _section_8_1_text().lower()
        banned = (
            "easily overwhelms",
            "completely overwhelms",
            "ensuring that:",
            "universal negative reversal",
            "every validated, peer-reviewed 3d inverse-dynamics dataset",
        )
        for phrase in banned:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, section)

    def test_layer_1_net_moment_is_scoped_to_representative_inputs(self) -> None:
        """The +30 N·m result must be presented as an input-dependent case, not a theorem."""
        section = _section_8_1_text().lower()
        self.assertIn("representative", section)
        self.assertIn("does not guarantee", section)

    def test_layer_2_reversal_is_limited_to_cited_studies(self) -> None:
        """The negative-reversal claim must be bounded to the cited open models."""
        section = _section_8_1_text().lower()
        self.assertIn("not a census", section)
        self.assertIn("protocols 1 and 5", section)

    def test_layer_1_identity_and_worked_example_retained(self) -> None:
        """Qualifying the rhetoric must not delete the identity or its numbers."""
        section = _section_8_1_text()
        self.assertIn(r"M_{\alpha,G} = C_{\alpha,M} - d_{G/M} R_y", section)
        self.assertIn(r"+30\text{ N}\cdot\text{m} > 0", section)
        self.assertIn("+21.6", section)
        self.assertIn("+54.0", section)


if __name__ == "__main__":
    unittest.main()
