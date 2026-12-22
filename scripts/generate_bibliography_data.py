#!/usr/bin/env python3
"""Generate bibliography data from markdown YAML blocks.

This script extracts bibliography entries from markdown files containing
YAML code blocks and generates JSON data for the website's bibliography
and citation features.

Usage:
    python generate_bibliography_data.py

Output:
    Creates bibliography.json with extracted citation data.
"""

import argparse
import json
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

# Direct script execution puts scripts/ on sys.path, not the repository root.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.tools.utils import setup_logging  # noqa: E402 -- import follows the sys.path fix-up above

logger = setup_logging(__name__)

PUBLISHED_BIBLIOGRAPHY = Path("data/bibliography.json")

ParityComparator = Callable[
    [Mapping[str, Mapping[str, Any]], Mapping[str, Mapping[str, Any]]], list[str]
]

# The fields that say which work a record cites, as opposed to how the site groups it.
CITATION_FIELDS = (
    "title",
    "year",
    "type",
    "venue",
    "volume",
    "number",
    "pages",
    "edition",
    "doi",
    "url",
    "eprint",
    "archive_prefix",
    "note",
)


def extract_yaml_from_markdown(file_path: Path) -> list[dict[str, Any]]:
    """Extracts YAML content from a markdown file's code block."""
    try:
        content = file_path.read_text(encoding="utf-8")
        # Look for ```yaml ... ``` blocks
        # We assume the largest yaml block or the one explicitly under Bibliography is what we want.
        # But simply finding all yaml blocks and trying to parse them as list of dicts with 'id' is safer.

        matches = re.findall(r"```yaml\n(.*?)\n```", content, re.DOTALL)

        extracted_items: list[dict[str, Any]] = []
        for match in matches:
            try:
                data = yaml.safe_load(match)
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and "id" in item:
                            extracted_items.append(item)
            except yaml.YAMLError as e:
                logger.warning("YAML parse error in %s: %s", file_path, e)
                continue

        return extracted_items
    except (OSError, UnicodeDecodeError) as e:
        logger.error("Error extracting YAML from %s: %s", file_path, e)
        return []


def normalize_item(item: dict[str, Any]) -> dict[str, Any]:
    """Normalizes keys to match what the frontend expects."""
    if "scholar_link" in item and "scholar_url" not in item:
        item["scholar_url"] = item["scholar_link"]
        del item["scholar_link"]

    # Ensure arrays
    if "authors" in item and isinstance(item["authors"], str):
        item["authors"] = [item["authors"]]
    if "concepts" in item and isinstance(item["concepts"], str):
        item["concepts"] = [item["concepts"]]

    return item


def _load_base_bibliography(all_refs: dict[str, dict[str, Any]]) -> None:
    """Load base bibliography.yaml into all_refs."""
    base_bib_path = Path("data/bibliography.yaml")
    if not base_bib_path.exists():
        return
    try:
        with open(base_bib_path, encoding="utf-8") as f:
            base_data = yaml.safe_load(f)
            if base_data:
                for item in base_data:
                    if "id" in item:
                        all_refs[item["id"]] = normalize_item(item)
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        logger.error("Error loading base bibliography: %s", e)


def _load_article_bibliographies(all_refs: dict[str, dict[str, Any]]) -> None:
    """Load bibliographies from articles/ directory."""
    articles_dir = Path("articles")
    if not articles_dir.exists():
        return
    for md_file in articles_dir.glob("*-bibliography.md"):
        items = extract_yaml_from_markdown(md_file)
        for item in items:
            norm_item = normalize_item(item)
            if norm_item["id"] not in all_refs:
                all_refs[norm_item["id"]] = norm_item
            else:
                _merge_reference(all_refs[norm_item["id"]], norm_item)


def _merge_reference(existing: dict[str, Any], new: dict[str, Any]) -> None:
    """Merge missing fields from new into existing reference."""
    for k, v in new.items():
        if k not in existing or not existing[k]:
            existing[k] = v


def _process_reading_paths(output_dir: Path) -> None:
    """Process reading_paths.yaml into JSON."""
    paths_source = Path("data/reading_paths.yaml")
    paths_output = output_dir / "reading_paths.json"
    if not paths_source.exists():
        return
    try:
        with open(paths_source) as f:
            paths_data = yaml.safe_load(f)
        with open(paths_output, "w") as f:
            json.dump(paths_data, f, indent=2)
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        logger.error("Error processing reading paths: %s", e)


