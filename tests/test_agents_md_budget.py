"""AGENTS.md budget and invariant contract (Repository_Management#3125, WP-3).

AGENTS.md is loaded into every agent's context window on every run, so its size
is a per-task cost, and its stale assertions are a per-task defect. This module
holds the line that used to be unenforced:

* the file stays inside the token budget agreed in the epic;
* the repo-specific safeguards that predate the thin pack survive;
* nothing the file points at has been deleted from the repository (the Jules
  agent roster and ``scripts.pre_pr`` were both dead references).

Budget numbers live here, not in AGENTS.md, so the doc cannot drift from its own
gate.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
AGENTS_PATH = REPO_ROOT / "AGENTS.md"

MAX_WORDS = 3000
# ~4 characters per token is the usual GPT-family heuristic; AGENTS.md is
# URL-dense, so the word cap above is the tighter half of this pair.
MAX_TOKENS = 4000
CHARS_PER_TOKEN = 4

# Deep guidance must be reachable from the entry point, not restated in it.
REQUIRED_LINKS = (
    "docs/development/code-style-guide.md",
    "docs/development/testing-guide.md",
    "docs/development/performance-tuning-guide.md",
    "docs/development/security-guidelines.md",
    "docs/development/git-workflow-guide.md",
    "CONTRIBUTING.md",
)

# Each protected invariant is one phrasing that must survive the trim.
PROTECTED_INVARIANTS = {
    "coverage floor stays single-sourced": "pyproject.toml",
    "formatter is Black, never ruff format": "ruff format",
    "trust ledgers are regenerated": "regenerate_claim_audit_evidence",
    "no hook bypass": "--no-verify",
    "secrets stay out of git": ".env.example",
    "fork code never reaches the self-hosted fleet": "fork",
    "arming goes through the guard": "automerge_guard",
    "never request a human reviewer": "reviewer",
}

# Retired machinery: AGENTS.md must not send agents hunting for it again.
STALE_REFERENCE_PATTERNS = (
    r"Jules-[A-Za-z-]+\.yml",
    r"JULES_ARCHITECTURE\.md",
    r"scripts\.pre_pr\b",
    r"scripts\.dispatch_cli_agent\b",
    r"scripts\.agent_communicate\b",
    r"docs/workflows/WORKFLOW_TRACKING\.md",
)

# `_site/` is deliberately absent: it is Quarto build output and never checked in.
LOCAL_PATH_PATTERN = re.compile(
    r"`((?:\.github|docs|scripts|src|tests|css|js|data|config|articles|references"
    r"|shared_scripts)/[\w./-]*?[\w])`"
)
MODULE_PATTERN = re.compile(r"python3? -m (scripts\.[a-z0-9_]+)|`(scripts/[a-z0-9_]+\.py)`")


def _text() -> str:
    return AGENTS_PATH.read_text(encoding="utf-8")


def test_agents_md_exists_and_is_not_empty() -> None:
    assert AGENTS_PATH.is_file(), "AGENTS.md is the agent entry point and must exist"
    assert _text().strip(), "AGENTS.md must not be empty"


def test_agents_md_fits_the_context_budget() -> None:
    """AGENTS.md is injected into every agent run, so its size is a per-task cost."""
    text = _text()
    words = len(text.split())
    tokens = -(-len(text) // CHARS_PER_TOKEN)
    assert words <= MAX_WORDS, f"AGENTS.md is {words} words; budget is {MAX_WORDS}"
    assert tokens <= MAX_TOKENS, f"AGENTS.md is ~{tokens} tokens; budget is {MAX_TOKENS}"


def test_agents_md_declares_a_local_pre_push_gate() -> None:
    """The trim must not lose the requirement to gate locally before pushing."""
    text = _text()
    assert re.search(r"^#+.*Pre-Push.*$", text, flags=re.M | re.I), "no pre-push gate heading"
    lowered = text.lower()
    for command in ("pre-commit run", "pytest", "ruff check", "black --check"):
        assert command in lowered, f"pre-push gate must name `{command}`"


def test_agents_md_keeps_every_repo_specific_link() -> None:
    text = _text()
    for target in REQUIRED_LINKS:
        assert target in text, f"AGENTS.md must link to the owned doc {target}"


def test_agents_md_keeps_the_protected_invariants() -> None:
    text = _text()
    for label, needle in PROTECTED_INVARIANTS.items():
        assert needle in text, f"lost protected invariant: {label}"


def test_agents_md_carries_no_pasted_fleet_pack_blocks() -> None:
    """Hard gate on duplicated pack prose (Repository_Management#3125, WP-3).

    Recurring "sync fleet-managed AGENTS.md sections from hub" pull requests used
    to paste the whole pack into this file. The pack's canonical text is
    ``fleet-rules/<name>.md`` in Repository_Management, so a re-paste must fail
    loudly here instead of silently doubling the context cost.
    """
    text = _text()
    assert "BEGIN FLEET-MANAGED" not in text, (
        "AGENTS.md must link the fleet pack, not embed it; edit the rule in "
        "Repository_Management/fleet-rules/ and leave a pointer here."
    )


def test_agents_md_drops_references_to_retired_tooling() -> None:
    text = _text()
    for pattern in STALE_REFERENCE_PATTERNS:
        assert not re.search(pattern, text), f"AGENTS.md still points at retired tooling: {pattern}"


def test_every_local_path_in_agents_md_exists() -> None:
    """Anti-drift: a doc that cites a deleted file teaches agents a lie."""
    text = _text()
    cited = set(LOCAL_PATH_PATTERN.findall(text))
    cited.update(m.group(2) for m in MODULE_PATTERN.finditer(text) if m.group(2))
    missing = [p for p in sorted(cited) if not (REPO_ROOT / p.rstrip("/")).exists()]
    assert missing == [], f"AGENTS.md cites paths that are not in the repo: {missing}"
