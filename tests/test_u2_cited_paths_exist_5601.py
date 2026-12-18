"""Record U2 of #5601: every AffineDrift-internal path an article cites must exist."""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
U2_CITATIONS: dict[str, tuple[str, ...]] = {
    "articles/null-space-constraint-jacobian.qmd": (
        "scripts/build_nullspace_examples.py",
        "tests/test_nullspace_article_rigor.py",
    ),
    "articles/drift-components-wrench-double-pendulum.qmd": (
        "docs/development/technical-review/build_affine_structure_figures.py",
        "tests/test_drift_wrench_review.py",
        "tests/test_double_pendulum_chapter_rigor.py",
    ),
    "articles/rotation-representations-reference.qmd": (
        "src/tools/rotation_reference_examples.py",
        "tests/test_rotation_representations_reference.py",
    ),
}
CASES = [(article, path) for article, paths in U2_CITATIONS.items() for path in paths]


def missing_cited_paths(root: Path, citations: dict[str, tuple[str, ...]]) -> list[str]:
    """Return ``article -> path`` for each citation absent from the article or the tree."""
    problems: list[str] = []
    for article, paths in citations.items():
        text = (root / article).read_text(encoding="utf-8") if (root / article).is_file() else ""
        for path in paths:
            if path not in text:
                problems.append(f"{article} does not cite {path}")
            if not (root / path).is_file():
                problems.append(f"{article} cites missing file {path}")
    return problems


@pytest.mark.parametrize(("article", "path"), CASES)
def test_cited_path_exists_and_is_cited(article: str, path: str) -> None:
    assert missing_cited_paths(REPO_ROOT, {article: (path,)}) == []


def test_missing_citation_target_is_reported(tmp_path: Path) -> None:
    (tmp_path / "a.qmd").write_text("see `scripts/x.py` and `tests/y.py`\n", encoding="utf-8")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "x.py").write_text("", encoding="utf-8")
    found = missing_cited_paths(tmp_path, {"a.qmd": ("scripts/x.py", "tests/y.py", "z.py")})
    assert found == [
        "a.qmd cites missing file tests/y.py",
        "a.qmd does not cite z.py",
        "a.qmd cites missing file z.py",
    ]
