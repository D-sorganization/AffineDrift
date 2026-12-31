"""Hard-capped (n=20) shadow-restore parity canary for Quarto E2E caches (#6408)."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os
import posixpath
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import requests
import yaml

from scripts.prune_internal_docs_from_deploy import _is_internal_route
from scripts.public_site_manifest import _html_paths, _page_record

logger = logging.getLogger(__name__)
CANARY_CAP, CANARY_ARTIFACT_NAME = 20, "quarto-shadow-parity-canary"
MAIN_BRANCH_REF, MAX_NESTING_DEPTH = "refs/heads/main", 32
_TIMING_REL_TOL, _TIMING_ABS_TOL = 1e-6, 1e-3
_DRIFT_SAMPLE_CAP = 20
PARITY_SCHEMA_VERSION = "affinedrift/quarto-shadow-parity/v1"
ALLOWED_CANARY_EVENTS = frozenset({"pull_request", "merge_group"})
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_SITEMAP_LASTMOD_RE = re.compile(rb"<lastmod>.*?</lastmod>", re.DOTALL)
_LISTING_MTIME_RE = re.compile(rb'data-listing-file-modified-sort="[^"]*"')
_TAG_RE = re.compile(rb"""<(?:[^>"']|"[^"]*"|'[^']*')*>""")
_ATTR_RE = re.compile(rb"""([^\s=/>]+)(?:\s*=\s*("[^"]*"|'[^']*'|[^\s>]*))?""")
_FetchFn = Callable[[str, Mapping[str, str]], bytes]


def validate_canary_int(
    value: object, name: str, *, min_value: int = 0, max_value: int | None = CANARY_CAP
) -> int:
    """Validate a strict int (rejecting bool) within ``[min_value, max_value]``."""
    for label, bound in (("min_value", min_value), ("max_value", max_value)):
        if bound is not None and (isinstance(bound, bool) or not isinstance(bound, int)):
            raise ValueError(f"{label} must be an int, got {bound!r}")
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an int, got {value!r}")
    if value < min_value or (max_value is not None and value > max_value):
        raise ValueError(f"{name} must be in [{min_value}, {max_value}], got {value!r}")
    return value


def _to_finite_float(value: object, name: str, *, allow_negative: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    try:
        num = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} overflows float: {value!r}") from exc
    if not math.isfinite(num) or (not allow_negative and num < 0.0):
        raise ValueError(f"{name} out of finite range: {value!r}")
    return num


def validate_timing_seconds(value: object, name: str) -> float:
    """Validate a finite non-negative duration in seconds (rejecting bool/NaN/inf)."""
    return _to_finite_float(value, name)


def is_main_cache_save_ref(ref: object) -> bool:
    """Return ``True`` iff ``ref`` is ``refs/heads/main``."""
    return isinstance(ref, str) and ref == MAIN_BRANCH_REF


def require_main_cache_save_ref(ref: object) -> str:
    """Raise ``ValueError`` unless ``ref`` is ``refs/heads/main``."""
    if not is_main_cache_save_ref(ref):
        raise ValueError(f"Cache save forbidden for non-main ref: {ref!r}")
    return MAIN_BRANCH_REF


def validate_nesting_depth(value: object, *, max_depth: int = MAX_NESTING_DEPTH) -> None:
    """Fail closed on cyclic structures or nesting depth exceeding ``max_depth``."""
    limit = validate_canary_int(max_depth, "max_depth", min_value=1, max_value=MAX_NESTING_DEPTH)
    visiting: set[int] = set()
    heights: dict[int, int] = {}
    stack: list[tuple[object, int, bool]] = [(value, 0, False)]
    while stack:
        node, depth, exiting = stack.pop()
        if not isinstance(node, (dict, list, tuple)):
            continue
        node_id = id(node)
        children = node.values() if isinstance(node, dict) else node
        if exiting:
            visiting.remove(node_id)
            max_child_height = 0
            for child in children:
                if isinstance(child, (dict, list, tuple)):
                    max_child_height = max(max_child_height, heights[id(child)] + 1)
            heights[node_id] = max_child_height
            if depth + max_child_height > limit:
                raise ValueError(f"Cyclic or over-deep payload (limit={limit})")
            continue
        if node_id in heights:
            if depth + heights[node_id] > limit:
                raise ValueError(f"Cyclic or over-deep payload (limit={limit})")
            continue
        if node_id in visiting or depth > limit:
            raise ValueError(f"Cyclic or over-deep payload (limit={limit})")
        visiting.add(node_id)
        stack.append((node, depth, True))
        for child in children:
            if isinstance(child, (dict, list, tuple)):
                stack.append((child, depth + 1, False))


def load_bounded_yaml(raw: str, *, max_depth: int = MAX_NESTING_DEPTH) -> object:
    """Parse YAML safely and fail closed on cyclic anchors or depth > ``max_depth``."""
    if not isinstance(raw, str):
        raise ValueError(f"YAML input must be str, got {type(raw).__name__}")
    try:
        parsed: object = yaml.safe_load(raw)
    except RecursionError as exc:
        raise ValueError("YAML nesting exceeded recursion limit") from exc
    validate_nesting_depth(parsed, max_depth=max_depth)
    return parsed


def _req_str(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


class CanaryDecision(NamedTuple):
    should_run: bool
    completed_runs: int
    cap: int
    remaining: int
    run_index: int
    reason: str


@dataclass(frozen=True)
class TimingMetrics:
    restore_seconds: float
    incremental_seconds: float
    clean_render_seconds: float

    def __post_init__(self) -> None:
        for name in ("restore_seconds", "incremental_seconds", "clean_render_seconds"):
            object.__setattr__(self, name, validate_timing_seconds(getattr(self, name), name))

    def to_dict(self) -> dict[str, float]:
        restore = round(self.restore_seconds, 3)
        incremental = round(self.incremental_seconds, 3)
        clean = round(self.clean_render_seconds, 3)
        restored = round(restore + incremental, 3)
        return {
            "restore_seconds": restore,
            "incremental_seconds": incremental,
            "restored_total_seconds": restored,
            "clean_render_seconds": clean,
            "net_wall_drop_seconds": round(clean - restored, 3),
        }


class ParityDiff(NamedTuple):
    clean_file_count: int
    candidate_file_count: int
    missing_in_candidate: tuple[str, ...]
    extra_in_candidate: tuple[str, ...]
    byte_mismatches: tuple[str, ...]
    manifest_parity: bool
    manifest_diff_summary: str

    @property
    def is_exact_parity(self) -> bool:
        diffs = (self.missing_in_candidate, self.extra_in_candidate, self.byte_mismatches)
        return self.manifest_parity and not any(diffs)


def decide_canary_run(
    event_name: str, restored_hit: bool, completed_runs: int, *, cap: int = CANARY_CAP
) -> CanaryDecision:
    """Decide whether a CI run executes a shadow-restore parity check (hard-capped at 20)."""
    event = _req_str(event_name, "event_name")
    if not isinstance(restored_hit, bool):
        raise ValueError(f"restored_hit must be a bool, got {restored_hit!r}")
    done = validate_canary_int(completed_runs, "completed_runs", max_value=None)
    limit = validate_canary_int(cap, "cap", min_value=1, max_value=CANARY_CAP)
    rem = max(0, limit - done)
    if event not in ALLOWED_CANARY_EVENTS:
        return CanaryDecision(False, done, limit, rem, 0, "event_not_eligible")
    if not restored_hit:
        return CanaryDecision(False, done, limit, rem, 0, "no_cache_restore")
    if done >= limit:
        return CanaryDecision(False, done, limit, 0, 0, "canary_cap_reached")
    return CanaryDecision(True, done, limit, rem, done + 1, "eligible")


def query_completed_canary_runs(
    repo: str, *, token: str | None = None, fetch: _FetchFn | None = None
) -> int | None:
    """Count completed canary artifacts on GitHub Actions; return ``None`` on error."""
    slug = _req_str(repo, "repo")
    if not _REPO_RE.fullmatch(slug):
        raise ValueError(f"repo must match owner/name, got {repo!r}")
    hdrs = {"Accept": "application/vnd.github+json", "User-Agent": "affinedrift-shadow-parity"}
    if token:
        hdrs["Authorization"] = f"Bearer {token.strip()}"
    url = f"https://api.github.com/repos/{slug}/actions/artifacts?name={CANARY_ARTIFACT_NAME}&per_page=1"
    try:
        raw = (
            fetch(url, hdrs)
            if fetch is not None
            else bytes(requests.get(url, headers=hdrs, timeout=15).content)
        )
        data = json.loads(raw.decode("utf-8"))
        raw_total = data.get("total_count") if isinstance(data, dict) else None
        return validate_canary_int(raw_total, "total_count", max_value=None)
    except (OSError, ValueError, requests.RequestException):
        logger.warning("Unable to query GitHub Actions artifact count for %s", slug)
        return None


def _sort_tag_attrs(tag: bytes) -> bytes:
    """Return one start tag with attributes sorted by name; leave unparseable tags unchanged."""
    if tag.startswith((b"</", b"<!", b"<?")):
        return tag
    inner = tag[1:-1]
    self_closing = inner.rstrip().endswith(b"/")
    if self_closing:
        inner = inner.rstrip()[:-1]
    parts = inner.split(None, 1)
    if len(parts) != 2 or not re.fullmatch(rb"[A-Za-z][A-Za-z0-9-]*", parts[0]):
        return tag
    name, rest = parts
    attrs: list[tuple[bytes, bytes]] = []
    pos = 0
    while pos < len(rest):
        if rest[pos:].strip() != rest[pos:]:
            pos += len(rest[pos:]) - len(rest[pos:].lstrip())
            if pos >= len(rest):
                break
        match = _ATTR_RE.match(rest, pos)
        if match is None:
            return tag
        attrs.append((match.group(1), match.group(0)))
        pos = match.end()
    if pos != len(rest) or len(attrs) < 2:
        return tag
    attrs.sort(key=lambda item: item[0])
    rebuilt = b"<" + name + b" " + b" ".join(raw for _n, raw in attrs)
    return rebuilt + (b" />" if self_closing else b">")


def _object_without_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def _listing_records(data: bytes) -> list[tuple[str, list[str]]] | None:
    """Accept the whole index only if every record matches Quarto's exact schema."""
    try:
        records = json.loads(data.decode("utf-8"), object_pairs_hook=_object_without_duplicate_keys)
    except (ValueError, RecursionError):
        return None
    if not isinstance(records, list):
        return None
    parsed: list[tuple[str, list[str]]] = []
    for record in records:
        if not isinstance(record, dict) or record.keys() != {"listing", "items"}:
            return None
        listing, items = record["listing"], record["items"]
        if not isinstance(listing, str) or not isinstance(items, list):
            return None
        if not all(isinstance(item, str) for item in items):
            return None
        parsed.append((listing, items))
    return parsed


def _normalize_listings_json(data: bytes) -> bytes:
    """Normalize record and item order only for a recognized Quarto index."""
    records = _listing_records(data)
    if records is None:
        return data
    normalized = [{"listing": listing, "items": sorted(items)} for listing, items in records]
    normalized.sort(key=lambda entry: json.dumps(entry, sort_keys=True, separators=(",", ":")))
    return json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _listing_pairs(data: bytes) -> tuple[int, Counter[tuple[str, str]]] | None:
    """Return record count and ``(listing, item)`` multiset, or None for unfamiliar shapes."""
    records = _listing_records(data)
    if records is None:
        return None
    return len(records), Counter((listing, item) for listing, items in records for item in items)


class ListingsNormalizationError(ValueError):
    """Fail-closed listings.json normalization error carrying a stable ``code``."""

    def __init__(self, message: str, *, code: str) -> None:
        super().__init__(message)
        self.code = code


_VOLATILE_LISTING_KEYS = frozenset(
    "file-modified file_modified mtime last-modified lastmod render-timestamp "
    "render_timestamp generated-at generated_at build-time build_time "
    "cache-timestamp cache_timestamp".split()
)
_LISTING_PATH_KEYS = frozenset({"listing", "path", "href", "url"})


def _reject_json_constant(value: str) -> object:
    raise ListingsNormalizationError(
        f"non-finite JSON constant: {value!r}", code="NON_FINITE_NUMBER"
    )


def _parse_finite_float(text: str) -> float:
    num = float(text)
    if not math.isfinite(num):
        raise ListingsNormalizationError(
            f"non-finite JSON number: {text!r}", code="NON_FINITE_NUMBER"
        )
    return num


def _normalize_listing_path(value: str) -> str:
    """Canonicalize one path string to site-relative POSIX form; reject traversal."""
    if "\x00" in value:
        raise ListingsNormalizationError("path contains NUL byte", code="PATH_TRAVERSAL")
    path = value.replace("\\", "/")
    if ".." in path.split("/"):
        raise ListingsNormalizationError(f"path traversal: {value!r}", code="PATH_TRAVERSAL")
    if "/_site/" in path:
        path = "/" + path.split("/_site/", 1)[1]
    had_leading_slash = path.startswith("/")
    normalized = posixpath.normpath(path.lstrip("/"))
    if had_leading_slash:
        return "/" if normalized == "." else f"/{normalized}"
    return normalized


def _clean_listing_value(value: object) -> object:
    """Strip volatile keys recursively and normalize path-like string values."""
    if isinstance(value, dict):
        cleaned: dict[str, object] = {}
        for key, item in value.items():
            if isinstance(key, str) and key.casefold() in _VOLATILE_LISTING_KEYS:
                continue
            if (
                isinstance(key, str)
                and key.casefold() in _LISTING_PATH_KEYS
                and isinstance(item, str)
            ):
                cleaned[key] = _normalize_listing_path(item)
            else:
                cleaned[key] = _clean_listing_value(item)
        return cleaned
    if isinstance(value, list):
        return [_clean_listing_value(item) for item in value]
    return value


def _canonical_listing_json(value: object) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def _normalize_listing_items(items: list[object]) -> list[object]:
    normalized: list[tuple[str, str, object]] = []
    for item in items:
        if isinstance(item, bool) or not isinstance(item, (str, dict)):
            raise ListingsNormalizationError(
                f"listing item must be str/object, got {item!r}", code="INVALID_TYPE"
            )
        if isinstance(item, str):
            if not item:
                raise ListingsNormalizationError("listing item path is empty", code="INVALID_TYPE")
            cleaned_item: object = _normalize_listing_path(item)
            sort_path = str(cleaned_item)
        else:
            cleaned_item = _clean_listing_value(item)
            sort_path = ""
            if isinstance(cleaned_item, dict):
                for key in ("path", "listing", "href", "url"):
                    candidate = cleaned_item.get(key)
                    if isinstance(candidate, str):
                        sort_path = candidate
                        break
        normalized.append((sort_path, _canonical_listing_json(cleaned_item), cleaned_item))
    normalized.sort(key=lambda entry: (entry[0], entry[1]))
    return [entry[2] for entry in normalized]


def normalize_listings_json(data: bytes) -> bytes:
    """Return canonical listings.json bytes: volatile keys stripped, order stable.

    Raises:
        ListingsNormalizationError: Fail-closed typed error (``.code``) on any
            non-bytes/non-UTF-8/malformed/non-finite/over-deep/invalid-schema input.
            Every non-volatile field is preserved verbatim.
    """
    if not isinstance(data, bytes):
        raise ListingsNormalizationError(
            f"listings payload must be bytes, got {type(data).__name__}", code="INVALID_TYPE"
        )
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ListingsNormalizationError(
            "listings payload is not valid UTF-8", code="INVALID_UTF8"
        ) from exc
    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_object_without_duplicate_keys,
            parse_constant=_reject_json_constant,
            parse_float=_parse_finite_float,
        )
    except ListingsNormalizationError:
        raise
    except RecursionError as exc:
        raise ListingsNormalizationError(
            "nesting exceeded parser recursion", code="NESTING_DEPTH_EXCEEDED"
        ) from exc
    except ValueError as exc:
        raise ListingsNormalizationError(
            f"malformed listings JSON: {exc}", code="MALFORMED_JSON"
        ) from exc
    try:
        validate_nesting_depth(parsed)
    except ValueError as exc:
        raise ListingsNormalizationError(
            f"listings payload too deeply nested: {exc}", code="NESTING_DEPTH_EXCEEDED"
        ) from exc
    if not isinstance(parsed, list):
        raise ListingsNormalizationError(
            f"listings root must be a list, got {type(parsed).__name__}", code="INVALID_SCHEMA"
        )
    entries: list[object] = []
    for entry in parsed:
        if not isinstance(entry, dict):
            raise ListingsNormalizationError(
                f"listing entry must be an object, got {entry!r}", code="INVALID_SCHEMA"
            )
        if "listing" not in entry or "items" not in entry:
            raise ListingsNormalizationError(
                "listing entry requires 'listing' and 'items'", code="MISSING_REQUIRED_FIELD"
            )
        listing, items = entry["listing"], entry["items"]
        if isinstance(listing, bool) or not isinstance(listing, str) or not listing:
            raise ListingsNormalizationError(
                f"listing must be a non-empty string path, got {listing!r}", code="INVALID_TYPE"
            )
        if isinstance(items, bool) or not isinstance(items, list):
            raise ListingsNormalizationError(
                f"items must be a list, got {items!r}", code="INVALID_TYPE"
            )
        cleaned = _clean_listing_value(entry)
        if not isinstance(cleaned, dict):  # pragma: no cover - _clean preserves dict type
            raise ListingsNormalizationError(
                "listing entry is not an object", code="INVALID_SCHEMA"
            )
        cleaned["listing"] = _normalize_listing_path(listing)
        cleaned["items"] = _normalize_listing_items(items)
        entries.append(cleaned)
    entries.sort(
        key=lambda entry: (
            entry["listing"] if isinstance(entry, dict) else "",
            _canonical_listing_json(entry),
        )
    )
    try:
        return _canonical_listing_json(entries).encode("utf-8")
    except ValueError as exc:
        raise ListingsNormalizationError(
            f"not canonically serializable: {exc}", code="NON_FINITE_NUMBER"
        ) from exc


def _needs_strict_listings_normalization(data: bytes) -> bool:
    """True iff payload carries volatile keys or ephemeral path forms (#6416)."""
    try:
        parsed = json.loads(data.decode("utf-8"), object_pairs_hook=_object_without_duplicate_keys)
    except (ValueError, RecursionError):
        return False
    stack: list[object] = [parsed]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            for key, item in node.items():
                if isinstance(key, str) and key.casefold() in _VOLATILE_LISTING_KEYS:
                    return True
                if (
                    isinstance(key, str)
                    and key.casefold() in _LISTING_PATH_KEYS
                    and isinstance(item, str)
                    and ("\\" in item or "/_site/" in item.replace("\\", "/"))
                ):
                    return True
                stack.append(item)
        elif isinstance(node, list):
            stack.extend(node)
            for item in node:
                if isinstance(item, str) and ("\\" in item or "/_site/" in item.replace("\\", "/")):
                    return True
    return False


def _hashable_listings_bytes(rel_posix: str, data: bytes) -> bytes:
    """Strict normalization when volatile/ephemeral, else legacy #6422 behavior.

    Unfamiliar shapes stay byte-sensitive (fail closed as a parity mismatch);
    strict errors on volatile-bearing payloads also fall back to raw bytes so
    ``compare_site_trees`` reports a mismatch instead of crashing.
    """
    if _needs_strict_listings_normalization(data):
        try:
            return normalize_listings_json(data)
        except ListingsNormalizationError as exc:
            logger.warning("listings.json normalization failed (%s): %s", exc.code, exc)
            return data
    if rel_posix == "listings.json":
        return _normalize_listings_json(data)
    return data


def describe_listings_drift(clean: bytes, candidate: bytes) -> dict[str, object]:
    """Summarize how two ``listings.json`` payloads differ, as bounded report evidence."""
    if not isinstance(clean, bytes) or not isinstance(candidate, bytes):
        raise ValueError("listings payloads must be bytes")
    left, right = _listing_pairs(clean), _listing_pairs(candidate)
    if left is None or right is None:
        return {"comparable": False}
    missing, extra = left[1] - right[1], right[1] - left[1]
    return {
        "comparable": True,
        "clean_records": left[0],
        "candidate_records": right[0],
        "missing_count": sum(missing.values()),
        "extra_count": sum(extra.values()),
        "missing_in_candidate": sorted(missing)[:_DRIFT_SAMPLE_CAP],
        "extra_in_candidate": sorted(extra)[:_DRIFT_SAMPLE_CAP],
    }


def _normalized_hash(rel: str, data: bytes) -> str:
    """Hash bytes, normalizing only render-volatile values (mtime, attribute order)."""
    rel_posix = rel.replace("\\", "/") if isinstance(rel, str) else rel
    if rel_posix == "sitemap.xml":
        data = _SITEMAP_LASTMOD_RE.sub(b"<lastmod></lastmod>", data)
    elif rel_posix == "listings.json" or (
        isinstance(rel_posix, str) and rel_posix.endswith("/listings.json")
    ):
        data = _hashable_listings_bytes(rel_posix, data)
    elif isinstance(rel_posix, str) and rel_posix.endswith(".html"):
        data = _LISTING_MTIME_RE.sub(b'data-listing-file-modified-sort=""', data)
        data = _TAG_RE.sub(lambda m: _sort_tag_attrs(m.group(0)), data)
    return hashlib.sha256(data).hexdigest()


def hash_site_tree(site_dir: Path) -> dict[str, str]:
    """Return sorted ``{posix_relative_path: sha256}``; ``sitemap.xml`` lastmod normalized."""
    if not isinstance(site_dir, Path) or not site_dir.is_dir():
        raise ValueError(f"site_dir must be an existing directory: {site_dir!r}")
    hashes = {
        (rel := p.relative_to(site_dir).as_posix()): _normalized_hash(rel, p.read_bytes())
        for p in sorted(site_dir.rglob("*"))
        if p.is_file() and not p.is_symlink()
    }
    if not hashes:
        raise ValueError(f"site_dir contains no files: {site_dir}")
    return hashes


def _compare_manifests(clean_dir: Path, cand_dir: Path, src: Path | None) -> tuple[bool, str]:
    if src is None:
        return True, "manifest_check_not_requested"
    if not isinstance(src, Path) or not src.is_dir():
        raise ValueError(f"source_root must be an existing directory: {src!r}")
    try:
        rows = [
            sorted(
                [
                    _page_record(p, d, src)
                    for p in _html_paths(d, src)
                    if not _is_internal_route(p.as_posix())
                ],
                key=lambda r: (r["route"] != "/", r["route"].casefold()),
            )
            for d in (clean_dir, cand_dir)
        ]
    except ValueError as exc:
        return False, f"manifest_build_error: {exc}"
    if rows[0] == rows[1]:
        return True, f"exact_match ({len(rows[0])} public routes)"
    cm, km = {r["route"]: r for r in rows[0]}, {r["route"]: r for r in rows[1]}
    diff = sorted(r for r in set(cm) | set(km) if cm.get(r) != km.get(r))
    return False, f"{len(diff)} divergent route(s): {', '.join(diff[:5])}"


def compare_site_trees(
    clean_dir: Path, candidate_dir: Path, *, source_root: Path | None = None
) -> ParityDiff:
    """Compare authoritative clean render bytes and public manifest against candidate render."""
    ch, kh = hash_site_tree(clean_dir), hash_site_tree(candidate_dir)
    ck, kk = set(ch), set(kh)
    mismatches = tuple(sorted(p for p in ck & kk if ch[p] != kh[p]))
    m_ok, summary = _compare_manifests(clean_dir, candidate_dir, source_root)
    return ParityDiff(
        len(ch), len(kh), tuple(sorted(ck - kk)), tuple(sorted(kk - ck)), mismatches, m_ok, summary
    )


def _cmd_gate(args: argparse.Namespace) -> int:
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    done = (
        validate_canary_int(args.prior_runs, "prior_runs", max_value=None)
        if args.prior_runs is not None
        else query_completed_canary_runs(args.repo, token=tok)
    )
    dec = CanaryDecision(False, CANARY_CAP, CANARY_CAP, 0, 0, "api_unavailable_fail_closed")
    if done is not None:
        dec = decide_canary_run(args.event_name, bool(args.restored_hit), done, cap=args.cap)
    if args.github_output is not None:
        with args.github_output.open("a", encoding="utf-8") as h:
            for k, v in dec._asdict().items():
                h.write(f"{k}={str(v).lower() if isinstance(v, bool) else v}\n")
    return 0


def _verify_report_timing(timing: object) -> None:
    if not isinstance(timing, Mapping):
        raise ValueError("report.timing must be a mapping")
    keys = ("restore_seconds", "incremental_seconds", "clean_render_seconds")
    exp = TimingMetrics(*(validate_timing_seconds(timing.get(k), k) for k in keys)).to_dict()
    for key in ("restored_total_seconds", "net_wall_drop_seconds"):
        got = _to_finite_float(timing.get(key), f"timing.{key}", allow_negative=True)
        if not math.isclose(got, exp[key], rel_tol=_TIMING_REL_TOL, abs_tol=_TIMING_ABS_TOL):
            raise ValueError(f"Forged timing.{key}: {got!r} != {exp[key]!r}")


def _recompute_diff_parity(diff: object) -> bool:
    if not isinstance(diff, Mapping):
        raise ValueError("report.diff must be a mapping")
    counts = [
        validate_canary_int(diff.get(k), k, max_value=None)
        for k in ("clean_file_count", "candidate_file_count")
    ]
    if not isinstance(manifest_ok := diff.get("manifest_parity"), bool):
        raise ValueError(f"manifest_parity must be a bool, got {manifest_ok!r}")
    has_diffs = False
    for key in ("missing_in_candidate", "extra_in_candidate", "byte_mismatches"):
        items = diff.get(key)
        if not isinstance(items, (list, tuple)) or not all(isinstance(x, str) for x in items):
            raise ValueError(f"report.diff.{key} must be a sequence of strings")
        has_diffs = has_diffs or bool(items)
    return manifest_ok and counts[0] > 0 and counts[0] == counts[1] and not has_diffs


def verify_parity_report(report: Mapping[str, object]) -> bool:
    """Recompute parity and timing verdicts from raw evidence; fail closed on forgery."""
    if not isinstance(report, Mapping):
        raise ValueError("report must be a mapping")
    validate_nesting_depth(report)
    if report.get("schema_version") != PARITY_SCHEMA_VERSION:
        raise ValueError(f"Unsupported schema_version: {report.get('schema_version')!r}")
    if _req_str(report.get("event_name"), "event_name") not in ALLOWED_CANARY_EVENTS:
        raise ValueError(f"Ineligible event_name: {report.get('event_name')!r}")
    validate_canary_int(report.get("run_index"), "run_index", min_value=1, max_value=CANARY_CAP)
    if validate_canary_int(report.get("canary_cap"), "canary_cap", min_value=1) != CANARY_CAP:
        raise ValueError(f"canary_cap must equal {CANARY_CAP}")
    if not isinstance(claimed := report.get("parity_ok"), bool):
        raise ValueError(f"parity_ok must be a bool, got {claimed!r}")
    _verify_report_timing(report.get("timing"))
    if claimed != (recomputed := _recompute_diff_parity(report.get("diff"))):
        raise ValueError(f"Forged parity_ok: claimed {claimed}, recomputed {recomputed}")
    return recomputed


def _cmd_compare(args: argparse.Namespace) -> int:
    event_name = _req_str(args.event_name, "event_name")
    render_mode = _req_str(args.render_mode, "render_mode")
    run_index = validate_canary_int(args.run_index, "run_index", min_value=1, max_value=CANARY_CAP)
    timing = TimingMetrics(
        args.restore_seconds, args.incremental_seconds, args.clean_render_seconds
    ).to_dict()
    diff = compare_site_trees(args.clean_dir, args.candidate_dir, source_root=args.source_root)
    evidence = diff._asdict()
    if "listings.json" in diff.byte_mismatches:
        evidence["listings_drift"] = describe_listings_drift(
            (args.clean_dir / "listings.json").read_bytes(),
            (args.candidate_dir / "listings.json").read_bytes(),
        )
        logger.warning("listings.json drift: %s", json.dumps(evidence["listings_drift"]))
    if args.report_out is not None:
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": PARITY_SCHEMA_VERSION,
            "event_name": event_name,
            "render_mode": render_mode,
            "run_index": run_index,
            "canary_cap": CANARY_CAP,
            "parity_ok": diff.is_exact_parity,
            "diff": evidence,
            "timing": timing,
        }
        args.report_out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", "utf-8")
    return 0 if diff.is_exact_parity else 1


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for shadow-restore parity gating and comparison."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    p = argparse.ArgumentParser(description="Hard-capped Quarto shadow-restore parity canary.")
    sub = p.add_subparsers(dest="command", required=True)
    g = sub.add_parser("gate", help="Evaluate n=20 canary eligibility.")
    g.add_argument("--event-name", required=True)
    g.add_argument("--restored-hit", action="store_true")
    g.add_argument("--repo", default="D-sorganization/AffineDrift")
    g.add_argument("--prior-runs", type=int)
    g.add_argument("--cap", type=int, default=CANARY_CAP)
    g.add_argument("--github-output", type=Path)
    c = sub.add_parser("compare", help="Verify exact byte and manifest parity.")
    for f, req in (("--clean-dir", True), ("--candidate-dir", True)):
        c.add_argument(f, type=Path, required=req)
    for f, req in (("--source-root", False), ("--report-out", False)):
        c.add_argument(f, type=Path, required=req)
    for f in ("--restore-seconds", "--incremental-seconds", "--clean-render-seconds"):
        c.add_argument(f, type=float, default=0.0)
    for f, dflt in (("--event-name", "pull_request"), ("--render-mode", "reuse")):
        c.add_argument(f, default=dflt)
    c.add_argument("--run-index", type=int, default=1)
    args = p.parse_args(argv)
    try:
        return _cmd_gate(args) if args.command == "gate" else _cmd_compare(args)
    except ValueError as exc:
        logger.error("Shadow parity contract violation: %s", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
