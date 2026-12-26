"""Measures the #6174 closes-link adoption baseline from a merged-PR dump.

#6174 rolls the gate out in two stages: report-only first, then "flip to required
once the baseline is measured". The gate is live on ``main``; the measurement is
not, so this script turns a ``gh pr list --json`` dump into the adoption rate the
owner needs (the issue records 27.85 percent against a 75 target). Every verdict
comes from the one shared parser in ``scripts/check_closes_link.py``, so the
baseline cannot drift from what the gate enforces. The recommendation is advice:
the flip-to-required step stays an owner decision.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import sys
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from types import ModuleType
from typing import cast

TARGET_ADOPTION_RATE = Decimal("0.75")
RATE_PRECISION = Decimal("0.0001")
MAX_RECORDS = 5000
MAX_PR_NUMBER = 9_999_999
MAX_TITLE_LEN = 1024
MAX_BODY_LEN = 262_144
MAX_LABELS = 256
_APP_LOGIN_PREFIX = "app/"
_ADOPTED = "closing_link_present"
_WAIVED = "closes_waiver_label"
_REFS_ONLY = "refs_only_without_waiver"
_MISSING = "missing_issue_link"
_ENFORCED_REASONS = frozenset({_ADOPTED, _WAIVED, _REFS_ONLY, _MISSING})
_EXEMPT_REASONS = frozenset(
    {"exempt_prefix", "bot_author_exempt", "not_feat_or_fix", "merge_group_noop"}
)


class BaselineContractError(ValueError):
    """Fail-closed DbC violation; the CLI maps it to exit code 2."""


def _load_shared_engine() -> ModuleType:
    """Load ``scripts/check_closes_link.py``, the single verdict parser."""
    with suppress(ImportError):
        from scripts import check_closes_link

        return cast(ModuleType, check_closes_link)
    path = Path(__file__).resolve().parent / "check_closes_link.py"
    spec = importlib.util.spec_from_file_location("closes_link_shared", path)
    if spec is None or spec.loader is None:
        raise BaselineContractError("shared checker script is unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_SHARED = _load_shared_engine()


@dataclass(frozen=True)
class PrRecord:
    """One merged PR, validated: many inputs travel as a single record."""

    number: int
    title: str
    body: str
    labels: tuple[str, ...]
    author: str


@dataclass(frozen=True)
class BaselineReport:
    """Immutable measurement; rates are Decimals, never binary floats."""

    sample_size: int
    enforced_total: int
    exempt_total: int
    closing_link_total: int
    waived_total: int
    refs_without_waiver_total: int
    missing_link_total: int
    adoption_rate: Decimal | None
    target_rate: Decimal
    meets_target: bool | None
    recommendation: str


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(RATE_PRECISION, rounding=ROUND_HALF_UP)


def _require_str(name: str, value: object, *, allow_none: bool = False, limit: int = 0) -> str:
    """Return a NUL-free str (``None`` becomes ``""`` only when allowed)."""
    if value is None and allow_none:
        return ""
    if isinstance(value, bool) or not isinstance(value, str):
        raise BaselineContractError(f"{name} must be a str, got {type(value).__name__}")
    if "\x00" in value:
        raise BaselineContractError(f"{name} must not contain a NUL byte")
    if limit and len(value) > limit:
        raise BaselineContractError(f"{name} must be at most {limit} characters")
    return value


def _require_labels(value: object, number: int) -> tuple[str, ...]:
    """Return label names from strings or ``{'name': str}``; refuse a bare string."""
    bad = f"record {number}: labels must be a sequence of str or {{'name': str}}"
    if isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Sequence):
        raise BaselineContractError(bad)
    if len(value) > MAX_LABELS:
        raise BaselineContractError(f"record {number}: labels must be at most {MAX_LABELS}")
    names = []
    for item in value:
        if isinstance(item, str):
            name = item
        elif isinstance(item, Mapping) and isinstance(item.get("name"), str):
            name = cast(str, item["name"])
        else:
            raise BaselineContractError(bad)
        if "\x00" in name:
            raise BaselineContractError(f"record {number}: label must not contain a NUL byte")
        names.append(name)
    return tuple(names)


def _normalise_app_login(login: str, number: int) -> str:
    """Map gh's ``app/<name>`` App login to the ``<name>[bot]`` form the gate sees."""
    if not login.startswith(_APP_LOGIN_PREFIX):
        return login
    name = login[len(_APP_LOGIN_PREFIX) :].strip()
    if not name or any(char in name for char in "[]/"):
        raise BaselineContractError(f"record {number}: author.login must name one App")
    return f"{name}[bot]"


