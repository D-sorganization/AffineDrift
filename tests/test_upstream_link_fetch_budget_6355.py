"""Bound the live UpstreamDrift link probes so no lane can hang (#6355).

Job 159768572206 died on ``time.sleep`` inside
``test_ledger_remote_paths_exist_at_pin``. Two probes were doing the same thing:
fetching every pinned path straight from raw.githubusercontent.com with the
library's 60 s socket timeout and up to three attempts plus backoff, i.e.

    3 x 60 s + backoff = 186 s for a *single* path

against the 120 s per-test timeout CI applies, while neither probe carried the
``requires_network`` marker that would keep it out of the offline lane.

Four legs are pinned here, for both probes:

1. per-attempt socket timeouts are bounded well under that per-test timeout;
2. the whole retry envelope, every backoff sleep included, fits it;
3. the live probes leave the offline lane;
4. the weekly link-checker schedule runs the same remote verification instead.
"""

from __future__ import annotations

import importlib
import inspect
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts import pinned_https
from scripts.pinned_https import read_pinned_https
from src.tools import upstream_article_ud_links as article_links
from src.tools import upstream_implementation_bridge as bridge

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

REPO_ROOT = Path(__file__).resolve().parents[1]
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci-standard.yml"
LINK_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "link-checker.yml"
SHA = "a" * 40
REMOTE_CHECKS = (
    "scripts/check_upstream_implementation_links.py",
    "scripts/check_upstream_article_ud_links.py",
)
LIVE_PROBES = (
    ("tests.test_upstream_implementation_links", "test_ledger_remote_paths_exist_at_pin"),
    ("tests.test_upstream_article_ud_links_5601", "test_governed_remote_paths_exist"),
)


def _library_default_timeout() -> float:
    """Return the socket timeout ``read_pinned_https`` uses when a caller passes none."""
    default = inspect.signature(read_pinned_https).parameters["timeout"].default
    return float(default)


def _probe_timeout() -> float:
    """Return the socket timeout a live existence probe actually applies."""
    return float(getattr(pinned_https, "PROBE_TIMEOUT_S", _library_default_timeout()))


def _ci_pytest_timeout() -> float:
    """Return the per-test timeout CI applies to the full suite."""
    timeouts = re.findall(r"--timeout=(\d+)", CI_WORKFLOW.read_text(encoding="utf-8"))
    assert timeouts, "ci-standard.yml no longer states a pytest --timeout"
    return float(min(int(value) for value in timeouts))


def _capture_timeouts(monkeypatch: pytest.MonkeyPatch, module: Any) -> dict[str, Any]:
    """Replace ``module.read_pinned_https`` with a recorder and return its last call."""
    seen: dict[str, Any] = {}

    def fake_read(url: str, **kwargs: Any) -> bytes:
        seen.clear()
        seen.update(kwargs, url=url)
        return b""

    monkeypatch.setattr(module, "read_pinned_https", fake_read)
    return seen


def _run(step: dict[str, Any], checker: str) -> bool:
    """True when a workflow step runs ``checker``."""
    return checker in str(step.get("run", ""))


@pytest.mark.unit
def test_bridge_fetch_bounds_the_socket_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pre: one bridge attempt may not spend the library's full default wait."""
    seen = _capture_timeouts(monkeypatch, bridge)
    bridge._default_fetch_path(SHA, "/src/x.py")

    timeout = float(seen.get("timeout", _library_default_timeout()))
    assert (
        timeout < _library_default_timeout()
    ), "the bridge existence check still waits the library default per attempt"
    assert timeout == pinned_https.PROBE_TIMEOUT_S
    assert seen["attempts"] == 1, "the outer retry loop owns the bridge retry budget"


@pytest.mark.unit
def test_article_fetch_bounds_the_socket_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pre: one governed-article attempt may not spend the library's full default wait."""
    seen = _capture_timeouts(monkeypatch, article_links)
    article_links._default_fetch(SHA, "src/x.py")

    timeout = float(seen.get("timeout", _library_default_timeout()))
    assert (
        timeout < _library_default_timeout()
    ), "the governed-article existence check still waits the library default per attempt"
    assert timeout == pinned_https.PROBE_TIMEOUT_S


@pytest.mark.unit
def test_library_retry_envelope_fits_one_ci_test_timeout() -> None:
    """Post: a throttled host cannot stretch one path past the per-test timeout."""
    attempts = pinned_https.DEFAULT_ATTEMPTS
    sleeps = (attempts - 1) * pinned_https.MAX_RETRY_DELAY_S
    envelope = attempts * _probe_timeout() + sleeps

    assert (
        envelope <= _ci_pytest_timeout()
    ), f"one path can burn {envelope:.0f} s against a {_ci_pytest_timeout():.0f} s test timeout"


@pytest.mark.unit
def test_bridge_retry_envelope_fits_one_ci_test_timeout() -> None:
    """Post: the bridge's own loop, sleeps included, fits the same timeout."""
    attempts = bridge.REMOTE_FETCH_ATTEMPTS
    sleeps = sum(bridge.REMOTE_RETRY_DELAY_S * attempt for attempt in range(1, attempts))
    envelope = attempts * _probe_timeout() + sleeps

    assert envelope <= _ci_pytest_timeout(), (
        f"one bridge path can burn {envelope:.0f} s against a "
        f"{_ci_pytest_timeout():.0f} s test timeout"
    )


@pytest.mark.unit
@pytest.mark.parametrize(("module_name", "probe_name"), LIVE_PROBES)
def test_live_probe_is_out_of_the_offline_lane(module_name: str, probe_name: str) -> None:
    """Each probe walks every live pin, so the offline lane must deselect it."""
    probe = getattr(importlib.import_module(module_name), probe_name)
    marks = {mark.name for mark in getattr(probe, "pytestmark", [])}

    assert (
        "requires_network" in marks
    ), f"{probe_name} runs in the offline lane, where it can only time out"


@pytest.mark.unit
@pytest.mark.parametrize("checker", REMOTE_CHECKS)
def test_weekly_schedule_runs_the_remote_check(checker: str) -> None:
    """The remote half the offline lane gave up must still run, on the schedule."""
    workflow = yaml.safe_load(LINK_WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(workflow, dict), "link-checker.yml is not a YAML mapping"

    jobs = [
        job
        for job in workflow["jobs"].values()
        if any(_run(step, checker) for step in job.get("steps", []))
    ]
    assert len(jobs) == 1, f"expected exactly one scheduled run of {checker}"

    commands = [
        str(step.get("run", ""))
        for job in jobs
        for step in job.get("steps", [])
        if _run(step, checker)
    ]
    assert "--skip-remote" not in commands[0], "the scheduled run must verify remote paths"

    condition = str(jobs[0].get("if", ""))
    assert "schedule" in condition and "workflow_dispatch" in condition
