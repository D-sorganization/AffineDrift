"""#6239: the blocking pip-audit gate tolerates advisories only as documented exceptions.

``pillow`` 13.0.0 is the newest release on PyPI and OSV's range for
``CVE-2026-137940`` (GHSA-rr9w-vmjp-9cg9) ends at ``last_affected: 13.0.0`` with no
``fixed`` event, so no pin satisfies ``pip-audit -r requirements.txt``. The gate may
not become fail-open: it keeps failing on every advisory, and each advisory it
tolerates is one documented, expiring entry in ``config/pip-audit-exceptions.json``.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from scripts.pip_audit_exceptions import (
    AdvisoryException,
    build_ignore_args,
    load_exceptions,
)

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

ROOT = Path(__file__).resolve().parents[1]
EXCEPTIONS_PATH = ROOT / "config" / "pip-audit-exceptions.json"
CI_WORKFLOW_PATH = ROOT / ".github" / "workflows" / "ci-standard.yml"
AUDIT_STEP_NAME = "- name: Audit Python Dependencies"

PILLOW_ADVISORY = "CVE-2026-137940"
GHSA_ADVISORY = "GHSA-rr9w-vmjp-9cg9"
TODAY = date(2026, 12, 21)
# Fleet-wide bound for this advisory, matching the other repos that waive it (#6239).
PILLOW_WAIVER_EXPIRY = "2027-01-04"


def _entry(**overrides: object) -> dict[str, object]:
    entry: dict[str, object] = {
        "id": PILLOW_ADVISORY,
        "package": "pillow",
        "advisory": GHSA_ADVISORY,
        "url": f"https://github.com/python-pillow/Pillow/security/advisories/{GHSA_ADVISORY}",
        "rationale": (
            "ImageMath INT32_MIN / -1 trap; OSV lists last_affected 13.0.0 with no fixed "
            "event, so no installable release clears the advisory."
        ),
        "added": "2026-12-21",
        "expires": "2027-06-30",
    }
    entry.update(overrides)
    return entry


def _write(tmp_path: Path, payload: object) -> Path:
    path = tmp_path / "pip-audit-exceptions.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _audit_step() -> str:
    text = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
    start = text.index(AUDIT_STEP_NAME)
    step = text[start:]
    next_step = step.find("\n      - name:", 1)
    return step if next_step == -1 else step[:next_step]


def test_tracked_exceptions_carry_only_the_unfixed_pillow_advisory() -> None:
    payload = json.loads(EXCEPTIONS_PATH.read_text(encoding="utf-8"))
    entries = payload["exceptions"]

    assert [entry["id"] for entry in entries] == [PILLOW_ADVISORY]
    entry = entries[0]
    assert entry["package"] == "pillow"
    assert entry["advisory"] == GHSA_ADVISORY
    assert (
        entry["url"]
        == f"https://github.com/python-pillow/Pillow/security/advisories/{GHSA_ADVISORY}"
    )
    assert (
        "no fixed" in entry["rationale"].lower()
    ), "the rationale must record why no pin clears it"
    assert entry["expires"] == PILLOW_WAIVER_EXPIRY


def test_tracked_exceptions_validate_and_are_unexpired_today() -> None:
    exceptions = load_exceptions(EXCEPTIONS_PATH, today=date.today())

    assert [exception.id for exception in exceptions] == [PILLOW_ADVISORY]


def test_valid_entry_round_trips_into_pip_audit_arguments(tmp_path: Path) -> None:
    path = _write(tmp_path, {"exceptions": [_entry()]})
    expected = AdvisoryException(
        id=PILLOW_ADVISORY,
        package="pillow",
        advisory=GHSA_ADVISORY,
        url=f"https://github.com/python-pillow/Pillow/security/advisories/{GHSA_ADVISORY}",
        rationale=(
            "ImageMath INT32_MIN / -1 trap; OSV lists last_affected 13.0.0 with no fixed "
            "event, so no installable release clears the advisory."
        ),
        added=date(2026, 12, 21),
        expires=date(2027, 6, 30),
    )

    exceptions = load_exceptions(path, today=TODAY)

    assert exceptions == (expected,)
    assert build_ignore_args(exceptions) == ["--ignore-vuln", PILLOW_ADVISORY]


def test_expired_exception_is_rejected_and_named(tmp_path: Path) -> None:
    path = _write(tmp_path, {"exceptions": [_entry(expires="2026-12-20")]})

    with pytest.raises(ValueError, match=PILLOW_ADVISORY):
        load_exceptions(path, today=TODAY)


def test_lapsed_but_otherwise_valid_exception_fails_the_expiry_gate(tmp_path: Path) -> None:
    """The entry passes construction, so only the loader's expiry check can reject it."""
    path = _write(tmp_path, {"exceptions": [_entry(added="2026-01-01", expires="2026-06-30")]})

    with pytest.raises(ValueError, match="expired"):
        load_exceptions(path, today=date(2027, 1, 1))


