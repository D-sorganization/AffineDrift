"""Guard: ``requirements-docker.lock`` must clear the High/Critical advisories from RM#3193 Phase 0.

The Docker image installs ``requirements-docker.lock`` with ``pip install --require-hashes``,
so vulnerable transitive pins there ship in the image even though ``requirements.txt``
(direct pins, audited by the CI ``pip-audit`` gate) is clean. Each floor below is the
highest patched release reported for a High/Critical advisory against the audited pin
(see D-sorganization/Repository_Management#3193 Phase 0 audit comment, 2026-12-07).
"""

from __future__ import annotations

import re
from pathlib import Path

from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "requirements-docker.lock"

# Advisory floors: package -> minimum version that clears all High/Critical advisories.
ADVISORY_FLOORS: dict[str, str] = {
    "anyio": "4.14.2",  # GHSA-82r6-8w77-94w6 (Critical, TLS hostname check bypass)
    "certifi": "2026.10.18",  # GHSA-6q48-6c7w-9gw2 (Critical, compromised emSign roots)
    "filelock": "4.3.0",  # GHSA-v4x8-3wr5-3wq8 (High, ReadWriteLock SQLite reopen)
    "jupyter-server": "2.21.0",  # GHSA-c3mw-737p-c7g2 (Critical) + 4 High
    "jupyterlab": "4.6.4",  # GHSA-6966-vjj6-99xv (High XSS) + 2 High
    "mistune": "3.3.4",  # 7 High DoS/path-traversal advisories
    "msgpack": "1.2.3",  # GHSA-j586-36cw-2gc2, GHSA-6v7p-g79w-8964 (High)
    "notebook": "7.6.3",  # PYSEC-2026-4112 (High via bundled JupyterLab XSS)
    "soupsieve": "4.0.0",  # 4 High ReDoS/memory-exhaustion advisories
    "tornado": "6.6.1",  # 5 High (redirect auth leak, symlink traversal, DoS)
    "urllib3": "2.8.0",  # GHSA-8988-9cw3-xx77 + 3 High
    "virtualenv": "21.14.10",  # 10 High (activation-script injection, seed-wheel integrity)
}

_PIN = re.compile(r"^(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?==(?P<version>[^\s;\\]+)")


def _lock_pins() -> dict[str, str]:
    """Map lowercase lock-entry names to their pinned versions (last pin wins)."""
    pins: dict[str, str] = {}
    for line in LOCK.read_text(encoding="utf-8").splitlines():
        if not line or line[0] in " #-\t":
            continue
        match = _PIN.match(line)
        assert match, f"unparseable lock line: {line!r}"
        pins[match["name"].lower()] = match["version"]
    return pins


def test_every_advisory_floor_package_is_pinned() -> None:
    missing = sorted(name for name in ADVISORY_FLOORS if name not in _lock_pins())
    assert (
        not missing
    ), f"packages with RM#3193 High/Critical advisories absent from lock: {missing}"


def test_docker_lock_pins_clear_high_critical_advisories() -> None:
    pins = _lock_pins()
    below = sorted(
        f"{name}: lock=={pins[name]}, floor=={floor}"
        for name, floor in ADVISORY_FLOORS.items()
        if name in pins and Version(pins[name]) < Version(floor)
    )
    assert not below, (
        "requirements-docker.lock pins below the RM#3193 Phase 0 High/Critical advisory "
        f"floors (regenerate with uv --upgrade-package): {below}"
    )