def build_references() -> dict[str, dict[str, Any]]:
    """Return every reference the bibliography sources declare, keyed by id."""
    all_refs: dict[str, dict[str, Any]] = {}
    _load_base_bibliography(all_refs)
    _load_article_bibliographies(all_refs)
    return all_refs


def author_parity_violations(
    generated: Mapping[str, Mapping[str, Any]],
    published: Mapping[str, Mapping[str, Any]],
) -> list[str]:
    """Return a message per published id whose author list the sources do not reproduce.

    Only ids both sides declare are compared: a record that exists on one side
    alone is a different divergence, and one this check does not judge.
    """
    violations: list[str] = []
    for entry_id in sorted(set(generated) & set(published)):
        published_authors = list(published[entry_id].get("authors") or [])
        source_authors = list(generated[entry_id].get("authors") or [])
        if published_authors != source_authors:
            violations.append(
                f"[{entry_id}] published={published_authors} sources={source_authors}"
            )
    return violations


def citation_parity_violations(
    generated: Mapping[str, Mapping[str, Any]],
    published: Mapping[str, Mapping[str, Any]],
) -> list[str]:
    """Return a message per citation field on which a shared record disagrees.

    A field only one side declares is a violation; an id only one side declares
    is not judged here, as in ``author_parity_violations``.
    """
    return [
        f"[{entry_id}] {field}: published={published[entry_id].get(field)!r} "
        f"sources={generated[entry_id].get(field)!r}"
        for entry_id in sorted(set(generated) & set(published))
        for field in CITATION_FIELDS
        if generated[entry_id].get(field) != published[entry_id].get(field)
    ]


def _check_parity(label: str, find_violations: ParityComparator, published_path: Path) -> int:
    """Log every violation between the sources and the published file; 0 when there are none."""
    try:
        entries = json.loads(published_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        logger.error("Error reading published bibliography %s: %s", published_path, e)
        return 1
    published = {entry["id"]: entry for entry in entries if "id" in entry}
    generated = build_references()
    shared_count = len(set(generated) & set(published))
    violations = find_violations(generated, published)
    if violations:
        logger.error(
            "%s parity check FAILED (%d violations, %d shared records):",
            label,
            len(violations),
            shared_count,
        )
        for violation in violations:
            logger.error("  %s", violation)
        return 1
    logger.info("%s parity check passed (%d shared records).", label, shared_count)
    return 0


def check_authors(published_path: Path = PUBLISHED_BIBLIOGRAPHY) -> int:
    """Report every published author list the sources would overwrite; 0 when they agree."""
    return _check_parity("Author", author_parity_violations, published_path)


def check_citations(published_path: Path = PUBLISHED_BIBLIOGRAPHY) -> int:
    """Report every published citation field the sources would change; 0 when they agree."""
    return _check_parity("Citation", citation_parity_violations, published_path)


def main(argv: Sequence[str] | None = None) -> int:
    """Generate JSON data for the interactive bibliography from YAML sources.
    Reads 'data/bibliography.yaml' and 'articles/*-bibliography.md',
    and converts them to JSON in '_site/data'.

    ``--check-authors`` skips generation and only compares the author lists the
    sources declare with the published ``data/bibliography.json``, so a hand
    edit of the output cannot silently diverge from the source.
    ``--check-citations`` does the same for ``CITATION_FIELDS``; given both
    flags, both checks run and either failure fails the command.
    """
    if argv is None:
        argv = sys.argv[1:]
    parser = argparse.ArgumentParser(description="Generate the interactive bibliography JSON.")
    parser.add_argument(
        "--check-authors",
        action="store_true",
        help="compare source author lists with data/bibliography.json instead of generating",
    )
    parser.add_argument(
        "--check-citations",
        action="store_true",
        help="compare source citation fields with data/bibliography.json instead of generating",
    )
    args = parser.parse_args(argv)
    checks = [
        check
        for requested, check in (
            (args.check_authors, check_authors),
            (args.check_citations, check_citations),
        )
        if requested
    ]
    if checks:
        return max([check() for check in checks])

    output_dir = Path("_site/data")
    output_dir.mkdir(parents=True, exist_ok=True)

    all_refs = build_references()

    # Convert to list and sort
    final_refs = list(all_refs.values())
    final_refs.sort(key=lambda x: (-int(x.get("year", 0)), x.get("title", "")))

    # Write bibliography.json
    bib_output_path = output_dir / "bibliography.json"
    with open(bib_output_path, "w") as f:
        json.dump(final_refs, f, indent=2)

    _process_reading_paths(output_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
