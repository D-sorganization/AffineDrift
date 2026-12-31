#!/usr/bin/env python3
"""Fail when the built site publishes a showcase asset that is not cleared (#6424, #6428).

This gate reads the rendered site, not page source. ``showcase_render_probe.js``
loads every built page in a real browser and reports the files each page uses and
whether a reader can see each label.

Gated files are everything built into ``SHOWCASE_DIRS``, every built video, and
every video, poster or caption track a page uses. Each one must be listed, with
the SHA-256 of the built file, in exactly one record (``showcase_publish_records``).
A page that uses a synthetic asset, even as a link, must visibly show its label in
every view: two screen sizes, each in light and dark mode.

The gate fails closed. A page that was not built or did not load, a stylesheet or
script that did not load, a missing browser, a timeout and an empty site all fail.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.check_figure_projection_records import (  # noqa: E402 -- reason: sys.path modified above
    published_pages,
)
from scripts.showcase_publish_records import (  # noqa: E402 -- reason: sys.path modified above
    RECORDS_DIR,
    Record,
    is_denied,
    load_records,
)

logger = logging.getLogger(__name__)

PROBE_SCRIPT = REPO_ROOT / "scripts/showcase_render_probe.js"
PROBE_TIMEOUT_SECONDS = 30 * 60
SHOWCASE_DIRS = ("static/explainers", "static/showcase")
_VIDEO_NAME = re.compile(r"\.(?:mp4|webm|mov|m4v|ogv|avi|mkv)$", re.IGNORECASE)


class GateError(RuntimeError):
    """The gate could not check the site, so nothing may be published."""


@dataclass(frozen=True)
class View:
    """One way a reader opens a page."""

    id: str
    width: int
    height: int
    color_scheme: str


#: Every page is opened in these views to find the assets it uses.
SCAN_VIEWS = (View("desktop-light", 1280, 800, "light"), View("phone-light", 390, 844, "light"))
#: Pages that need a label are also opened in these.
DARK_VIEWS = (View("desktop-dark", 1280, 800, "dark"), View("phone-dark", 390, 844, "dark"))


@dataclass(frozen=True)
class Reference:
    """An address found on a loaded page.

    ``media`` is a video, poster, caption track or embedded file made by a script.
    ``link`` is any other address the page links to or requests. ``mention`` is a
    word in another attribute that may be an address, so it only counts if it leads
    to a built file.
    """

    url: str
    kind: str


@dataclass(frozen=True)
class Sighting:
    """One place where a label's text is on the page, and whether it can be seen."""

    before: str
    visible: bool
    reason: str


@dataclass(frozen=True)
class PageView:
    """What the browser reported for one page in one view."""

    page: str
    view: str
    problems: tuple[str, ...]
    references: tuple[Reference, ...]
    sightings: Mapping[str, tuple[Sighting, ...]]


@dataclass(frozen=True)
class ProbeRequest:
    """Pages to open, relative to the built site, and the labels to look for by id."""

    site: Path
    origin: str
    pages: tuple[str, ...]
    views: tuple[View, ...]
    labels: Mapping[str, str]
    load_timeout_ms: int = 45_000


Probe = Callable[[ProbeRequest], Sequence[PageView]]


def _page_view(raw: Mapping[str, Any]) -> PageView:
    return PageView(
        page=raw["page"],
        view=raw["view"],
        problems=tuple(raw["problems"]),
        references=tuple(Reference(item["url"], item["kind"]) for item in raw["references"]),
        sightings={
            label: tuple(Sighting(s["before"], s["visible"] is True, s["reason"]) for s in found)
            for label, found in raw["sightings"].items()
        },
    )


