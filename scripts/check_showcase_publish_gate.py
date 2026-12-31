#!/usr/bin/env python3
"""Fail the build when a showcase asset is published without a complete record (#6424).

Gated files are everything in ``SHOWCASE_DIRS``, every video in a published
resource folder, and every video, poster or caption track a rendered page uses.
Each one must be listed, with its SHA-256, in exactly one record under
``evidence/showcase_records/``, which also holds the schema.

* A ``swing_derived`` record needs source-data rights, energy closure within its
  tolerance, grip and shaft conventions, inertia status and owner sign-off.
* A ``synthetic`` record needs its in-repository sources and a label containing
  the word "synthetic", which every published page using the asset must show.
  A directly denied statement, such as "not synthetic", does not count. Wording
  that denies it from further away is left to reviewers.

The gate fails closed: a record that is missing, unreadable or invalid covers
nothing. It cannot tell whether a statement in a record is true, so reviewers
must still check the ``origin`` and open the sign-off link. Ordinary images
outside ``SHOWCASE_DIRS`` belong to ``check_figure_projection_records.py``.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import logging
import re
import sys
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, NoReturn
from urllib.parse import unquote

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.check_figure_projection_records import (  # noqa: E402 -- reason: sys.path modified above
    published_pages,
)
from src.affine_control.research_readiness.files import (  # noqa: E402 -- reason: sys.path modified above
    reject_duplicate_keys,
    schema_errors,
)
from src.tools.site_page_scan import (  # noqa: E402 -- reason: sys.path modified above
    INCLUDE_PATTERN,
    expand_includes,
    is_draft,
)
from src.tools.utils.link_utils import (  # noqa: E402 -- reason: sys.path modified above
    normalize_internal_url,
    resolve_relative_path,
)
from src.tools.visible_page_text import (  # noqa: E402 -- reason: sys.path modified above
    ACCEPTED_FORMS,
    disclosures,
    without_literal_code,
)

logger = logging.getLogger(__name__)

RECORDS_DIR = "evidence/showcase_records"
SCHEMA_PATH = REPO_ROOT / RECORDS_DIR / "schema/showcase-publish-record-v1.schema.json"
SHOWCASE_DIRS = ("static/explainers", "static/showcase")
VIDEO_SUFFIXES = ("mp4", "webm", "mov", "m4v", "ogv", "avi", "mkv")
PLACEHOLDERS = frozenset({"tbd", "todo", "pending", "unknown", "none", "n/a", "na", "-", "?"})

_VIDEO_URL = re.compile(
    rf"[^\s\"'()<>\[\]=]+\.(?:{'|'.join(VIDEO_SUFFIXES)})(?![\w.-])", re.IGNORECASE
)
#: Characters that end a URL written in Markdown, HTML, YAML or CSS.
_URL_BREAK = r"\s\"'()<>\[\]=,{}"
_VIDEO_SUFFIX = re.compile(rf"\.(?:{'|'.join(VIDEO_SUFFIXES)})(?![\w.-])", re.IGNORECASE)
#: A Markdown backslash escape of ASCII punctuation.
_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")
#: One pattern per attribute, so that no match swallows another attribute of the
#: same tag. A quoted value is read whole, because it may contain ">".
_SRC_URL = re.compile(
    r"<(?:video|source|track)\b(?:=\s*(?:\"[^\"]*\"|'[^']*')|=(?!\s*(?:\"[^\"]*\"|'[^']*'))|[^>=])*?"
    r"(?<=[\s/\"'])src\s*=\s*[\"']?([^\"'\s>]+)",
    re.IGNORECASE,
)
_POSTER_URL = re.compile(r"\b(?:poster|captions)\s*=\s*[\"']?([^\"'\s>]+)", re.IGNORECASE)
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


@dataclass
class GateReport:
    """Problems that block publication, and warnings about draft pages."""

    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Record:
    """A valid record: its id, the files it covers and its label, if synthetic."""

    id: str
    assets: frozenset[str]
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


def _asserts(pattern: re.Pattern[str], text: str) -> bool:
    """Return True if ``text`` holds a match that no word before it denies."""
    return any(
        not _DENIAL.search(_MARKUP.sub("", text[max(0, match.start() - 80) : match.start()]))
        for match in pattern.finditer(text)
    )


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
    if not _asserts(_SYNTHETIC, label) and not _keeps_legacy_label(record):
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
        records.append(Record(data["id"], frozenset(a["path"] for a in data["assets"]), label))
    return records, failures


def _resource_entries(root: Path) -> list[str]:
    """Return the ``project.resources`` entries of ``_quarto.yml``."""
    config = yaml.safe_load((root / "_quarto.yml").read_text(encoding="utf-8"))
    project = config.get("project") if isinstance(config, dict) else None
    entries = project.get("resources", []) if isinstance(project, dict) else None
    if not isinstance(entries, list) or not all(isinstance(entry, str) for entry in entries):
        raise ValueError("_quarto.yml project.resources must be a list of paths")
    return [entry for entry in entries if not entry.startswith("!")]


def _files_below(path: Path) -> Iterator[Path]:
    yield from (item for item in path.rglob("*") if item.is_file()) if path.is_dir() else (path,)


def published_media(root: Path) -> set[str]:
    """Return gated files that the site publishes whether or not a page uses them."""
    media = {item for name in SHOWCASE_DIRS for item in (root / name).rglob("*") if item.is_file()}
    for entry in _resource_entries(root):
        for match in root.glob(entry.strip("/")):
            media.update(
                item
                for item in _files_below(match)
                if item.suffix.lower().lstrip(".") in VIDEO_SUFFIXES
            )
    return {item.relative_to(root).as_posix() for item in media}


def _unescaped(content: str) -> str:
    """Undo HTML entities and Markdown escapes, as Pandoc does to a link target."""
    return _ESCAPE.sub(r"\1", html.unescape(content))


def _encoded_video_urls(content: str) -> set[str]:
    """Return link targets that name a video only once decoded, such as ``a%2Emp4``."""
    token = re.compile(rf"[^{_URL_BREAK}]+")
    written = set(token.findall(content))
    urls = set()
    for url in token.findall(_unescaped(content)):
        if "%" not in url and url in written:  # already matched as written
            continue
        path = url
        while (decoded := unquote(path)) != path:  # twice-encoded names fail closed
            path = decoded
        if _VIDEO_SUFFIX.search(path):
            urls.add(url)
    return urls


def _page_media(root: Path, page: Path, content: str) -> tuple[set[str], list[str]]:
    """Return the gated files a page uses, and references that cannot be checked."""
    urls = {match.group(0) for match in _VIDEO_URL.finditer(content)}
    for pattern in (_SRC_URL, _POSTER_URL):
        urls |= {match.group(1) for match in pattern.finditer(content)}
    urls |= _encoded_video_urls(content)
    used: set[str] = set()
    problems = [
        f"include {match.group(1)} cannot be resolved"
        for match in INCLUDE_PATTERN.finditer(content)
    ]
    for url in sorted(urls):
        local = normalize_internal_url(url)
        target = resolve_relative_path(root=root, source_file=page, url=local) if local else None
        path = _repo_file(root, str(target)) if target else None
        if path is None:
            problems.append(f"media {url} is not a local file, so it cannot be checked")
        else:
            used.add(path)
    return used, problems


def _mentioned(root: Path, page: Path, content: str, assets: set[str]) -> set[str]:
    """Return the recorded assets a page refers to in any way: image, link or markup.

    A mention counts if it resolves to the file, or ends in its repository path
    (a full site address). Other files with the same name do not.
    """
    text = unquote(_unescaped(content))
    mentioned = set()
    for asset in assets:
        name = asset.rsplit("/", 1)[-1]
        if name not in text:
            continue
        # Start only where a token starts, so that the scan stays linear.
        pattern = rf"(?<![^{_URL_BREAK}])[^{_URL_BREAK}]*(?<![\w-]){re.escape(name)}(?![\w-])"
        for match in re.finditer(pattern, text):
            local = normalize_internal_url(match[0])
            target = (
                resolve_relative_path(root=root, source_file=page, url=local) if local else None
            )
            if match[0].endswith(f"/{asset}") or (
                target and _repo_file(root, str(target)) == asset
            ):
                mentioned.add(asset)
    return mentioned


def _check_page(root: Path, page: Path, records: Sequence[Record], report: GateReport) -> set[str]:
    """Add one page's problems to ``report`` and return the gated files it uses."""
    name = page.relative_to(root).as_posix()
    expanded = expand_includes(root, page)
    content = without_literal_code(expanded)
    used, problems = _page_media(root, page, content)
    report.failures += [f"{name}: {problem}" for problem in problems]
    # The label check reads every block itself, so it takes the page as written.
    texts = [_one_line(text) for text in disclosures(expanded)]
    recorded = {asset for record in records if record.label for asset in record.assets}
    shown = used | _mentioned(root, page, content, recorded)
    for record in records:
        if not record.label or not record.assets & shown:
            continue
        whole_label = re.compile(rf"(?<![^\W_]){re.escape(record.label)}(?![^\W_])")
        if not any(_asserts(whole_label, text) for text in texts):
            bucket = report.warnings if is_draft(page) else report.failures
            bucket.append(
                f"{name}: does not show the synthetic label of record {record.id} "
                f"in an accepted form: {ACCEPTED_FORMS}"
            )
    return used


