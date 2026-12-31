"""Publish records that clear showcase assets for the site (#6424, #6428).

Each file under ``evidence/showcase_records/`` lists assets with their SHA-256.

* A ``swing_derived`` record needs source-data rights, energy closure within its
  tolerance, grip and shaft conventions, inertia status and owner sign-off.
* A ``synthetic`` record needs its in-repository sources and a label containing
  the word "synthetic". A directly denied statement, such as "not synthetic",
  does not count. Wording that denies it from further away is left to reviewers.

A record that is unreadable or invalid clears nothing. This module cannot tell
whether a statement in a record is true, so reviewers must still check the
``origin`` and open the sign-off link.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, NoReturn

from src.affine_control.research_readiness.files import reject_duplicate_keys, schema_errors

REPO_ROOT = Path(__file__).resolve().parent.parent
RECORDS_DIR = "evidence/showcase_records"
SCHEMA_PATH = REPO_ROOT / RECORDS_DIR / "schema/showcase-publish-record-v1.schema.json"
PLACEHOLDERS = frozenset({"tbd", "todo", "pending", "unknown", "none", "n/a", "na", "-", "?"})

_SYNTHETIC = re.compile(r"(?<![^\W_])synthetic(?![^\W_])", re.IGNORECASE)
#: A word that denies what follows it, allowing hyphens and filler words between.
_DENIAL = re.compile(
    r"(?:\b(?:not|non|no|never|neither|nor|un)|n['\u2019]t)"
    r"(?:[\s\-\u2010-\u2015]+(?:a|an|the|actually|really|truly|fully|entirely|purely|wholly))*"
    r"[\s\-\u2010-\u2015]*$",
    re.IGNORECASE,
)
#: Markup that may sit between a denial and the word it denies.
_MARKUP = re.compile(r"[*_~`()\[\]\\\"\u201c\u201d]")


@dataclass(frozen=True)
class LegacyException:
    """An old label and the only ``(path, sha256)`` pairs it may still clear."""

    label: str
    assets: frozenset[tuple[str, str]]


#: Published before this gate, with captions that say "Exploratory model output"
#: instead of "synthetic". Changing them expires two signed claim reviews. An
#: added or replaced file is not covered, so its record must say "synthetic".
#: Never add to these.
LEGACY_EXCEPTIONS = {
    "drift-vs-control": LegacyException(
        "Drift and control in a two-link model (44 s, captioned). "
        "Exploratory model output, generated from",
        frozenset(
            {
                (
                    "static/explainers/drift-vs-control.mp4",
                    "e0057f7c47dc1ab76ede351fb66284306161b403f7081f0fd7cbc326696dd559",
                ),
                (
                    "static/explainers/drift-vs-control.webm",
                    "2482bf49b592c7c1e0b0e6f2ed90f13b93145f9e5cf410ec46741bbe61705a48",
                ),
                (
                    "static/explainers/drift-vs-control.poster.png",
                    "759f43ed488b05c609e4137b3e5e1133e555cc2f705a2d15c4333e5153889b07",
                ),
                (
                    "static/explainers/drift-vs-control.en.vtt",
                    "1f65772230545b48ba8d79be6bcad8fd57cc65b9951234d38413a733f43ddb0f",
                ),
            }
        ),
    ),
    "ztcf": LegacyException(
        "A zero-torque counterfactual, step by step (44 s, captioned). "
        "Exploratory model output, generated from",
        frozenset(
            {
                (
                    "static/explainers/ztcf.mp4",
                    "55149237e1d6f32479927e3cfc69f479ac046461b39bedf328bfb564075cfe1e",
                ),
                (
                    "static/explainers/ztcf.webm",
                    "869a667726a4787a12dd34df8cbf6aba517f5b3e9399b0ac7faa719da43d07aa",
                ),
                (
                    "static/explainers/ztcf.poster.png",
                    "1f444c7b39a091e43f563120380415ded85380f1dc8c19bb8c0939f85d93788a",
                ),
                (
                    "static/explainers/ztcf.en.vtt",
                    "ed803d7f1241492bff5487abc3c8cd2700f9502b754b94ff5e09f7268275eebc",
                ),
            }
        ),
    ),
}


@dataclass(frozen=True)
class Record:
    """A valid record: its id, the SHA-256 of each file and its label, if synthetic."""

    id: str
    assets: Mapping[str, str]
    label: str | None


def _reject_constant(value: str) -> NoReturn:
    raise ValueError(f"non-finite number {value}")


def _repo_file(root: Path, raw: str) -> str | None:
    """Return the resolved repo-relative path of an existing file, else ``None``."""
    base = root.resolve()
    target = (base / raw).resolve()
    if not target.is_relative_to(base) or not target.is_file():
        return None
    return target.relative_to(base).as_posix()


def _strings(value: object) -> Iterator[str]:
    """Yield every string value nested in decoded JSON."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict | list):
        for item in value.values() if isinstance(value, dict) else value:
            yield from _strings(item)


