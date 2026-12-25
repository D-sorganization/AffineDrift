"""Podcast claims are bound to verbatim passages of their repository sources (#6275)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from src.tools.podcast import source_passages as sp
from src.tools.podcast.allowlist import load_allowlist
from src.tools.podcast.episode_script import Claim, EpisodeScript, ScriptError, Turn, render_review

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[3]
SITE = "https://affinedrift.com/articles/demo.html"
REAL = "https://affinedrift.com/articles/drift-control-ratio.html"
BLOB = "https://github.com/D-sorganization/UpstreamDrift/blob/" + "e" * 40 + "/README.md"
QUOTE = "Drift is the motion left when every input is zero."
NESTS = ("1. ", "1) ", "* ", "+ ", "> ", "> - ", "    ", "\t", "a. ", ":   ")
DOCUMENT = """---
title: "Only in Front Matter"
---

# Demo

Drift is the motion left when
every   input is zero. A hidden <!-- Only in an inline comment --> note.

Second paragraph ends here.

```{python}
only_in_code = "<!-- not a comment"
```

<!-- Only in a comment

``` -->
Drift is the motion left when every input is zero.
"""
# Pages with no source, outside the repository, not canonical, or on another host.
PAGES = ["/none.html", "/demo", "/../out.html", "//etc/x.html", "/link.html", "/a.html?q"]
PAGES += ["/articles/../articles/demo.html", ".evil.example/articles/demo.html"]
# Regions the line parser cannot classify, so nothing in the document may be quoted.
REFUSED = [
    ("---\ntitle: x\n", "line 1.*metadata"),
    ("p\n\n---\ntitle: x\n", "line 3.*metadata"),
    ("Prose.\n\n```python\nx = 1\n~~~\n", "line 3.*code fence"),
    ("````\n```\n", "code fence"),
    ("Prose <!-- open\n\nmore\n", "line 1.*comment"),
    ("- ```python\n  SECRET code\n  ```\n\nReal prose.\n\n- ```python\n  y\n  ```\n", "line 1"),
    *((f"p\n\n{nest}```\nSECRET code\n```\n", "line 3.*not supported") for nest in NESTS),
    ("- ~~~\n  SECRET code\n  ~~~\n", "line 1.*not supported"),
    ("p\n  ```\n```py\n```\nSECRET code\n```\n```\n", "line 2.*not supported"),
    ("```a``` SECRET code\n", "line 1.*not supported"),
    ("<!-- x\n--> ```\nSECRET code\n```\n", "line 2.*not supported"),
    ("`<!--`\n\n```\n-->\nSECRET code\n```\n", "line 1.*inline code"),
]
# Documents and the (line, text) of every prose block in them.
PROSE = [(5, "# Demo"), (7, f"{QUOTE} A hidden note."), (10, "Second paragraph ends here.")]
PARSED: list[tuple[str, list[tuple[int, str]]]] = [
    (DOCUMENT, [*PROSE, (19, QUOTE)]),
    ("```python\na\n    ```\nSECRET code\n    ```\nb\n```\n", []),
    ("```md\n> ```\nSECRET code\n> ```\n```\n", []),
    ("```\na\n```python\nSECRET code\n```\n", []),
    ("~~~~ text\na\n~~~\nSECRET code\n~~~~\n", []),
    ("p\n\n---\nd: SECRET code\n---\n\nq\n", [(1, "p"), (7, "q")]),
    ("\n---\nd: SECRET code\n...\nq\n", [(5, "q")]),
    ("```\na\n```\n---\nd: SECRET code\n---\nq\n", [(7, "q")]),
    ("p\n---\n---\nd: SECRET code\n---\nq\n", [(1, "p"), (2, "---"), (6, "q")]),
    ("\ufeff---\nd: SECRET code\n---\nq\n", [(4, "q")]),
    ("p\n\n---\n\nq\n---\nr\n", [(1, "p"), (3, "---"), (5, "q"), (6, "---"), (7, "r")]),
    ("# Title\nBody\n#hash\n", [(1, "# Title"), (2, "Body #hash")]),
    ("p\n  ###### T\nq\n", [(1, "p"), (2, "###### T"), (3, "q")]),
    ("Para A <!-- x\n\ny --> Para B", [(1, "Para A"), (3, "Para B")]),
    ("A <!-- x\n--> B <!-- y\n--> C\nD", [(1, "A"), (2, "B"), (3, "C D")]),
]


def _root(root: Path) -> Path:
    (root / "articles").mkdir(parents=True)
    (root / "articles" / "demo.qmd").write_text(DOCUMENT, encoding="utf-8")
    return root


def _script(*claims: Claim) -> EpisodeScript:
    spoken = Turn("host_a", "The ZTCF is a target.", tuple(claim.ref for claim in claims))
    texts = ("ep003-drift", "Drift", "Define drift.", "What is drift?")
    turns = (spoken, Turn("host_b", "Understood."))
    return EpisodeScript(*texts, cues=(("ZTCF", "zee tee see eff"),), claims=claims, turns=turns)


def _claim(passage: str = QUOTE, source: str = SITE, ref: str = "c1") -> Claim:
    return Claim(ref, "Drift is what is left.", source, passage)


def test_a_soft_wrapped_passage_is_verified_at_its_first_block(tmp_path: Path) -> None:
    bindings = sp.bind_passages(_script(_claim(QUOTE.replace(" ", "  "))), _root(tmp_path))
    assert bindings == (sp.PassageBinding("c1", SITE, "verified", "articles/demo.qmd", 7),)