def browser_probe(request: ProbeRequest) -> list[PageView]:
    """Open the pages in Chromium and return its report.

    Raises:
        GateError: if the browser cannot run, does not finish or reports nonsense.
    """
    payload = {
        "site": str(request.site),
        "origin": request.origin,
        "pages": request.pages,
        "views": [asdict(view) for view in request.views],
        "labels": dict(request.labels),
        "load_timeout_ms": request.load_timeout_ms,
    }
    try:
        done = subprocess.run(
            ["node", str(PROBE_SCRIPT)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=REPO_ROOT,
            timeout=PROBE_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GateError(f"the browser run could not finish: {exc}") from exc
    if done.returncode != 0:
        raise GateError(f"the browser run failed: {done.stderr.strip()[-2000:]}")
    try:
        return [_page_view(raw) for raw in json.loads(done.stdout)["results"]]
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise GateError(f"the browser report is unreadable: {exc!r}") from exc


def _open_pages(probe: Probe, request: ProbeRequest) -> list[PageView]:
    """Run ``probe`` and require one report for each page in each view."""
    reports = list(probe(request))
    expected = Counter((page, view.id) for page in request.pages for view in request.views)
    if Counter((report.page, report.view) for report in reports) != expected:
        raise GateError("the browser did not report every page in every view exactly once")
    return reports


def _site_origin(root: Path) -> str:
    """Return the public address of the site, from ``_quarto.yml``."""
    try:
        config = yaml.safe_load((root / "_quarto.yml").read_text(encoding="utf-8"))
        parts = urlsplit(config["website"]["site-url"])
        if parts.scheme in ("http", "https") and parts.hostname:
            return f"{parts.scheme}://{parts.netloc}"
    except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as exc:
        raise GateError(f"_quarto.yml has no usable website.site-url: {exc!r}") from exc
    raise GateError("_quarto.yml website.site-url must be a full web address")


def _unbuilt_pages(root: Path, site: Path) -> list[str]:
    """Return the pages that the render list covers but the build does not contain."""
    sources = (page.relative_to(root) for page in published_pages(root))
    # Quarto never renders anything below a "_" folder.
    pages = (source for source in sources if not any(p.startswith("_") for p in source.parts))
    built = (page.with_suffix(".html").as_posix() for page in pages)
    return [page for page in built if not (site / page).is_file()]


def _is_gated(path: str, recorded: frozenset[str]) -> bool:
    """Return True if a built file needs a record wherever it is used."""
    in_showcase = any(path.startswith(f"{folder}/") for folder in SHOWCASE_DIRS)
    return in_showcase or path in recorded or _VIDEO_NAME.search(path) is not None


def published_files(site: Path, recorded: frozenset[str]) -> set[str]:
    """Return every gated file in the build, whether or not a page uses it."""
    paths = (item.relative_to(site).as_posix() for item in site.rglob("*") if item.is_file())
    return {path for path in paths if _is_gated(path, recorded)}


def _built_file(site: Path, origin: str, url: str) -> str | None:
    """Return the site-relative path of the built file at ``url``, else ``None``."""
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or parts.netloc != urlsplit(origin).netloc:
            return None
        target = (site / unquote(parts.path).lstrip("/")).resolve()
        if not target.is_relative_to(site) or not target.is_file():
            return None
    except (OSError, ValueError):
        return None
    return target.relative_to(site).as_posix()


def _names_video(url: str) -> bool:
    """Return True if ``url`` holds or names a video, however often it is encoded."""
    if url.startswith("data:video"):
        return True
    path = re.split(r"[?#]", url, maxsplit=1)[0]
    while (decoded := unquote(path)) != path:
        path = decoded
    return _VIDEO_NAME.search(path) is not None


def _used_files(
    site: Path, origin: str, report: PageView, recorded: frozenset[str]
) -> tuple[set[str], list[str]]:
    """Return the gated files a page uses, and references that cannot be checked."""
    used: set[str] = set()
    problems = []
    for reference in report.references:
        path = _built_file(site, origin, reference.url)
        is_media = reference.kind == "media"
        if path is None:
            if is_media or (reference.kind == "link" and _names_video(reference.url)):
                url = reference.url[:200]
                problems.append(f"media {url} is not a built file, so it cannot be checked")
        elif is_media or _is_gated(path, recorded):
            used.add(path)
    return used, problems


def _label_problem(report: PageView, record: Record) -> str | None:
    """Return why a reader does not see the record's label, or ``None`` if they do."""
    sightings = report.sightings.get(record.id, ())
    if any(sighting.visible and not is_denied(sighting.before) for sighting in sightings):
        return None
    reasons = {"the page denies it" if s.visible else s.reason for s in sightings}
    why = "; ".join(sorted(reasons)) or "the text is not on the page"
    return f"the synthetic label of record {record.id} is not visible: {why}"


def _record_failures(site: Path, records: Sequence[Record], media: set[str]) -> list[str]:
    """Return gated files without exactly one record, and labels used twice."""
    covered = Counter(asset for record in records for asset in record.assets)
    labels = Counter(record.label for record in records if record.label)
    digests = {path: digest for record in records for path, digest in record.assets.items()}
    failures = [
        f"{path}: no publish record covers this asset" for path in sorted(media - covered.keys())
    ]
    failures += [
        f"{path}: the built file does not match its record"
        for path in sorted(media & covered.keys())
        if hashlib.sha256((site / path).read_bytes()).hexdigest() != digests[path]
    ]
    failures += [
        f"{path}: more than one record covers this asset"
        for path, count in sorted(covered.items())
        if count > 1
    ]
    failures += [
        f"label is shared by {count} records: {label}"
        for label, count in sorted(labels.items())
        if count > 1
    ]
    return failures


def check_site(root: Path, site: Path, today: date, probe: Probe) -> list[str]:
    """Return every reason the built ``site`` may not be published.

    Raises:
        GateError: if the site, its configuration or the browser cannot be used.
        OSError, ValueError, yaml.YAMLError: if the render list cannot be read.
    """
    root, site = root.resolve(), site.resolve()
    origin = _site_origin(root)
    records, failures = load_records(root, today)
    pages = tuple(sorted(p.relative_to(site).as_posix() for p in site.rglob("*.html")))
    if not pages:
        raise GateError(f"{site} contains no pages")
    failures += [f"{page}: this page was not built" for page in _unbuilt_pages(root, site)]

    recorded = frozenset(asset for record in records for asset in record.assets)
    media = published_files(site, recorded)
    synthetic = [record for record in records if record.label]
    labels = {record.id: record.label for record in synthetic if record.label}
    reports = _open_pages(probe, ProbeRequest(site, origin, pages, SCAN_VIEWS, labels))
    needed: dict[str, set[str]] = {}

    def _note(report: PageView) -> None:
        used, problems = _used_files(site, origin, report, recorded)
        media.update(used)
        needed.setdefault(report.page, set()).update(
            record.id for record in synthetic if used & record.assets.keys()
        )
        failures.extend(
            f"{report.page} [{report.view}]: {problem}" for problem in (*report.problems, *problems)
        )

    for report in reports:
        _note(report)
    labelled = tuple(page for page in pages if needed[page])
    if labelled:
        dark = _open_pages(probe, ProbeRequest(site, origin, labelled, DARK_VIEWS, labels))
        for report in dark:
            _note(report)
        reports += dark
    for report in reports:
        for record in synthetic:
            if record.id in needed[report.page] and (problem := _label_problem(report, record)):
                failures.append(f"{report.page} [{report.view}]: {problem}")
    return failures + _record_failures(site, records, media)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the gate, log every problem and return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument("--site", type=Path, help="built site (default: _site below the root)")
    args = parser.parse_args(argv)
    site = args.site or args.root / "_site"
    try:
        failures = check_site(args.root, site, datetime.now(UTC).date(), browser_probe)
    except (GateError, OSError, ValueError, yaml.YAMLError) as exc:
        logger.error("showcase publish gate could not run: %s", exc)
        return 1
    for line in failures:
        logger.error("showcase publish gate: %s", line)
    if failures:
        logger.error("Do not publish. Fix the pages, or the records in %s, first.", RECORDS_DIR)
        return 1
    logger.info("Every published showcase asset is cleared and labelled.")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    raise SystemExit(main())
