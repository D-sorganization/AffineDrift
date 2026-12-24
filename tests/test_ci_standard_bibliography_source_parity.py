"""Contract: ci-standard.yml must run the bibliography source-parity gates.

AD-L-04 (issue #6253) found co-author lists and citation fields that existed
only in the generated ``data/bibliography.json``: the sources said ``"X, et
al."`` while the published record carried full names, two of those expansions
invented, and three shared records described different works than the sources
did.  PRs #6258 and #6261 declared the published values in the sources and
shipped ``scripts/generate_bibliography_data.py --check-authors`` and
``--check-citations``, but no workflow ran either flag, so the same hand edit of
the published file could ship with every check green.  The steps belong beside
"Verify Bibliography Quality": that gate reads the published file on its own --
required fields, ``et al.`` placeholders, duplicate ids, DOI/URL -- so it cannot
notice a published value the sources do not declare.
"""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts import generate_bibliography_data

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

REPO_ROOT = Path(__file__).resolve().parents[1]
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci-standard.yml"
BIB_JSON = REPO_ROOT / "data" / "bibliography.json"

_QUALITY_COMMAND = "scripts/check_bibliography_quality.py"

#: flag -> (command the workflow must run, log line that shows the check passed)
_PARITY_GATES = {
    "authors": (
        "scripts/generate_bibliography_data.py --check-authors",
        "Author parity check passed",
    ),
    "citations": (
        "scripts/generate_bibliography_data.py --check-citations",
        "Citation parity check passed",
    ),
}
_GATE_IDS = sorted(_PARITY_GATES)


def _static_check_steps() -> list[dict[str, Any]]:
    """Return the steps of ci-standard.yml's ``static-checks`` job."""
    data = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(data, dict), "ci-standard.yml is not a YAML mapping"
    jobs = data.get("jobs")
    assert isinstance(jobs, dict), "ci-standard.yml has no jobs mapping"
    job = jobs.get("static-checks")
    assert isinstance(job, dict), "ci-standard.yml has no static-checks job"
    steps = job.get("steps")
    assert isinstance(steps, list), "the static-checks job has no steps list"
    return [step for step in steps if isinstance(step, dict)]


def _step_running(needle: str) -> dict[str, Any] | None:
    """Return the first step whose ``run`` block contains ``needle``, or None."""
    for step in _static_check_steps():
        run = step.get("run")
        if isinstance(run, str) and needle in run:
            return step
    return None


def _index_of(needle: str) -> int | None:
    """Return the position of the first step whose ``run`` block contains ``needle``."""
    for index, step in enumerate(_static_check_steps()):
        run = step.get("run")
        if isinstance(run, str) and needle in run:
            return index
    return None


@pytest.mark.parametrize("gate", _GATE_IDS)
def test_static_checks_runs_the_bibliography_parity_gate(gate: str) -> None:
    """Each shipped parity gate must actually run in CI."""
    command = _PARITY_GATES[gate][0]
    step = _step_running(command)
    assert step is not None, (
        f"no static-checks step runs '{command}', so a published record the sources "
        "do not declare can ship with every check green (#6253)"
    )
    assert step.get("continue-on-error") in (
        None,
        False,
    ), f"the {gate} parity gate must be able to fail the job"


@pytest.mark.parametrize("gate", _GATE_IDS)
def test_parity_gates_follow_the_bibliography_quality_gate(gate: str) -> None:
    """The source-parity gates report in the same job, after the quality gate."""
    quality = _index_of(_QUALITY_COMMAND)
    parity = _index_of(_PARITY_GATES[gate][0])
    assert quality is not None, "the bibliography quality gate is no longer wired"
    assert parity is not None, f"the {gate} parity gate is not wired"
    assert quality < parity, f"the {gate} parity gate should follow the quality gate"


@pytest.mark.parametrize("gate", _GATE_IDS)
def test_wired_gate_passes_on_the_committed_bibliography(gate: str) -> None:
    """The steps must be green on the sources as committed, or CI is born red."""
    command, log_line = _PARITY_GATES[gate]
    step = _step_running(command)
    assert step is not None, f"the {gate} parity gate is not wired"
    argv = shlex.split(step["run"].strip())
    if argv[0] in {"python", "python3"}:
        argv[0] = sys.executable
    result = subprocess.run(argv, cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    output = f"{result.stdout}{result.stderr}"
    assert result.returncode == 0, f"the wired {gate} gate fails on main:\n{output}"
    assert log_line in output, output


def _drop_last_published_author(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return the entries with one co-author removed from a shared record's published list."""
    return [
        (
            {**entry, "authors": entry["authors"][:-1]}
            if entry.get("id") == "seth2018opensim"
            else entry
        )
        for entry in entries
    ]


def _bump_published_year(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return the entries with a shared record's published year moved off the source value."""
    return [
        {**entry, "year": entry["year"] + 1} if entry.get("id") == "seth2018opensim" else entry
        for entry in entries
    ]


_TEETH: dict[
    str, tuple[Callable[[list[dict[str, Any]]], list[dict[str, Any]]], Callable[..., int]]
] = {
    "authors": (_drop_last_published_author, generate_bibliography_data.check_authors),
    "citations": (_bump_published_year, generate_bibliography_data.check_citations),
}


@pytest.mark.parametrize("gate", _GATE_IDS)
def test_wired_gate_exits_non_zero_when_the_source_disagrees(
    gate: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A published value the sources do not declare is a non-zero exit, not a warning."""
    doctor, check = _TEETH[gate]
    monkeypatch.chdir(REPO_ROOT)
    entries = json.loads(BIB_JSON.read_text(encoding="utf-8"))
    doctored = tmp_path / "bibliography.json"
    doctored.write_text(json.dumps(doctor(entries)), encoding="utf-8")

    assert check(doctored) == 1