def _author_of(record: Mapping[str, object], number: int) -> str:
    """Accept ``author`` as a login string or GitHub's ``{'login': ...}`` object.

    ``gh pr list --json author`` reports App PRs as ``app/<name>`` while the
    gate's event payload carries ``<name>[bot]``, so the App form is normalised
    before the shared parser judges it; otherwise a bot ``fix`` PR lands in the
    enforced denominator and the baseline drifts from the gate.
    """
    raw = record.get("author", "")
    if isinstance(raw, Mapping):
        if raw.get("login") is None:
            raise BaselineContractError(f"record {number}: author mapping must carry a login")
        return _normalise_app_login(_require_str("author.login", raw["login"]), number)
    return _normalise_app_login(_require_str("author", raw, allow_none=True), number)


def _record_from(item: object, position: int) -> PrRecord:
    """Validate one dump entry into a record, failing closed on any breach."""
    if not isinstance(item, Mapping):
        raise BaselineContractError(f"record {position} must be a mapping, not a list")
    if any(not isinstance(key, str) for key in item):
        raise BaselineContractError(f"record {position} must have string keys")
    number = item.get("number")
    if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= MAX_PR_NUMBER:
        raise BaselineContractError(
            f"record {position}: number must be an int in [1, {MAX_PR_NUMBER}]"
        )
    title = _require_str("title", item.get("title"), limit=MAX_TITLE_LEN)
    if not title.strip():
        raise BaselineContractError(f"record {number}: title must be non-empty")
    return PrRecord(
        number=number,
        title=title,
        body=_require_str("body", item.get("body", ""), allow_none=True, limit=MAX_BODY_LEN),
        labels=_require_labels(item.get("labels", ()), number),
        author=_author_of(item, number),
    )


def parse_records(payload: object) -> tuple[PrRecord, ...]:
    """Validate a merged-PR dump, refusing anything malformed.

    ``payload`` must be a list of at most 5000 mappings with string keys, each
    with an in-range unique integer ``number``, a non-empty string ``title``, a
    string-or-null ``body``, a bounded ``labels`` sequence and an ``author``
    string, null or login mapping. A malformed sample never becomes a number: a
    partial measurement is more dangerous than no measurement.
    """
    if isinstance(payload, (str, bytes, bytearray)) or not isinstance(payload, Sequence):
        raise BaselineContractError("payload must be a list of PR records")
    if len(payload) > MAX_RECORDS:
        raise BaselineContractError(f"payload must be a list of at most {MAX_RECORDS} records")
    records = [_record_from(item, position) for position, item in enumerate(payload)]
    seen: set[int] = set()
    for record in records:
        if record.number in seen:
            raise BaselineContractError(f"record {record.number}: duplicate PR number")
        seen.add(record.number)
    return tuple(records)


def _validate_target_rate(target_rate: object) -> tuple[Decimal, Decimal]:
    """Return ``(exact, quantised)`` for a target, refusing non-finite or out-of-range."""
    if isinstance(target_rate, bool) or not isinstance(target_rate, (int, float, Decimal)):
        raise BaselineContractError("target_rate must be a finite number in (0, 1]")
    exact = Decimal(str(target_rate))
    if not exact.is_finite() or not Decimal(0) < exact <= Decimal(1):
        raise BaselineContractError("target_rate must be a finite decimal in (0, 1]")
    target = _quantize(exact)
    if target <= Decimal(0):
        raise BaselineContractError(f"target_rate must survive {RATE_PRECISION} precision")
    return exact, target


def _verdict_of(record: PrRecord) -> str:
    """Ask the single shared parser for this record's reason, never trusting the dump."""
    try:
        verdict = _SHARED.evaluate_closes_link(
            title=record.title,
            body=record.body,
            labels=record.labels,
            author=record.author,
            event_name="pull_request",
        )
    except Exception as exc:  # a shared-engine refusal is our refusal
        raise BaselineContractError(f"record {record.number}: {exc}") from exc
    reason = str(verdict.reason)
    if reason not in _ENFORCED_REASONS and reason not in _EXEMPT_REASONS:
        raise BaselineContractError(f"record {record.number}: unknown reason {reason!r}")
    return reason