def _asset_problems(root: Path, assets: Sequence[dict[str, str]]) -> list[str]:
    problems = []
    for asset in assets:
        path = asset["path"]
        if _repo_file(root, path) != path:
            problems.append(f"asset {path} is not a file at that exact repository path")
        elif hashlib.sha256((root / path).read_bytes()).hexdigest() != asset["sha256"]:
            problems.append(f"asset {path} does not match its recorded sha256")
    return problems


def _swing_problems(record: dict[str, Any], today: date) -> list[str]:
    problems = []
    closure = record["energy_closure"]
    if not abs(closure["relative_residual"]) <= closure["tolerance"]:
        problems.append("energy_closure residual exceeds its tolerance")
    cleared = date.fromisoformat(record["source_rights"]["recorded_on"])
    signed = date.fromisoformat(record["owner_sign_off"]["signed_on"])
    if not cleared <= signed <= today:
        problems.append("owner_sign_off must follow source_rights and not be in the future")
    return problems


def _one_line(text: str) -> str:
    """Collapse every run of whitespace to one space."""
    return " ".join(text.split())


def is_denied(before: str) -> bool:
    """Return True if ``before`` ends in a word that denies what follows it."""
    return _DENIAL.search(_MARKUP.sub("", before[-80:])) is not None


def _says_synthetic(label: str) -> bool:
    return any(not is_denied(label[: match.start()]) for match in _SYNTHETIC.finditer(label))


def _keeps_legacy_label(record: dict[str, Any]) -> bool:
    """Return True if the record clears only original files under their old label."""
    legacy = LEGACY_EXCEPTIONS.get(record["id"])
    if legacy is None or _one_line(record["label"]) != legacy.label:
        return False
    return {(asset["path"], asset["sha256"]) for asset in record["assets"]} <= legacy.assets


def _synthetic_problems(root: Path, record: dict[str, Any]) -> list[str]:
    problems = [
        f"source {source} does not exist"
        for source in record["sources"]
        if _repo_file(root, source) is None
    ]
    label = _one_line(record["label"])
    if not _says_synthetic(label) and not _keeps_legacy_label(record):
        problems.append('label must describe the asset as "synthetic"')
    return problems


def _record_problems(root: Path, name: str, record: Any, today: date) -> list[str]:
    """Return every reason a decoded record cannot clear its assets."""
    problems = schema_errors(record, SCHEMA_PATH)
    if problems:
        return problems
    problems = _asset_problems(root, record["assets"])
    if record["id"] != name:
        problems.append("id must match the file name")
    if any(text.strip().lower() in PLACEHOLDERS for text in _strings(record)):
        problems.append("a field holds a placeholder instead of evidence")
    if record["origin"] == "swing_derived":
        return problems + _swing_problems(record, today)
    return problems + _synthetic_problems(root, record)


def load_records(root: Path, today: date) -> tuple[list[Record], list[str]]:
    """Return the valid records and the problems found in all the others."""
    records: list[Record] = []
    failures: list[str] = []
    for path in sorted((root / RECORDS_DIR).glob("*.json")):
        try:
            data = json.loads(
                path.read_text(encoding="utf-8"),
                object_pairs_hook=reject_duplicate_keys,
                parse_constant=_reject_constant,
            )
            problems = _record_problems(root, path.stem, data, today)
        except (OSError, ValueError, RecursionError) as exc:
            problems = [f"unreadable record: {exc}"]
        if problems:
            failures += [f"{RECORDS_DIR}/{path.name}: {problem}" for problem in problems]
            continue
        label = _one_line(data["label"]) if data["origin"] == "synthetic" else None
        records.append(Record(data["id"], {a["path"]: a["sha256"] for a in data["assets"]}, label))
    return records, failures
