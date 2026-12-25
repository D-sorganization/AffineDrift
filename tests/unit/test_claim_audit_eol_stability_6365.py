"""Bound claim-audit evidence must hash identically on every host (#6365).

``scripts.claim_audit_evidence.file_sha256`` hashes the bytes on disk, and
``* text=auto`` lets a Windows checkout smudge any extension that has no explicit
eol attribute. ``podcast/feed.xml`` was exactly such a bound path: its git blob
digest is recorded in the trust ledger, the Windows checkout rewrites it to CRLF,
and the ``claim-audit-evidence`` hook then refuses every lane push with a digest
mismatch no other host can reproduce. Every extension that any trust ledger binds
must therefore carry an explicit ``eol=lf`` or ``binary`` attribute in
``.gitattributes``; the fixture tests pin that the checker is not vacuous.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

REPO_ROOT = Path(__file__).resolve().parents[2]
TRUST_DIR = REPO_ROOT / "data" / "trust"
PATH_KEYS = frozenset({"evidence_paths", "included_source_paths", "source_path", "path"})


def collect_bound_paths(trust_dir: Path) -> list[str]:
    """Return every repo-relative path a trust ledger binds, ``::symbol`` suffix kept."""
    found: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key in PATH_KEYS:
                    if isinstance(value, str):
                        found.append(value)
                    elif isinstance(value, list) and all(isinstance(v, str) for v in value):
                        found.extend(value)
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    for ledger in sorted(trust_dir.rglob("*.json")):
        walk(json.loads(ledger.read_text(encoding="utf-8")))
    return sorted(set(found))


def gitattributes_rules(text: str) -> dict[str, str]:
    """Map each ``*.ext`` pattern to its last-declared attribute line (git: last wins)."""
    rules: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split()
        if len(parts) >= 2 and parts[0].startswith("*."):
            rules[parts[0]] = " ".join(parts[1:])
    return rules


def host_stable(attribute_line: str | None) -> bool:
    """A checkout is host-invariant only when forced to LF or declared binary."""
    if attribute_line is None:
        return False
    attrs = attribute_line.split()
    return "binary" in attrs or "eol=lf" in attrs


def unstable_extensions(rules: dict[str, str], paths: list[str]) -> set[str]:
    """Return bound-path extensions whose checkout bytes may differ per host."""
    unstable: set[str] = set()
    for path in paths:
        file_part = path.split("::", 1)[0]
        suffix = Path(file_part).suffix
        if not suffix:
            unstable.add(f"{file_part} (no extension)")
        elif not host_stable(rules.get(f"*{suffix}")):
            unstable.add(suffix)
    return unstable


def test_checker_flags_an_extension_without_an_eol_rule() -> None:
    """Non-vacuity: a bare-``text`` rule and a missing rule are both host-red."""
    rules = {"*.py": "text eol=lf", "*.xml": "text"}
    assert unstable_extensions(rules, ["src/a.py"]) == set()
    assert unstable_extensions(rules, ["podcast/feed.xml"]) == {".xml"}


def test_checker_flags_extensionless_and_unlisted_paths() -> None:
    assert unstable_extensions({"*.py": "text eol=lf"}, ["README"]) == {"README (no extension)"}
    assert unstable_extensions({"*.py": "text eol=lf"}, ["data/rig.proto"]) == {".proto"}


def test_every_bound_evidence_extension_is_pinned_to_a_host_stable_checkout() -> None:
    existing = [
        path
        for path in collect_bound_paths(TRUST_DIR)
        if (REPO_ROOT / path.split("::", 1)[0]).is_file()
    ]
    assert existing, "no bound evidence files found: this gate would be vacuous"
    rules = gitattributes_rules((REPO_ROOT / ".gitattributes").read_text(encoding="utf-8"))
    assert not unstable_extensions(rules, existing), (
        ".gitattributes leaves bound trust evidence smudge-able by host: "
        f"{sorted(unstable_extensions(rules, existing))}"
    )