def measure_closes_link_baseline(
    records: Sequence[object],
    target_rate: Decimal | float = TARGET_ADOPTION_RATE,
) -> BaselineReport:
    """Recompute every verdict with the shared parser and report the adoption rate.

    ``records`` must be a non-empty list :func:`parse_records` accepts and
    ``target_rate`` a finite number in ``(0, 1]``. ``enforced_total`` counts only
    PRs the gate applies to (feat/fix, non-bot, non-exempt title);
    ``adoption_rate`` is ``closing_link_total / enforced_total`` at four decimal
    places or ``None``; ``meets_target`` compares the unrounded ratio, so rounding
    can never turn a miss into a pass; ``recommendation`` is advice, not a change.
    """
    exact, target = _validate_target_rate(target_rate)
    parsed = parse_records(records)
    if not parsed:
        raise BaselineContractError("records must be a non-empty list of PR records")

    tally = dict.fromkeys(_ENFORCED_REASONS, 0)
    exempt = 0
    for record in parsed:
        reason = _verdict_of(record)
        if reason in tally:
            tally[reason] += 1
        else:
            exempt += 1
    enforced = sum(tally.values())
    adopted = tally[_ADOPTED]
    rate = _quantize(Decimal(adopted) / Decimal(enforced)) if enforced else None
    # Exact scale comparison: 2/3 quantises to 0.6667 but must not pass a 0.6667 target.
    meets = None if not enforced else Decimal(adopted) >= exact * Decimal(enforced)
    advice = (
        "insufficient-sample"
        if meets is None
        else ("owner-review-flip" if meets else "keep-report-only")
    )
    return BaselineReport(
        sample_size=len(parsed),
        enforced_total=enforced,
        exempt_total=exempt,
        closing_link_total=adopted,
        waived_total=tally[_WAIVED],
        refs_without_waiver_total=tally[_REFS_ONLY],
        missing_link_total=tally[_MISSING],
        adoption_rate=rate,
        target_rate=target,
        meets_target=meets,
        recommendation=advice,
    )


def render_report(report: BaselineReport) -> str:
    """Return canonical JSON for the measurement, rates as exact decimal strings."""
    return json.dumps(
        {
            "adoption_rate": None if report.adoption_rate is None else str(report.adoption_rate),
            "closing_link_total": report.closing_link_total,
            "decision_owner_gated": True,
            "enforced_total": report.enforced_total,
            "exempt_total": report.exempt_total,
            "meets_target": report.meets_target,
            "missing_link_total": report.missing_link_total,
            "note": "flip-to-required is an owner decision; this report measures only.",
            "recommendation": report.recommendation,
            "refs_without_waiver_total": report.refs_without_waiver_total,
            "sample_size": report.sample_size,
            "target_rate": str(report.target_rate),
            "waived_total": report.waived_total,
        },
        sort_keys=True,
        allow_nan=False,
    )


def _read_payload(path: str) -> object:
    """Read JSON from ``path`` (``-`` means stdin) as UTF-8, BOM tolerated.

    An unreadable path is a contract violation, not a traceback; the local path is
    never echoed back into the record, only the OS reason.
    """
    try:
        raw = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
    except OSError as exc:
        detail = getattr(exc, "strerror", None) or type(exc).__name__
        raise BaselineContractError(f"payload unreadable: {detail}") from exc
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BaselineContractError(f"payload is not valid UTF-8 JSON: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: 0 on a successful measurement, 2 on a contract violation."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logger = logging.getLogger(__name__)
    parser = argparse.ArgumentParser(description="Measure #6174 closes-link adoption.")
    parser.add_argument("--json-path", default="-", help="gh pr list --json dump, or - for stdin")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        report = measure_closes_link_baseline(cast("list[object]", _read_payload(args.json_path)))
    except BaselineContractError as exc:
        sys.stdout.write(json.dumps({"error": str(exc)}, sort_keys=True) + "\n")
        logger.error("closes-link baseline contract violation: %s", exc)
        return 2
    sys.stdout.write(render_report(report) + "\n")
    logger.info(
        "closes-link adoption: rate=%s target=%s recommendation=%s",
        report.adoption_rate,
        report.target_rate,
        report.recommendation,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
