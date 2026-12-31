"""Keep private Alpha War sources out of the repository, including the Git index."""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = "research/alpha-war"


def _git_status(*args: str) -> int:
    # Never echo matched source text or private filenames into the CI log.
    return subprocess.run(
        ["git", *args],  # noqa: S607 -- standard Git executable on the CI path
        cwd=ROOT,
        capture_output=True,
        check=False,
    ).returncode


def test_corpus_is_ignored() -> None:
    probe = f"{RESEARCH}/corpus/synthetic/post.txt"
    assert _git_status("check-ignore", "--no-index", "--quiet", "--", probe) == 0


def test_corpus_is_not_tracked_even_if_force_added() -> None:
    assert _git_status("ls-files", "--error-unmatch", "--", f"{RESEARCH}/corpus") == 1


def test_research_excludes_numeric_group_links_and_post_permalinks() -> None:
    pattern = r"facebook\.com/groups/([0-9]+|[^/[:space:]]+/(posts|permalink)/)"
    assert _git_status("grep", "--cached", "-qiE", pattern, "--", RESEARCH) == 1
