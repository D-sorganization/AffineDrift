"""Failing-first offline TDD & DbC tests for AffineDrift#6416 listings.json normalization."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from scripts.quarto_shadow_parity import (
    ListingsNormalizationError,
    _normalized_hash,
    compare_site_trees,
    normalize_listings_json,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "quarto_shadow_parity.py"


def _write_site(site_dir: Path, listings_bytes: bytes, *, rel: str = "listings.json") -> Path:
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / "index.html").write_text("<html><body>ok</body></html>", encoding="utf-8")
    target = site_dir / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(listings_bytes)
    return target


def test_volatile_metadata_and_ordering_invariance(tmp_path: Path) -> None:
    clean_payload = [
        {
            "listing": "/blog/index.html",
            "file-modified": 1735500001,
            "render-timestamp": "2026-12-29T01:00:00Z",
            "items": ["/blog/b.html", "/blog/a.html"],
        },
        {
            "listing": "/index.html",
            "mtime": 1735500002,
            "items": ["/posts/p2.html", "/posts/p1.html"],
        },
    ]
    cand_payload = [
        {
            "items": ["/posts/p1.html", "/posts/p2.html"],
            "listing": "/index.html",
            "mtime": 1735599999,
            "build-time": "2026-12-29T09:15:00Z",
        },
        {
            "items": ["/blog/a.html", "/blog/b.html"],
            "listing": "/blog/index.html",
            "file-modified": 1735599998,
            "cache-timestamp": "2026-12-29T09:15:01Z",
        },
    ]
    clean_bytes = json.dumps(clean_payload, indent=2).encode("utf-8")
    cand_bytes = json.dumps(cand_payload).encode("utf-8")

    assert normalize_listings_json(clean_bytes) == normalize_listings_json(cand_bytes)
    assert _normalized_hash("listings.json", clean_bytes) == _normalized_hash(
        "listings.json", cand_bytes
    )
    assert _normalized_hash("sub/listings.json", clean_bytes) == _normalized_hash(
        "sub/listings.json", cand_bytes
    )

    _write_site(tmp_path / "clean", clean_bytes)
    _write_site(tmp_path / "cand", cand_bytes)
    diff = compare_site_trees(tmp_path / "clean", tmp_path / "cand")
    assert diff.byte_mismatches == ()


@pytest.mark.parametrize(
    ("case_name", "mutated"),
    [
        ("item_added", [{"listing": "/index.html", "items": ["/a.html", "/b.html", "/c.html"]}]),
        ("item_removed", [{"listing": "/index.html", "items": ["/a.html"]}]),
        ("item_renamed", [{"listing": "/index.html", "items": ["/a.html", "/b-renamed.html"]}]),
        ("item_moved", [{"listing": "/index.html", "items": ["/a.html", "/archive/b.html"]}]),
        (
            "item_retitled",
            [{"listing": "/index.html", "items": [{"path": "/a.html", "title": "Updated Title"}]}],
        ),
    ],
)
def test_real_content_drift_still_fails_parity(
    tmp_path: Path, case_name: str, mutated: object
) -> None:
    base: list[object] = [{"listing": "/index.html", "items": ["/a.html", "/b.html"]}]
    if case_name == "item_retitled":
        base = [
            {"listing": "/index.html", "items": [{"path": "/a.html", "title": "Original Title"}]}
        ]

    _write_site(tmp_path / "clean", json.dumps(base).encode("utf-8"))
    _write_site(tmp_path / "cand", json.dumps(mutated).encode("utf-8"))
    diff = compare_site_trees(tmp_path / "clean", tmp_path / "cand")
    assert "listings.json" in diff.byte_mismatches


def test_cross_platform_separators_and_temp_prefix_normalization() -> None:
    posix_doc = [{"listing": "/articles/index.html", "items": ["/articles/a.html"]}]
    win_doc = [
        {
            "listing": r"C:\runner\temp\shadow-parity-candidate\_site\articles\index.html",
            "items": [r"\articles\a.html"],
        }
    ]
    assert normalize_listings_json(
        json.dumps(posix_doc).encode("utf-8")
    ) == normalize_listings_json(json.dumps(win_doc).encode("utf-8"))


def test_idempotent_double_normalization_and_zero_disk_mutation(tmp_path: Path) -> None:
    raw = b'[\n  {"items": ["/b.html", "/a.html"], "listing": "/index.html", "mtime": 42}\n]\n'
    once = normalize_listings_json(raw)
    twice = normalize_listings_json(once)
    assert once == twice

    clean_file = _write_site(tmp_path / "clean", raw)
    cand_file = _write_site(tmp_path / "cand", raw)
    before_clean = clean_file.read_bytes()
    before_cand = cand_file.read_bytes()

    diff = compare_site_trees(tmp_path / "clean", tmp_path / "cand")
    assert diff.byte_mismatches == ()
    assert clean_file.read_bytes() == before_clean
    assert cand_file.read_bytes() == before_cand


@pytest.mark.parametrize(
    ("bad_bytes", "expected_code"),
    [
        (b"\xff\xfe\xfd", "INVALID_UTF8"),
        (b'[{"listing": "/index.html"', "MALFORMED_JSON"),
        (b'[{"listing": "/index.html", "items": [], "score": NaN}]', "NON_FINITE_NUMBER"),
        (b'{"listing": "/index.html", "items": []}', "INVALID_SCHEMA"),
        (b'[{"items": ["/a.html"]}]', "MISSING_REQUIRED_FIELD"),
        (b'[{"listing": "/index.html"}]', "MISSING_REQUIRED_FIELD"),
        (b'[{"listing": true, "items": []}]', "INVALID_TYPE"),
        (b'[{"listing": "/index.html", "items": [true]}]', "INVALID_TYPE"),
        (b'[{"listing": "/index.html", "items": ["../escape.html"]}]', "PATH_TRAVERSAL"),
        (b'[{"listing": "/index.html", "items": [], "score": 1e999}]', "NON_FINITE_NUMBER"),
        (b'[{"listing": "/index.html", "items": Infinity}]', "NON_FINITE_NUMBER"),
        (b'[{"listing": 42, "items": []}]', "INVALID_TYPE"),
        (b'[{"listing": "/index.html", "items": true}]', "INVALID_TYPE"),
        (b'[{"listing": "/index.html", "items": 42}]', "INVALID_TYPE"),
    ],
)
def test_invalid_payloads_fail_closed_with_typed_error_code(
    bad_bytes: bytes, expected_code: str
) -> None:
    with pytest.raises(ListingsNormalizationError) as exc_info:
        normalize_listings_json(bad_bytes)
    assert exc_info.value.code == expected_code


def test_deeply_nested_payload_refused_without_recursion_error() -> None:
    deep = (b'{"a":' * 120) + b"1" + (b"}" * 120)
    payload = b'[{"listing":"/index.html","items":[' + deep + b"]}]"
    with pytest.raises(ListingsNormalizationError) as exc_info:
        normalize_listings_json(payload)
    assert exc_info.value.code == "NESTING_DEPTH_EXCEEDED"


@pytest.mark.parametrize(
    ("rel", "base", "variant"),
    [
        (
            "listings.json",
            [
                {"listing": "/a.html", "items": ["/z.html"]},
                {"listing": "/b.html", "items": ["/c.html"]},
            ],
            [
                {"listing": "/a.html", "items": [r"\z.html"]},
                {"listing": "/b.html", "items": ["/c.html"], "mtime": 99},
            ],
        ),
        (
            "listings.json",
            [{"listing": "/index.html", "items": ["/café.html"]}],
            [{"listing": "/index.html", "items": ["/café.html"], "mtime": 99}],
        ),
        (
            "sub/listings.json",
            [{"listing": "/index.html", "items": ["/a.html", "/b.html"]}],
            [{"listing": "/index.html", "items": [r"\_site\a.html", "/b.html"]}],
        ),
        (
            "sub/listings.json",
            [{"listing": "/index.html", "items": ["/a.html", "/b.html"]}],
            [{"listing": "/index.html", "items": ["/a.html", "/b.html"], "mtime": 1}],
        ),
    ],
)
def test_one_sided_volatile_hashes_equal_under_single_canonicalizer(
    rel: str, base: object, variant: object
) -> None:
    """Both sides must use one canonicalizer chosen by rel, not by payload content."""
    assert _normalized_hash(rel, json.dumps(base).encode("utf-8")) == _normalized_hash(
        rel, json.dumps(variant, ensure_ascii=False).encode("utf-8")
    )
    assert normalize_listings_json(json.dumps(variant, ensure_ascii=False).encode("utf-8")) == (
        normalize_listings_json(json.dumps(base).encode("utf-8"))
    )


@pytest.mark.parametrize(
    ("base_url", "drift_url"),
    [
        ("https://e.com/p", "https:/e.com/p"),
        ("/a/", "/a"),
        ("/a/./b", "/a//b"),
        ("/a/b", "/a/./b"),
    ],
)
def test_real_url_drift_not_masked_on_strict_path(base_url: str, drift_url: str) -> None:
    base = [{"listing": "/index.html", "items": [{"url": base_url, "mtime": 1}]}]
    drift = [{"listing": "/index.html", "items": [{"url": drift_url, "mtime": 2}]}]
    assert _normalized_hash("listings.json", json.dumps(base).encode("utf-8")) != _normalized_hash(
        "listings.json", json.dumps(drift).encode("utf-8")
    )
    assert normalize_listings_json(json.dumps(base).encode("utf-8")) != normalize_listings_json(
        json.dumps(drift).encode("utf-8")
    )


def test_script_ast_contains_no_bare_assert_or_print() -> None:
    tree = ast.parse(SCRIPT_PATH.read_text(encoding="utf-8"))
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
    assert not [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
    ]