@pytest.mark.parametrize(
    ("overrides", "match"),
    [
        ({"id": "CVE-2026"}, "id"),
        ({"id": "GHSA-not-an-advisory"}, "id"),
        ({"package": ""}, "package"),
        ({"url": "http://example.com"}, "url"),
        ({"rationale": "unfixed"}, "rationale"),
        ({"expires": "2026-12-01"}, "expires"),
    ],
)
def test_malformed_entry_is_rejected(
    tmp_path: Path, overrides: dict[str, object], match: str
) -> None:
    path = _write(tmp_path, {"exceptions": [_entry(**overrides)]})

    with pytest.raises(ValueError, match=match):
        load_exceptions(path, today=TODAY)


@pytest.mark.parametrize(
    ("name", "payload"),
    [
        ("absent", None),
        ("no_exceptions_key", {"ignored": []}),
        ("exceptions_not_a_list", {"exceptions": {"id": PILLOW_ADVISORY}}),
        ("entry_not_an_object", {"exceptions": [PILLOW_ADVISORY]}),
        ("missing_key", {"exceptions": [{"id": PILLOW_ADVISORY}]}),
    ],
)
def test_missing_or_malformed_ledger_is_an_error(
    tmp_path: Path, name: str, payload: object
) -> None:
    path = tmp_path / f"{name}.json"
    if payload is not None:
        path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises((FileNotFoundError, ValueError)):
        load_exceptions(path, today=TODAY)


def test_ci_audit_step_applies_exceptions_without_becoming_fail_open() -> None:
    step = _audit_step()

    assert "pip-audit -r requirements.txt" in step, "the blocking audit command must stay"
    assert (
        "scripts/pip_audit_exceptions.py --emit-ignore-args" in step
    ), "the step must derive its tolerated advisories from the tracked ledger"
    assert "--ignore-vuln" not in step, "tolerances belong in the ledger, not inline"
    assert "|| true" not in step, "the audit must not be fail-open"
    assert "continue-on-error" not in step, "the audit must fail the job"


@pytest.mark.parametrize(
    ("today", "honoured"),
    [(date(2027, 6, 29), True), (date(2027, 6, 30), False)],
    ids=["day-before-expiry", "on-expiry-date"],
)
def test_exception_lapses_on_its_expiry_date(tmp_path: Path, today: date, honoured: bool) -> None:
    """#6241: ``expires`` is the first day the entry is no longer honoured."""
    path = _write(tmp_path, {"exceptions": [_entry(expires="2027-06-30")]})

    if honoured:
        assert [exception.id for exception in load_exceptions(path, today=today)] == [
            PILLOW_ADVISORY
        ]
    else:
        with pytest.raises(ValueError, match="expired"):
            load_exceptions(path, today=today)


def _advisory_url(identifier: str) -> str:
    return f"https://github.com/advisories/{identifier}"


@pytest.mark.parametrize(
    ("overrides", "match"),
    [
        ({"advisory": "anything"}, "advisory is not a GHSA"),
        ({"advisory": ""}, "advisory is not a GHSA"),
        ({"advisory": PILLOW_ADVISORY}, "advisory is not a GHSA"),
        ({"advisory": GHSA_ADVISORY + "\n"}, "advisory is not a GHSA"),
        ({"id": GHSA_ADVISORY}, "id is not a CVE"),
        ({"advisory": "GHSA-aaaa-bbbb-cccc"}, "url does not name advisory"),
        ({"url": _advisory_url("GHSA-aaaa-bbbb-cccc")}, "url does not name advisory"),
    ],
    ids=[
        "free-text-advisory",
        "empty-advisory",
        "cve-in-advisory",
        "trailing-newline",
        "ghsa-in-id",
        "advisory-differs-from-url",
        "url-differs-from-advisory",
    ],
)
def test_advisory_pair_that_cannot_match_is_rejected(
    tmp_path: Path, overrides: dict[str, object], match: str
) -> None:
    path = _write(tmp_path, {"exceptions": [_entry(**overrides)]})

    with pytest.raises(ValueError, match=match):
        load_exceptions(path, today=TODAY)
