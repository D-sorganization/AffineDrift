"""A published author list must be declared by the bibliography sources.

AD-L-04 (issue #6253) found co-author lists that existed only in the generated
``data/bibliography.json``: ``data/bibliography.yaml`` said "X, et al." while the
published record carried full names, and one source record carried a stale
author list that a regeneration would have written over the verified one.  The
public "Interactive Bibliography" is the artifact readers see, so the names on
it have to come from a source somebody edited on purpose, not from a by-hand
edit of the output that the next build silently reverts.

The check is offline and cheap: build the references in memory the same way
``scripts/generate_bibliography_data.py`` does, then compare the author lists of
every record the sources and the published file share.  Whether those names are
*correct* needs CrossRef, which is what ``scripts/check_bibliography_metadata.py``
is for; this only pins that the two agree.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from scripts import generate_bibliography_data

REPO_ROOT = Path(__file__).resolve().parent.parent
BIB_JSON = REPO_ROOT / "data" / "bibliography.json"
GENERATOR = REPO_ROOT / "scripts" / "generate_bibliography_data.py"


def test_generator_reproduces_every_published_author_list() -> None:
    """Running the generator must not replace a published author list."""
    entries: list[dict[str, object]] = json.loads(BIB_JSON.read_text(encoding="utf-8"))
    published = {str(entry["id"]): entry for entry in entries if "id" in entry}
    violations = generate_bibliography_data.author_parity_violations(
        generate_bibliography_data.build_references(), published
    )
    assert not violations, (
        "the bibliography sources do not declare the author lists the public page shows:\n"
        + "\n".join(violations)
    )


def test_author_parity_violations_reports_a_placeholder_author() -> None:
    """A source that stops at 'et al.' where the output names everyone is a violation."""
    violations = generate_bibliography_data.author_parity_violations(
        {"k": {"authors": ["A. Author", "et al."]}},
        {"k": {"authors": ["A. Author", "B. Builder"]}},
    )
    assert len(violations) == 1
    assert "k" in violations[0]


def test_author_parity_violations_ignores_ids_only_one_side_declares() -> None:
    """Ids present in a single source are a different divergence, not this one."""
    violations = generate_bibliography_data.author_parity_violations(
        {"generated_only": {"authors": ["A. Author"]}},
        {"published_only": {"authors": ["B. Builder"]}},
    )
    assert violations == []


def test_author_parity_violations_accepts_agreeing_records() -> None:
    """Agreement, including an agreed 'et al.', is not a violation."""
    record = {"authors": ["A. Author", "et al."]}
    assert generate_bibliography_data.author_parity_violations({"k": record}, {"k": record}) == []


def test_source_author_lists_keep_their_accented_names() -> None:
    """The sources are UTF-8; a locale-default decode mangles every non-ASCII name.

    Compared against the published lists rather than against literals, so the
    pinned names stay the ones the public page shows.
    """
    entries: list[dict[str, object]] = json.loads(BIB_JSON.read_text(encoding="utf-8"))
    published = {str(entry["id"]): entry for entry in entries if "id" in entry}
    references = generate_bibliography_data.build_references()
    for entry_id in ("astrom2010feedback", "scipy_lib", "wolpert2011principles"):
        assert references[entry_id]["authors"] == published[entry_id]["authors"], entry_id


def test_article_bibliography_markdown_is_read_as_utf8(tmp_path: Path) -> None:
    """An article bibliography carrying a non-ASCII character must not be dropped."""
    article = tmp_path / "accented-bibliography.md"
    article.write_text(
        '```yaml\n- id: accented_entry\n  authors:\n    - "Jörn Diedrichsen"\n  year: 2011\n```\n',
        encoding="utf-8",
    )
    items = generate_bibliography_data.extract_yaml_from_markdown(article)
    assert [item["id"] for item in items] == ["accented_entry"]
    assert items[0]["authors"] == ["Jörn Diedrichsen"]


def test_check_authors_flag_passes_on_this_repository() -> None:
    """The gate the fix adds must be runnable and green here."""
    result = subprocess.run(
        [sys.executable, str(GENERATOR), "--check-authors"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_seth2018opensim_lists_every_crossref_author() -> None:
    """CrossRef 10.1371/journal.pcbi.1006223 lists 17 authors, Joy P. Ku included."""
    authors = {
        key: ref["authors"] for key, ref in generate_bibliography_data.build_references().items()
    }
    assert len(authors["seth2018opensim"]) == 17
    assert authors["seth2018opensim"][-3:] == ["Michael A. Sherman", "Joy P. Ku", "Scott L. Delp"]
