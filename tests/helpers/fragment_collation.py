"""Shared assertions for change fragments consumed by the collate step.

A ``changes/`` fragment is transient: the collate-changes workflow applies it
to DEVELOPMENT_LOG.md, records the consumed fragment path in the entry, and
deletes the file. Tests that pin fragment content must keep passing after
consumption by asserting the guarantee on the development-log entry instead.
"""

from __future__ import annotations

import re
from pathlib import Path

from shared_scripts.development_log import ACTIVE_STATES, parse_entries

DEVELOPMENT_LOG_REL = "docs/development/DEVELOPMENT_LOG.md"


def assert_collated_devlog_entry_is_terminal(root: Path, issue: int) -> None:
    """Assert the collated DL entry for ``issue`` stays terminal and traceable.

    Args:
        root: Repository root containing ``docs/development/DEVELOPMENT_LOG.md``.
        issue: Issue number whose ``changes/`` fragment was collated away.

    Raises:
        AssertionError: When the entry is missing, lost its State line, was
            reopened to an active state, or lost its
            ``collated from changes/<issue>-...`` provenance marker.
    """
    dev_log = (root / DEVELOPMENT_LOG_REL).read_text(encoding="utf-8")
    entries = {entry.entry_id: entry for entry in parse_entries(dev_log)}
    entry = entries.get(f"DL-#{issue}")
    assert entry is not None, f"missing DL-#{issue} entry after fragment collation"
    assert entry.fields.get("State"), f"collated DL-#{issue} entry lost its State line"
    assert entry.state not in ACTIVE_STATES, f"DL-#{issue} reopened to {entry.state}"
    body = "\n".join(entry.fields.values())
    marker = re.compile(rf"collated from changes/{issue}-[\w.-]+\.md")
    assert marker.search(body), f"DL-#{issue} lost its collated-from provenance marker"
