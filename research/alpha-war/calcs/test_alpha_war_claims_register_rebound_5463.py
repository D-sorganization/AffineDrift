"""Claim-register Key Finding on shaft rebound must match the stored Study 6 outputs (#5463).

Acceptance bullet 5 of #5463 removes unsupported "overpowers"-style conclusions from
the claim register as well as from §7.6 and §8.1. Key Finding 2 in
``work/03_claims.md`` restated the uncited 400+ N / -25 to -35 N·m figures as a
demonstrated result that "overwhelmingly" dominates wrist capacity. These tests pin
that bullet to the stored matched 3-link rollout in ``alpha_war_calculations.json``
and keep the 11° / 465 N row labelled as the hypothetical Table 7.11 example.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

CALCS_DIR = Path(__file__).resolve().parent
ALPHA_WAR_DIR = CALCS_DIR.parent
CLAIMS_PATH = ALPHA_WAR_DIR / "work" / "03_claims.md"
CALCS_JSON = CALCS_DIR / "alpha_war_calculations.json"
BULLET_PREFIX = "- **Shaft Elastic Rebound:**"
REGISTER_COLUMNS = 6
_UNESCAPED_PIPE = re.compile(r"(?<!\\)\|")


def _key_findings_text() -> str:
    """Return the Key Findings block, from its heading up to the next horizontal rule."""
    text = CLAIMS_PATH.read_text(encoding="utf-8")
    start = text.index("### Key Findings of the Adjudication")
    end = text.index("\n---", start)
    return text[start:end]


def _shaft_rebound_bullet() -> str:
    """Return the single Key Findings bullet on shaft elastic rebound."""
    lines = [
        line.strip()
        for line in _key_findings_text().splitlines()
        if line.strip().startswith(BULLET_PREFIX)
    ]
    if len(lines) != 1:
        raise AssertionError(f"expected one shaft-rebound bullet, found {len(lines)}")
    return lines[0]


def _study6() -> dict[str, dict[str, float]]:
    """Return the stored Study 6 block of the calculation JSON."""
    data = json.loads(CALCS_JSON.read_text(encoding="utf-8"))
    study: dict[str, dict[str, float]] = data["study_6_shaft_flex_contribution"]
    return study


class TestClaimsRegisterShaftRebound5463(unittest.TestCase):
    """Acceptance #5463 bullet 5, applied to the claim register's Key Findings."""

    def test_no_unsupported_dominance_wording(self) -> None:
        """The bullet must not present uncited loads as dominating wrist capacity."""
        bullet = _shaft_rebound_bullet().lower()
        banned = ("overwhelmingly", "dominating", "overpower", "guarantee", "alone produces")
        for phrase in banned:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, bullet)

    def test_cites_stored_matched_rollout_values(self) -> None:
        """Model numbers quoted in the bullet must round from the stored rollout."""
        rollout = _study6()["upstream_drift_matched_3link_study"]
        bullet = _shaft_rebound_bullet()
        expected = (
            f"{rollout['shaft_deflection_deg']:.2f}",
            f"{rollout['shaft_elastic_moment_nm']:+.2f}",
            f"{rollout['shaft_interface_force_norm_n']:.1f}",
        )
        for token in expected:
            with self.subTest(token=token):
                self.assertIn(token, bullet)
        self.assertIn("alpha_war_calculations.json", bullet)
        self.assertIn("Table 7.10", bullet)

    def test_assumed_inputs_are_labelled_hypothetical(self) -> None:
        """The 11° / 465 N / +10 N·m row stays a hypothetical Table 7.11 example."""
        assumed = _study6()["two_hand_beam_rebound_wrench_model"]
        bullet = _shaft_rebound_bullet()
        self.assertIn(f"{assumed['opposed_hand_force_magnitude_n_assumed']:.0f}", bullet)
        self.assertIn(f"{assumed['lead_deflection_deg']:.0f}", bullet)
        self.assertIn("hypothetical", bullet.lower())
        self.assertIn("Table 7.11", bullet)
        self.assertNotIn("400+", bullet)


class TestClaimsRegisterTableShape(unittest.TestCase):
    """Markdown reformatting must not split table cells (Gemini review on #6148)."""

    @staticmethod
    def _register_rows() -> list[tuple[int, str]]:
        """Return ``(line number, text)`` for every claim-register table row."""
        lines = CLAIMS_PATH.read_text(encoding="utf-8").splitlines()
        return [
            (number, line)
            for number, line in enumerate(lines, start=1)
            if line.startswith("| **CLM-")
        ]

    def test_every_claim_row_has_six_columns(self) -> None:
        """Unescaped ``|`` inside a cell, such as absolute-value bars, adds columns."""
        rows = self._register_rows()
        self.assertGreater(len(rows), 20)
        for number, line in rows:
            with self.subTest(line=number):
                columns = len(_UNESCAPED_PIPE.findall(line)) - 1
                self.assertEqual(columns, REGISTER_COLUMNS, line[:60])

    def test_absolute_value_math_uses_lvert_rvert_not_bare_bars(self) -> None:
        """CLM-SGN-06 and CLM-MCH-04 write norms with \\lvert/\\rvert, not a bare ``|``."""
        by_id = {line.split("|")[1].strip(" *"): line for _, line in self._register_rows()}
        for claim in ("CLM-SGN-06", "CLM-MCH-04"):
            with self.subTest(claim=claim):
                row = by_id[claim]
                self.assertIn("\\lvert", row)
                self.assertIn("\\rvert", row)


if __name__ == "__main__":
    unittest.main()
