#!/usr/bin/env python3
"""Resolve the documented advisory exceptions for the blocking pip-audit gate.

``config/pip-audit-exceptions.json`` carries the advisories that no installable
release clears yet: one advisory per entry, each with an upstream advisory link, a
rationale and an expiry date (the first day it is no longer honoured). CI keeps ``pip-audit`` blocking for everything else,
and an expired or malformed entry fails the audit step instead of silently widening
it (issue #6239).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXCEPTIONS_PATH = REPO_ROOT / "config" / "pip-audit-exceptions.json"

REQUIRED_KEYS: tuple[str, ...] = (
    "id",
    "package",
    "advisory",
    "url",
    "rationale",
    "added",
    "expires",
)
_CVE_ID_PATTERN = r"CVE-\d{4}-\d{4,}"
_GHSA_ID_PATTERN = r"GHSA-[0-9a-z]{4}-[0-9a-z]{4}-[0-9a-z]{4}"
_MIN_RATIONALE_CHARS = 40


@dataclass(frozen=True)
class AdvisoryException:
    """One advisory the audit gate tolerates until ``expires``.

    Contract: ``id`` is the CVE that ``pip-audit`` is told to ignore, ``advisory``
    is the GHSA identifier of the same advisory, ``package`` is the audited
    distribution, ``url`` is an https link ending in ``advisory``, ``rationale``
    explains why no installable release clears it, and ``expires`` is strictly
    after ``added``. Whether the CVE and GHSA are upstream aliases is not checked
    (that needs the network).
    """

    id: str
    package: str
    advisory: str
    url: str
    rationale: str
    added: date
    expires: date

    def __post_init__(self) -> None:
        if not re.fullmatch(_CVE_ID_PATTERN, self.id):
            raise ValueError(f"exception id is not a CVE identifier: {self.id!r}")
        if not re.fullmatch(_GHSA_ID_PATTERN, self.advisory):
            raise ValueError(f"{self.id}: advisory is not a GHSA identifier: {self.advisory!r}")
        if not self.package.strip():
            raise ValueError(f"{self.id}: package must name the audited distribution")
        if not self.url.startswith("https://"):
            raise ValueError(f"{self.id}: url must be an https advisory link, got {self.url!r}")
        if self.url.rstrip("/").rsplit("/", 1)[-1] != self.advisory:
            raise ValueError(f"{self.id}: url does not name advisory {self.advisory}: {self.url!r}")
        if len(self.rationale.strip()) < _MIN_RATIONALE_CHARS:
            raise ValueError(f"{self.id}: rationale must state why no release clears the advisory")
        if not self.expires > self.added:
            raise ValueError(f"{self.id}: expires {self.expires} must be after added {self.added}")

    def is_expired(self, today: date) -> bool:
        """Return whether ``today`` is on or after the ``expires`` date."""
        return today >= self.expires


def _parse_entry(entry: object, *, index: int) -> AdvisoryException:
    """Build one exception from a raw ledger entry, naming the entry in errors."""
    if not isinstance(entry, dict):
        raise ValueError(f"exceptions[{index}] must be an object, got {type(entry).__name__}")
    missing = sorted(set(REQUIRED_KEYS) - entry.keys())
    if missing:
        raise ValueError(f"exceptions[{index}] is missing required keys: {missing}")
    unparsed: dict[str, str] = {}
    for key in ("id", "package", "advisory", "url", "rationale"):
        value = entry[key]
        if not isinstance(value, str):
            raise ValueError(f"exceptions[{index}].{key} must be a string")
        unparsed[key] = value
    dates: dict[str, date] = {}
    for key in ("added", "expires"):
        raw = entry[key]
        if not isinstance(raw, str):
            raise ValueError(f"exceptions[{index}].{key} must be an ISO date string")
        try:
            dates[key] = date.fromisoformat(raw)
        except ValueError as error:
            raise ValueError(f"exceptions[{index}].{key} is not an ISO date: {raw!r}") from error
    return AdvisoryException(
        id=unparsed["id"],
        package=unparsed["package"],
        advisory=unparsed["advisory"],
        url=unparsed["url"],
        rationale=unparsed["rationale"],
        added=dates["added"],
        expires=dates["expires"],
    )


def load_exceptions(path: Path, *, today: date) -> tuple[AdvisoryException, ...]:
    """Load, validate and expiry-check the tracked advisory exceptions.

    Raises ``FileNotFoundError`` when ``path`` is absent and ``ValueError`` for a
    malformed or lapsed entry; a lapsed entry is re-audited, never extended blindly.
    """
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("exceptions"), list):
        raise ValueError(f"{path}: expected an object with an 'exceptions' list")
    raw_entries: list[object] = payload["exceptions"]
    exceptions = tuple(_parse_entry(entry, index=index) for index, entry in enumerate(raw_entries))
    expired = [exception.id for exception in exceptions if exception.is_expired(today)]
    if expired:
        raise ValueError(
            f"{path}: expired advisory exceptions {expired}; re-audit and bump the pin "
            "instead of extending the exception"
        )
    return exceptions


def build_ignore_args(exceptions: Sequence[AdvisoryException]) -> list[str]:
    """Return the ``pip-audit`` arguments that tolerate exactly these advisories."""
    arguments: list[str] = []
    for exception in exceptions:
        arguments.extend(("--ignore-vuln", exception.id))
    return arguments


def main(argv: Sequence[str] | None = None) -> int:
    """Print the ignore arguments or the exception report; exit 2 on a bad ledger."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exceptions", type=Path, default=DEFAULT_EXCEPTIONS_PATH)
    parser.add_argument(
        "--emit-ignore-args",
        action="store_true",
        help="print the pip-audit arguments instead of the human-readable report",
    )
    arguments = parser.parse_args(argv)
    try:
        exceptions = load_exceptions(arguments.exceptions, today=date.today())
    except (OSError, ValueError) as error:
        print(f"pip-audit exceptions are invalid: {error}", file=sys.stderr)
        return 2
    if arguments.emit_ignore_args:
        print(" ".join(build_ignore_args(exceptions)))
        return 0
    for exception in exceptions:
        print(
            f"{exception.id} {exception.package} tolerated until {exception.expires}: "
            f"{exception.rationale}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
