"""Verify Tools source pins cited by ``articles/green-simulation.qmd`` (#5601).

The article states that Tools ``96ab281e`` uses a 2 ms RK4 step, stops at
0.005 m/s or 60 s, rolls with the full slope term, uses groove fraction
0.87, and captures with hole radius 0.054 m. Those statements are checked
against the pinned file text. This module does not estimate a new physical
constant.
"""

from __future__ import annotations

import urllib.error
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from scripts.pinned_https import GITHUB_RAW_HOST, read_pinned_https, require_commit_sha

_ORG = "D-sorganization"
_ALLOWED_REPOSITORIES = frozenset({"Tools"})
_TOOLS_COMMIT = "96ab281ef0af185640e93571dd4bf2b94ff761a5"
_GREEN = "src/shared/python/swing_sim/putting/green.py"
_ROLL = "src/shared/python/swing_sim/putting/roll.py"
_CAPTURE = "src/shared/python/swing_sim/putting/capture.py"


@dataclass(frozen=True)
class SourcePin:
    """One pinned file and the source text the article already relies on."""

    repository: str
    commit: str
    path: str
    needles: tuple[str, ...]


GREEN_SIMULATION_TOOLS_PINS: tuple[SourcePin, ...] = (
    SourcePin(
        repository="Tools",
        commit=_TOOLS_COMMIT,
        path=_GREEN,
        needles=(
            "_DT_S = 0.002",
            "_STOP_SPEED_MPS = 0.005",
            "_MAX_TIME_S = 60.0",
            "dv/dt = -mu_r g v_hat + g_par",
        ),
    ),
    SourcePin(
        repository="Tools",
        commit=_TOOLS_COMMIT,
        path=_ROLL,
        needles=("_GROOVE_CONTACT_FRACTION = 0.87",),
    ),
    SourcePin(
        repository="Tools",
        commit=_TOOLS_COMMIT,
        path=_CAPTURE,
        needles=("HOLE_RADIUS_M = 0.054",),
    ),
)


def _require_pin(pin: SourcePin) -> None:
    """Preconditions for one pin. Fail before any fetch."""
    if pin.repository not in _ALLOWED_REPOSITORIES:
        raise ValueError(f"repository is not a governed provider: {pin.repository!r}")
    require_commit_sha(pin.commit)
    path = PurePosixPath(pin.path)
    if (
        not pin.path
        or "\\" in pin.path
        or path.is_absolute()
        or ".." in path.parts
        or path.parts == ()
    ):
        raise ValueError(f"path must be a relative repository path: {pin.path!r}")
    if not pin.needles or any(
        not isinstance(needle, str) or needle == "" for needle in pin.needles
    ):
        raise ValueError(f"needles must be non-empty strings: {pin.path}")


def article_pin_findings(article_text: str, pins: Sequence[SourcePin]) -> list[str]:
    """Return findings when the article omits a governed pin commit.

    Pre: ``article_text`` is non-empty and every pin meets :func:`_require_pin`.
    Post: each finding names the missing commit.
    """
    if not isinstance(article_text, str) or article_text.strip() == "":
        raise ValueError("article text must be non-empty")
    if not pins:
        raise ValueError("pins must be non-empty")
    findings: list[str] = []
    seen: set[str] = set()
    for pin in pins:
        _require_pin(pin)
        if pin.commit in seen:
            continue
        seen.add(pin.commit)
        if pin.commit not in article_text:
            finding = f"article omits governed pin {pin.commit}"
            if pin.commit not in finding:
                raise AssertionError("article finding must name the commit")
            findings.append(finding)
    return findings


def default_fetch(pin: SourcePin) -> str:
    """Fetch one pinned blob from raw.githubusercontent.com.

    Pre: ``pin`` meets :func:`_require_pin`.
    Post: the return value is the decoded file text.
    """
    _require_pin(pin)
    url = f"https://{GITHUB_RAW_HOST}/{_ORG}/{pin.repository}/{pin.commit}/{pin.path}"
    body = read_pinned_https(url, host=GITHUB_RAW_HOST, timeout=60.0)
    return body.decode("utf-8")


def verify_source_pins(
    pins: Sequence[SourcePin],
    *,
    fetch: Callable[[SourcePin], str] = default_fetch,
) -> list[str]:
    """Return one finding per missing needle or unreadable pinned file.

    Pre: ``pins`` is non-empty and each pin meets :func:`_require_pin`.
    The fetch callable is not called for a pin that fails that contract.
    Post: every finding names that pin's commit and path.
    """
    if not pins:
        raise ValueError("pins must be non-empty")
    findings: list[str] = []
    for pin in pins:
        _require_pin(pin)
        try:
            text = fetch(pin)
        except FileNotFoundError:
            findings.append(_finding(pin, "missing remote file"))
            continue
        except urllib.error.HTTPError as error:
            findings.append(_finding(pin, f"HTTP {error.code}"))
            continue
        except UnicodeDecodeError as error:
            findings.append(_finding(pin, f"undecodable text: {error.reason}"))
            continue
        except OSError as error:
            findings.append(_finding(pin, f"failed to fetch: {error}"))
            continue
        if not isinstance(text, str):
            raise TypeError("fetch must return str")
        for needle in pin.needles:
            if needle not in text:
                findings.append(_finding(pin, f"missing {needle!r}"))
    return findings


def _finding(pin: SourcePin, detail: str) -> str:
    """Build a finding that names the pin. Post: commit and path are present."""
    finding = f"{pin.repository}@{pin.commit}:{pin.path}: {detail}"
    if pin.commit not in finding or pin.path not in finding:
        raise AssertionError("source finding must name the commit and path")
    return finding
