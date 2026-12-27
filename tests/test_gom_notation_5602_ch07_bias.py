"""Chapter 7 bias-symbol parity checks for #5602 (gom-b F2).

The chapter's manipulator equation and its shared notation note define the
joint-space bias as ``h(q, \\dot q)``, but the worked examples printed ``G`` and
``C\\dot q`` for the gravitational and velocity-product parts. Each check reads
the web (Quarto) and print (LaTeX) editions together so they cannot drift apart.
"""

from __future__ import annotations

from pathlib import Path

from tests.helpers.fragment_collation import assert_collated_devlog_entry_is_terminal

REPO_ROOT = Path(__file__).resolve().parents[1]
GOM = REPO_ROOT / "articles" / "The_Geometry_of_Motion"

CH07 = [
    GOM / "quarto" / "vol0_ch07_recursive_algorithms.qmd",
    GOM / "Volume_0" / "chapters" / "ch07_recursive_algorithms.tex",
]

FRAGMENT = REPO_ROOT / "changes" / "5602-vol0-ch07-bias-symbols.md"


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


def test_ch07_numeric_decomposition_names_the_bias_parts() -> None:
    """The worked example splits h, not the undefined pair G and C q-dot."""
    for path in CH07:
        text = _read(path)
        assert r"h_g&=(11.411202" in text, path
        assert r"h_v&=(-0.162853" in text, path
        assert r"C\dot q&=" not in text, path
        assert r" G&=(11.411202" not in text, path


def test_ch07_two_rod_bias_uses_the_same_names() -> None:
    """The two-rod example uses h_v and h_g, not b_v and a bare G."""
    for path in CH07:
        text = _read(path)
        assert r"h_v&=\tfrac12\sin q_2" in text, path
        assert r"h_g&=g\begin{bmatrix}" in text, path
        assert r"b_v&=" not in text, path
        assert r" G&=g\begin{bmatrix}" not in text, path
        assert r"$h_v$" in text, path
        assert r"$h_g$" in text, path


def test_ch07_states_the_bias_split() -> None:
    """Both editions relate the parts back to the h of the manipulator equation."""
    for path in CH07:
        assert r"h=h_v+h_g" in _read(path), path


def test_fragment_claims_only_the_chapter_editions() -> None:
    if not FRAGMENT.is_file():
        assert_collated_devlog_entry_is_terminal(REPO_ROOT, 5602)
        return
    fragment = _read(FRAGMENT)
    assert "issue: 5602" in fragment
    declared = fragment.split("paths:", 1)[1].splitlines()[0]
    claimed = {entry.strip().strip('"') for entry in declared.split(",") if entry.strip()}
    assert claimed == {
        "articles/The_Geometry_of_Motion/quarto/vol0_ch07_recursive_algorithms.qmd",
        "articles/The_Geometry_of_Motion/Volume_0/chapters/ch07_recursive_algorithms.tex",
    }
