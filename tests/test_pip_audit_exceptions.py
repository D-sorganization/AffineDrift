"""#6239: the blocking pip-audit gate tolerates advisories only as documented exceptions.

``pillow`` 13.0.0 is the newest release on PyPI and OSV's range for
``CVE-2026-137940`` (GHSA-rr9w-vmjp-9cg9) ends at ``last_affected: 13.0.0`` with no
``fixed`` event, so no pin satisfies ``pip-audit -r requirements.txt``. The gate may
not become fail-open: it keeps failing on every advisory, and each advisory it
tolerates is one documented, expiring entry in ``config/pip-audit-exceptions.json``.
Every entry point that runs the audit — the blocking CI step and ``make security`` —
must derive its arguments from that ledger, so a tolerance cannot be widened inline.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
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
MAKEFILE_PATH = ROOT / "Makefile"
LEDGER_SCRIPT = "scripts/pip_audit_exceptions.py"

PILLOW_ADVISORY = "CVE-2026-137940"
GHSA_ADVISORY = "GHSA-rr9w-vmjp-9cg9"
TODAY = date(2026, 12, 21)
# Owner-approved bound for this advisory (#6239): the first day the waiver is refused.
PILLOW_WAIVER_EXPIRY = "2027-01-18"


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


def test_pillow_waiver_holds_until_its_expiry_and_is_refused_on_it() -> None:
    expiry = date.fromisoformat(PILLOW_WAIVER_EXPIRY)

    held = load_exceptions(EXCEPTIONS_PATH, today=expiry - timedelta(days=1))

    assert [exception.id for exception in held] == [PILLOW_ADVISORY]
    with pytest.raises(ValueError, match="expired"):
        load_exceptions(EXCEPTIONS_PATH, today=expiry)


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


# --- every audit entry point is backed by the same ledger ---------------------

_PIP_AUDIT_TOKEN = re.compile(r"(?<![\w./-])pip-audit(?![\w-])")
_PIP_AUDIT_INSTALL = re.compile(r"\bpip[3]?\s+install\b")
_STEP_HEADER = re.compile(r"^\s*- name: ", re.MULTILINE)
_TARGET_HEADER = re.compile(r"^[\w][\w./-]*(?=\s*:)")


def _makefile_recipes(text: str) -> list[tuple[str, str]]:
    """Split Makefile ``text`` into ``(target, recipe)`` pairs, recipes only when non-empty."""
    units: list[tuple[str, list[str]]] = []
    for line in text.splitlines():
        if line.startswith("\t"):
            if units:
                units[-1][1].append(line)
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        header = _TARGET_HEADER.match(line)
        if header:
            units.append((header.group(0), []))
    return [(name, "\n".join(lines)) for name, lines in units if lines]


def _workflow_steps(text: str) -> list[tuple[str, str]]:
    """Split workflow ``text`` into ``(step name, step text)`` pairs."""
    headers = list(_STEP_HEADER.finditer(text))
    units: list[tuple[str, str]] = []
    for index, header in enumerate(headers):
        end = headers[index + 1].start() if index + 1 < len(headers) else len(text)
        block = text[header.start() : end]
        units.append((block.split("name:", 1)[1].splitlines()[0].strip(), block))
    return units


def _executable_units(path: Path) -> list[tuple[str, str]]:
    """Return the recipe/step blocks of one entry-point file that can run a command."""
    text = path.read_text(encoding="utf-8")
    return _makefile_recipes(text) if path.name == "Makefile" else _workflow_steps(text)


def _audit_invocations(block: str) -> list[str]:
    """Return the ``pip-audit`` commands run inside one block.

    Comments and installs are not invocations: ``pip install pip-audit`` fetches the
    tool, and ``config/pip-audit-exceptions.json`` is a path, not a command.
    """
    invocations: list[str] = []
    for line in block.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") or not _PIP_AUDIT_TOKEN.search(line):
            continue
        if _PIP_AUDIT_INSTALL.search(line):
            continue
        invocations.append(stripped)
    return invocations


def _unledgered_units(root: Path) -> list[str]:
    """Name each ``(file:unit)`` that runs ``pip-audit`` outside the exception ledger.

    A block passes only when it derives its arguments from ``scripts/pip_audit_exceptions.py``
    and hard-codes no ``--ignore-vuln`` of its own, so the ledger stays the one place an
    advisory is tolerated.
    """
    entry_points = [root / "Makefile"]
    workflows = root / ".github" / "workflows"
    if workflows.is_dir():
        entry_points.extend(sorted(workflows.glob("*.yml")))
    offenders: list[str] = []
    for path in entry_points:
        if not path.is_file():
            continue
        for name, block in _executable_units(path):
            invocations = _audit_invocations(block)
            if not invocations:
                continue
            if LEDGER_SCRIPT in block and not any(
                "--ignore-vuln" in invocation for invocation in invocations
            ):
                continue
            offenders.append(f"{path.name}:{name}")
    return offenders


def test_makefile_security_target_audits_the_pinned_requirements_through_the_ledger() -> None:
    recipes = dict(_makefile_recipes(MAKEFILE_PATH.read_text(encoding="utf-8")))

    assert "security" in recipes, "make security is the documented local audit entry point"
    recipe = recipes["security"]
    assert (
        "pip-audit -r requirements.txt" in recipe
    ), "make security must audit the same pin set the blocking CI step audits"
    assert LEDGER_SCRIPT in recipe, "the tolerated advisories must come from the tracked ledger"
    assert "--ignore-vuln" not in recipe, "tolerances belong in the ledger, not inline"
    assert "|| true" not in recipe, "the audit must not be fail-open"


def test_no_pip_audit_invocation_bypasses_the_exception_ledger() -> None:
    assert _unledgered_units(ROOT) == []


def test_bypass_guard_accepts_a_forged_ledger_backed_recipe(tmp_path: Path) -> None:
    (tmp_path / "Makefile").write_text(
        "security:\n"
        "\tpip-audit -r requirements.txt --progress-spinner=off "
        "$$(python3 scripts/pip_audit_exceptions.py --emit-ignore-args)\n",
        encoding="utf-8",
    )

    assert _unledgered_units(tmp_path) == []


def test_bypass_guard_reports_a_forged_recipe_that_drops_the_ledger(tmp_path: Path) -> None:
    (tmp_path / "Makefile").write_text(
        "security:\n\tbandit -r src/ -c pyproject.toml\n"
        "\tpip-audit -r requirements.txt --progress-spinner=off\n",
        encoding="utf-8",
    )

    assert _unledgered_units(tmp_path) == ["Makefile:security"]


def test_bypass_guard_reports_a_forged_recipe_that_hardcodes_a_tolerance(
    tmp_path: Path,
) -> None:
    (tmp_path / "Makefile").write_text(
        f"security:\n\tpip-audit -r requirements.txt --ignore-vuln {PILLOW_ADVISORY}\n",
        encoding="utf-8",
    )

    assert _unledgered_units(tmp_path) == ["Makefile:security"]


def test_bypass_guard_reads_the_workflow_step_it_claims_to_guard(tmp_path: Path) -> None:
    """The guard must bite on the real CI step shape, not only on Makefile recipes."""
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "other.yml").write_text(
        "jobs:\n"
        "  tests:\n"
        "    steps:\n"
        "      - name: Install Audit Tool\n"
        "        run: pip install pip-audit\n"
        "      - name: Audit Python Dependencies\n"
        "        run: |\n"
        "          pip-audit -r requirements.txt --progress-spinner=off\n",
        encoding="utf-8",
    )

    assert _unledgered_units(tmp_path) == ["other.yml:Audit Python Dependencies"]
