"""The no-print-in-src gate must be green on shipped content (AffineDrift #6365).

While ``src/`` ships a hook-matching ``print(``, every push whose diff re-materializes
that file — which is every ``origin/main`` sync merge — is refused by the pre-push
chain, and the only escape hatch is the forbidden hook bypass. This test recomputes
the hook verdict from ``.pre-commit-config.yaml`` against the real tree so the red
cannot come back unnoticed, and pins the detector itself on fixture trees so a green
run is never vacuous.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

REPO_ROOT = Path(__file__).resolve().parents[3]
HOOK_ID = "no-print-in-src"


def _hook_rules(root: Path) -> dict[str, str]:
    """Return the live hook's own patterns, so the test cannot drift from the gate."""
    document = yaml.safe_load((root / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    hook = next(
        candidate
        for repo in document["repos"]
        for candidate in repo.get("hooks", [])
        if candidate.get("id") == HOOK_ID
    )
    return {
        "entry": hook["entry"],
        "files": hook["files"],
        "exclude": hook.get("exclude", ""),
        "global_exclude": document.get("exclude", ""),
    }


def _flagged_lines(root: Path, rules: dict[str, str]) -> list[tuple[str, int, str]]:
    """Reproduce the pygrep verdict: every (path, line, text) the hook would report."""
    flags: list[tuple[str, int, str]] = []
    for path in sorted(root.rglob("src/**/*.py")):
        relative = path.relative_to(root).as_posix()
        if not re.search(rules["files"], relative):
            continue
        if rules["global_exclude"] and re.search(rules["global_exclude"], relative):
            continue
        if rules["exclude"] and re.search(rules["exclude"], relative):
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        flags.extend(
            (relative, lineno, line.strip())
            for lineno, line in enumerate(lines, start=1)
            if re.search(rules["entry"], line)
        )
    return flags


def test_gate_is_green_on_shipped_content() -> None:
    """Every src/ file main ships must satisfy the hook, or no sync merge can be pushed."""
    flags = _flagged_lines(REPO_ROOT, _hook_rules(REPO_ROOT))
    assert not flags, "no-print-in-src would refuse these shipped lines: " + "; ".join(
        f"{path}:{line}: {text}" for path, line, text in flags
    )


def test_stray_print_in_a_library_module_is_flagged(tmp_path: Path) -> None:
    """The detector catches a real violation, so the green tree scan is not vacuous."""
    offender = tmp_path / "src" / "pkg" / "lib_module.py"
    offender.parent.mkdir(parents=True)
    offender.write_text('def helper() -> None:\n    print("debug residue")\n', encoding="utf-8")
    flags = _flagged_lines(tmp_path, _hook_rules(REPO_ROOT))
    assert [(path, line) for path, line, _ in flags] == [("src/pkg/lib_module.py", 2)]


def test_package_main_carve_out_still_applies(tmp_path: Path) -> None:
    """The hook's exact carve-out (src/**/__main__.py) must stay honoured by the scan."""
    entry_point = tmp_path / "src" / "pkg" / "__main__.py"
    entry_point.parent.mkdir(parents=True)
    entry_point.write_text('print("legitimate cli output")\n', encoding="utf-8")
    assert _flagged_lines(tmp_path, _hook_rules(REPO_ROOT)) == []