def test_a_real_allowlisted_article_passage_is_verified() -> None:
    quote = "A moving golfer and club already have velocity, configuration and tissue state."
    relative = "articles/drift-control-ratio.qmd"
    # Located independently of the module, so an edit above the paragraph cannot stale the pin.
    lines = (REPO / relative).read_text(encoding="utf-8").split("\n")
    (line,) = [number for number, text in enumerate(lines, start=1) if text.startswith(quote)]
    (binding,) = sp.bind_passages(_script(_claim(quote, REAL)), REPO)
    assert binding == sp.PassageBinding("c1", REAL, "verified", relative, line)


def test_unbacked_passages_and_undecodable_sources_are_refused(tmp_path: Path) -> None:
    root, hidden = _root(tmp_path), ["Only in Front Matter", "only_in_code", "Only in a comment"]
    changed = [QUOTE.replace("motion", "movement"), QUOTE.lower()]
    where = r"ep003-drift: claim 'c1'.*articles/demo\.qmd"
    for passage in [*hidden, *changed, "A hidden note. Second paragraph"]:
        with pytest.raises(sp.PassageError, match=where):
            sp.bind_passages(_script(_claim(passage)), root)
    (root / "articles" / "demo.qmd").write_bytes(b"\xff")
    with pytest.raises(sp.PassageError, match=f"{where}.*utf-8"):
        sp.bind_passages(_script(_claim()), root)


@pytest.mark.parametrize(("text", "match"), REFUSED)
def test_unclassifiable_regions_are_refused(text: str, match: str) -> None:
    with pytest.raises(sp.PassageError, match=match):
        sp.source_blocks(text)


@pytest.mark.parametrize(("text", "blocks"), PARSED)
def test_only_prose_becomes_blocks(text: str, blocks: list[tuple[int, str]]) -> None:
    for variant in (text, text.replace("\n", "\r\n")):
        assert [(block.line, block.text) for block in sp.source_blocks(variant)] == blocks


def test_every_allowlisted_page_has_a_source_that_parses() -> None:
    pages = load_allowlist(REPO / "podcast" / "allowlist.yaml").site_paths
    assert pages
    for page in pages:
        path = sp.site_source_path(f"https://affinedrift.com{page}", REPO)
        assert path is not None and sp.source_blocks(path.read_text(encoding="utf-8")), page


def _symlink_or_skip(target: Path, link: Path) -> None:
    """Create ``link``, skipping this host when an unprivileged symlink is refused."""
    try:
        link.symlink_to(target)
    except OSError as exc:  # Windows without Developer Mode or the symlink privilege
        pytest.skip(f"this host cannot create a symlink: {exc}")


@pytest.mark.parametrize("page", PAGES)
def test_unmappable_sources_are_refused(tmp_path: Path, page: str) -> None:
    (tmp_path / "out.qmd").write_text("outside", encoding="utf-8")
    root = _root(tmp_path / "root")
    _symlink_or_skip(tmp_path / "out.qmd", root / "link.qmd")
    with pytest.raises(sp.PassageError):
        sp.site_source_path(f"https://affinedrift.com{page}", root)


def test_contradictory_bindings_cannot_be_built() -> None:
    evil = ("https://evil.example/x", "https://affinedrift.com.evil.example/x")
    cases: list[Any] = [(BLOB, "verified", None, None), (BLOB, "not_checked_offline", None, 3)]
    cases += [(SITE, "not_checked_offline", None, None), (SITE, "verified", None, 1)]
    cases += [(SITE, "verified", "x", True), (SITE, "verified", "x", 0)]
    for fields in [*cases, *((url, "verified", "x", 1) for url in evil)]:
        with pytest.raises(sp.PassageError):
            sp.PassageBinding("c1", *fields)


@pytest.mark.parametrize("bad", [None, True, "", "  "])
def test_non_text_arguments_are_refused(tmp_path: Path, bad: Any) -> None:
    calls: list[Any] = [
        lambda: sp.site_source_path(bad, tmp_path),
        lambda: sp.site_source_path(SITE, bad),
        lambda: sp.source_blocks(bad),
        lambda: sp.locate_passage(bad, (sp.SourceBlock(1, "x"),)),
        lambda: sp.locate_passage("x", bad),
        lambda: sp.bind_passages(bad, tmp_path),
        lambda: sp.bind_passages(_script(_claim()), bad),
    ]
    for call in calls:
        with pytest.raises(sp.PassageError):
            call()


def test_review_shows_each_binding_and_never_verifies_upstream(tmp_path: Path) -> None:
    script = _script(_claim(), _claim("Upstream words.", BLOB, "c2"))
    bindings = sp.bind_passages(script, _root(tmp_path))
    assert sp.site_source_path(BLOB, tmp_path) is None
    assert bindings[1] == sp.PassageBinding("c2", BLOB, "not_checked_offline", None, None)
    review = render_review(script, bindings)
    assert review == render_review(script, bindings)
    assert f'  - Passage: "{QUOTE}"\n  - Binding: verified at `articles/demo.qmd:7`' in review
    unchecked = "not checked offline (UpstreamDrift source at a pinned commit)"
    assert f'  - Passage: "Upstream words."\n  - Binding: {unchecked}' in review


def test_review_refuses_bindings_that_do_not_match_the_claims(tmp_path: Path) -> None:
    script = _script(_claim(), _claim(source=BLOB, ref="c2"))
    good = sp.bind_passages(script, _root(tmp_path))
    other = sp.PassageBinding("c1", REAL, "verified", "articles/drift-control-ratio.qmd", 39)
    wrong: list[Any] = [(), good[:1], good[::-1], list(good), None, ("c1", "c2"), (other, good[1])]
    for bindings in wrong:
        with pytest.raises(ScriptError, match="bindings"):
            render_review(script, bindings)
