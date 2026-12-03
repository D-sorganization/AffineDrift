"""Contract tests for the Dec 8 owner decision sheet and companion recommendation sheet."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKSHEET_PATH = REPO_ROOT / "docs" / "development" / "dec-8-owner-decision-sheet.md"
RECOMMENDATIONS_PATH = (
    REPO_ROOT / "docs" / "development" / "ad-dec8-owner-decision-sheet-2026-12-02.md"
)

TIER_1_ACTIVE_ISSUES = frozenset(
    {
        5122,
        5134,
        5135,
        5203,
        5206,
        5248,
        5253,
        5365,
        5366,
        5368,
        5369,
        5370,
        5371,
        5393,
        5395,
        5396,
        5397,
        5400,
        5403,
        5408,
        5416,
        5459,
        5461,
        5462,
        5463,
        5550,
        5565,
        5606,
        5632,
        5915,
        5917,
        5923,
    }
)
TIER_3_DEFERRED_ISSUES = frozenset({5172, 5186, 5187, 5201, 5204})
ALL_37_ISSUES = TIER_1_ACTIVE_ISSUES | TIER_3_DEFERRED_ISSUES

ISSUE_HEADING_RE = re.compile(r"^#{3,4}\s+Issue\s+(\d+)\s*$", re.MULTILINE)
TABLE_ISSUE_RE = re.compile(r"^\|\s*\[#(\d+)\]\(", re.MULTILINE)


def _normalize_ws(text: str) -> str:
    return " ".join(text.split())


def test_both_sheets_exist_and_cross_link_relatively() -> None:
    assert WORKSHEET_PATH.is_file()
    assert RECOMMENDATIONS_PATH.is_file()

    worksheet_text = WORKSHEET_PATH.read_text(encoding="utf-8")
    recommendations_text = RECOMMENDATIONS_PATH.read_text(encoding="utf-8")

    assert "(ad-dec8-owner-decision-sheet-2026-12-02.md)" in worksheet_text
    assert "(dec-8-owner-decision-sheet.md)" in recommendations_text


def test_worksheet_covers_exact_37_unique_issues_with_ruling_boxes() -> None:
    text = WORKSHEET_PATH.read_text(encoding="utf-8")
    matches = list(ISSUE_HEADING_RE.finditer(text))
    issue_numbers = [int(match.group(1)) for match in matches]

    assert len(issue_numbers) == 37
    assert len(set(issue_numbers)) == 37
    assert set(issue_numbers) == ALL_37_ISSUES

    for idx, match in enumerate(matches):
        start = match.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        section = text[start:end]
        for field in (
            "**Title:**",
            "**Ask:**",
            "**Why:**",
            "**Open pull requests:**",
            "**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close",
        ):
            assert field in section, f"Issue #{match.group(1)} missing {field}"

        if match.group(1) == "5368":
            pr_line = next(
                line for line in section.splitlines() if line.startswith("**Open pull requests:**")
            )
            assert "#5487" in pr_line
            assert "#5488" not in pr_line
            assert "#5489" not in pr_line


def test_recommendation_sheet_covers_exact_37_unique_issues_and_status() -> None:
    text = RECOMMENDATIONS_PATH.read_text(encoding="utf-8")
    issue_numbers = [int(match.group(1)) for match in TABLE_ISSUE_RE.finditer(text)]

    assert len(issue_numbers) == 37
    assert len(set(issue_numbers)) == 37
    assert set(issue_numbers) == ALL_37_ISSUES

    for token in (
        "Deadline Order",
        "3200932e",
        "#5933",
        "#5937",
        "#5939",
        "2026-12-10T18:48:42Z",
        "13791484652",
        "#5930",
        "freshness.qmd",
    ):
        assert token in text, f"Missing expected status token {token!r} in recommendation sheet"


def test_worksheet_deadline_tiers_and_dec10_companion_bundle() -> None:
    text = WORKSHEET_PATH.read_text(encoding="utf-8")

    tier1 = re.search(r"^##\s+Deadline Tier 1\b.*$", text, re.MULTILINE)
    tier2 = re.search(r"^##\s+Deadline Tier 2\b.*$", text, re.MULTILINE)
    tier3 = re.search(r"^##\s+Deadline Tier 3\b.*$", text, re.MULTILINE)

    assert tier1 is not None, "Missing Deadline Tier 1 heading"
    assert tier2 is not None, "Missing Deadline Tier 2 heading"
    assert tier3 is not None, "Missing Deadline Tier 3 heading"
    assert tier1.start() < tier2.start() < tier3.start()

    tier1_slice = text[tier1.start() : tier2.start()]
    tier2_slice = text[tier2.start() : tier3.start()]
    tier3_slice = text[tier3.start() :]

    tier1_issues = {int(m.group(1)) for m in ISSUE_HEADING_RE.finditer(tier1_slice)}
    tier2_issues = {int(m.group(1)) for m in ISSUE_HEADING_RE.finditer(tier2_slice)}
    tier3_issues = {int(m.group(1)) for m in ISSUE_HEADING_RE.finditer(tier3_slice)}

    assert tier1_issues == TIER_1_ACTIVE_ISSUES
    assert tier2_issues == set()
    assert tier3_issues == TIER_3_DEFERRED_ISSUES

    for token in (
        "[ ] Approve Dec 10 Release (after blockers clear)",
        "[ ] Keep Draft / Defer",
        "[ ] Hold",
        "2026-12-10T18:48:42Z",
        "13791484652",
        "d56e3709e65a01f70dbd1a8db86856a160a8559d",
        "#5930",
        "b3ad040b",
        "#5933",
        "3200932e",
        'publication_state: "draft"',
        "models/programming/freshness.qmd",
    ):
        assert token in tier2_slice, f"Missing expected Dec 10 token {token!r} in Tier 2"


def test_no_stale_pre_merge_5933_text_in_either_sheet() -> None:
    stale_phrases = (
        "stays blocked until verifier-skip a6.1 is on `main`",
        "stays gated on verifier-skip a6.1",
        "that gate is the code change on #5933",
    )
    for path in (WORKSHEET_PATH, RECOMMENDATIONS_PATH):
        normalized = _normalize_ws(path.read_text(encoding="utf-8")).lower()
        for phrase in stale_phrases:
            assert phrase not in normalized, f"Stale pre-merge #5933 text found in {path.name}"
