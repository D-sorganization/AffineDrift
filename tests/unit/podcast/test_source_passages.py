"""Podcast claims are bound to verbatim passages of their repository sources (#6275)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from src.tools.podcast import source_passages as sp
from src.tools.podcast.episode_script import Claim, EpisodeScript, ScriptError, Turn, render_review

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[3]
SITE = "https://affinedrift.com/articles/demo.html"
REAL = "https://affinedrift.com/articles/drift-control-ratio.html"
BLOB = "https://github.com/D-sorganization/UpstreamDrift/blob/" + "e" * 40 + "/README.md"
QUOTE = "Drift is the motion left when every input is zero."
DOCUMENT = """---
title: "Only in Front Matter"
---

# Demo

Drift is the motion left when
every   input is zero. A hidden <!-- Only in an inline comment --> note.

Second paragraph ends here.

```{python}
only_in_code = "<!-- not a comment"

~~~
```

> ~~~~ text
> Only in a quoted tilde fence
> ~~~
> ~~~~

<!-- Only in a comment

``` -->
Drift is the motion left when every input is zero.
"""


def _root(tmp_path: Path, text: str = DOCUMENT) -> Path:
    (tmp_path / "articles").mkdir()
    (tmp_path / "articles" / "demo.qmd").write_text(text, encoding="utf-8")
    return tmp_path


def _script(*claims: Claim) -> EpisodeScript:
    return EpisodeScript(
        lesson_id="ep003-drift",
        title="Drift",
        learning_objective="Define drift.",
        recall_question="What is drift?",
        cues=(("ZTCF", "zee tee see eff"),),
        claims=claims,
        turns=(
            Turn("host_a", "The ZTCF is a target.", tuple(claim.ref for claim in claims)),
            Turn("host_b", "Understood."),
        ),
    )


def _claim(passage: str = QUOTE, source: str = SITE, ref: str = "c1") -> Claim:
    return Claim(ref, "Drift is what is left.", source, passage)


def test_blocks_are_prose_with_original_line_numbers() -> None:
    assert sp.source_blocks(DOCUMENT) == (
        sp.SourceBlock(5, "# Demo"),
        sp.SourceBlock(7, f"{QUOTE} A hidden note."),
        sp.SourceBlock(10, "Second paragraph ends here."),
        sp.SourceBlock(26, QUOTE),
    )
    assert sp.source_blocks(DOCUMENT.replace("\n", "\r\n")) == sp.source_blocks(DOCUMENT)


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


@pytest.mark.parametrize(
    "passage",
    [
        "Only in Front Matter",
        "only_in_code",
        "Only in a quoted tilde fence",
        "Only in a comment",
        "A hidden note. Second paragraph",
        QUOTE.replace("motion", "movement"),
        QUOTE.lower(),
    ],
)
def test_unbacked_passages_are_refused(tmp_path: Path, passage: str) -> None:
    with pytest.raises(sp.PassageError, match=r"ep003-drift: claim 'c1'.*articles/demo\.qmd"):
        sp.bind_passages(_script(_claim(passage)), _root(tmp_path))


@pytest.mark.parametrize(
    ("text", "match"),
    [
        ("---\ntitle: x\n", "front matter"),
        ("Prose.\n\n```python\nx = 1\n~~~\n", "line 3.*code fence"),
        ("````\n```\n", "code fence"),
        ("Prose <!-- open\n\nmore\n", "line 1.*comment"),
    ],
)
def test_unterminated_regions_are_refused(text: str, match: str) -> None:
    with pytest.raises(sp.PassageError, match=match):
        sp.source_blocks(text)


@pytest.mark.parametrize(
    "url",
    [
        *(f"https://affinedrift.com{path}" for path in ("/none.html", "/demo", "/../out.html")),
        *(f"https://affinedrift.com{path}" for path in ("//etc/x.html", "/link.html", "/a.html?q")),
        "https://affinedrift.com.evil.example/articles/demo.html",
    ],
)
def test_unmappable_sources_are_refused(tmp_path: Path, url: str) -> None:
    outside, root = tmp_path / "out.qmd", tmp_path / "root"
    outside.write_text("outside", encoding="utf-8")
    root.mkdir()
    (_root(root) / "link.qmd").symlink_to(outside)
    with pytest.raises(sp.PassageError):
        sp.site_source_path(url, root)


def test_upstream_sources_are_never_reported_as_verified(tmp_path: Path) -> None:
    assert sp.site_source_path(BLOB, tmp_path) is None
    (binding,) = sp.bind_passages(_script(_claim(source=BLOB)), tmp_path)
    assert binding == sp.PassageBinding("c1", BLOB, "not_checked_offline", None, None)


def test_contradictory_bindings_cannot_be_built() -> None:
    contradictions: list[Any] = [
        (BLOB, "verified", "README.md", 1),
        (BLOB, "not_checked_offline", None, 3),
        (SITE, "not_checked_offline", None, None),
        (SITE, "verified", None, 1),
        (SITE, "verified", "articles/demo.qmd", True),
    ]
    for fields in contradictions:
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


def test_review_shows_each_passage_and_its_binding(tmp_path: Path) -> None:
    script = _script(_claim(), _claim("Upstream words.", BLOB, "c2"))
    bindings = sp.bind_passages(script, _root(tmp_path))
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