def check_site(root: Path, today: date) -> GateReport:
    """Report every showcase asset that is not cleared for publication.

    Raises:
        OSError, ValueError, yaml.YAMLError: if the site configuration is
            missing or unusable, because the published files are then unknown.
    """
    root = root.resolve()
    records, failures = load_records(root, today)
    report = GateReport(failures=failures)
    media = published_media(root)
    pages = published_pages(root)
    if not pages:
        raise ValueError("_quarto.yml project.render matches no pages")
    for page in pages:
        media |= _check_page(root, page, records, report)
    covered = Counter(asset for record in records for asset in record.assets)
    labels = Counter(record.label for record in records if record.label)
    report.failures += [
        f"{path}: no publish record covers this asset" for path in sorted(media - covered.keys())
    ]
    report.failures += [
        f"{path}: more than one record covers this asset"
        for path, count in sorted(covered.items())
        if count > 1
    ]
    report.failures += [
        f"label is shared by {count} records: {label}"
        for label, count in sorted(labels.items())
        if count > 1
    ]
    return report


def main(argv: Sequence[str] | None = None) -> int:
    """Run the gate, log every problem and return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    args = parser.parse_args(argv)
    try:
        report = check_site(args.root, datetime.now(UTC).date())
    except (OSError, ValueError, yaml.YAMLError) as exc:
        logger.error("showcase publish gate could not run: %s", exc)
        return 1
    for line in report.warnings:
        logger.warning("draft page: %s", line)
    for line in report.failures:
        logger.error("showcase publish gate: %s", line)
    if report.failures:
        logger.error("Do not publish. Complete the records in %s first.", RECORDS_DIR)
        return 1
    logger.info("Every showcase asset has a complete publish record.")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    raise SystemExit(main())
