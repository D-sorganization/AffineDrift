"""Real-browser tests for the showcase publish gate (#6428).

One Quarto project and a set of plain HTML pages are built once, the gate opens
all of them in Chromium, and each test reads the result for its own page. Every
way to hide the label has a control beside it that a reader can see.

These need Quarto, Node and Playwright's Chromium, and fail without them. They are
marked ``e2e``, which the default run leaves out; the ``e2e-tests`` CI job runs them
with ``-m e2e``.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest

from scripts import check_showcase_publish_gate as gate
from tests.showcase_gate_support import (
    LABEL,
    ORIGIN,
    SYNTHETIC,
    VIDEO,
    built_page,
    publish,
    write,
    write_config,
    write_record,
)

pytestmark = [pytest.mark.e2e, pytest.mark.timeout(900)]

CLIP = f'<video src="../{VIDEO}" width="320" height="180"></video>'
TEXT = f"<p>{LABEL}</p>"
TALL = '<div style="height:3000px">Space.</div>'
HIDE = "document.querySelectorAll('p').forEach(p => { p.hidden = true; });"


@dataclass(frozen=True)
class Pair:
    """The same page twice: once with the label hidden, once with it visible."""

    hidden: str
    visible: str
    hidden_head: str = ""
    visible_head: str = ""


def _styled(hidden: str, visible: str) -> Pair:
    """Return a pair that differs only in the style of the label's paragraph."""
    return Pair(f'<p style="{hidden}">{LABEL}</p>', f'<p style="{visible}">{LABEL}</p>')


def _sheet(hidden: str, visible: str, body: str = TEXT) -> Pair:
    """Return a pair that differs only in the page's own stylesheet."""
    return Pair(body, body, f"<style>{hidden}</style>", f"<style>{visible}</style>")


#: Pages written straight to the built site.
HTML = {
    # Examples listed in issue 6428.
    "hidden-attribute": Pair(f"<p hidden>{LABEL}</p>", TEXT),
    "display-none": _styled("display:none", "display:block"),
    "opacity-zero": _styled("opacity:0", "opacity:1"),
    "opacity-decimal-zero": _styled("opacity:0.0", "opacity:0.95"),
    "visibility-collapse": _styled("visibility:collapse", "visibility:visible"),
    "color-transparent": _styled("color:transparent", "color:#333"),
    "white-on-white": _styled(
        "color:#fff;background-color:#fff", "color:#fff;background-color:#000"
    ),
    "font-size-zero": _styled("font-size:0", "font-size:14px"),
    "scale-zero": _styled("transform:scale(0)", "transform:scale(1)"),
    "closed-details": Pair(
        f"<details><summary>More</summary>{TEXT}</details>",
        f"<details open><summary>More</summary>{TEXT}</details>",
    ),
    "image-metadata": Pair(
        f'<img src="../media/plot.png" alt="{LABEL}" title="{LABEL}">',
        f'<img src="../media/plot.png" alt="A plot">{TEXT}',
    ),
    "denied": Pair(
        f"<p>This clip is <strong>not</strong> a {LABEL}</p>", f"<p>Not measured: {LABEL}</p>"
    ),
    # The two bypasses in review 6574435962, without Quarto.
    "script-hides": Pair(
        f"{TEXT}<script>{HIDE}</script>",
        f"<i class='x'>x</i>{TEXT}<script>document.querySelector('.x').hidden = true;</script>",
    ),
    "script-removes": Pair(
        f"{TEXT}<script>document.querySelectorAll('p').forEach(p => p.remove());</script>",
        f"<i>x</i>{TEXT}<script>document.querySelector('i').remove();</script>",
    ),
    "script-hides-late": Pair(
        f"{TEXT}<script>setTimeout(() => {{ {HIDE} }}, 1000);</script>",
        f"<script>setTimeout(() => {{ document.body.insertAdjacentHTML('beforeend', '{TEXT}');"
        " }, 1000);</script>",
    ),
    "stylesheet-hides": Pair(
        TEXT,
        TEXT,
        '<link rel="stylesheet" href="../media/hide.css">',
        '<link rel="stylesheet" href="../media/plain.css">',
    ),
    # Other ways to leave a reader without the label.
    "computed-zero": _styled("--n:0;opacity:var(--n)", "--n:1;opacity:var(--n)"),
    "tiny-text": _styled("font-size:2px", "font-size:12px"),
    "nearly-white": _styled("color:#eee", "color:#666"),
    "text-fill": _styled("-webkit-text-fill-color:transparent", "-webkit-text-fill-color:#000"),
    "off-screen": _styled("position:absolute;left:-9999px", "position:absolute;left:20px"),
    "clip-path": _styled("clip-path:inset(100%)", "clip-path:inset(0)"),
    "filter": _styled("filter:opacity(0)", "filter:opacity(1)"),
    "covered": _sheet(
        "p{position:relative} p::after{content:'';position:absolute;inset:0;background:#fff}",
        "p{position:relative} p::after{content:'';position:absolute;inset:0}",
    ),
    "half-covered": _sheet(
        "p{position:relative;width:max-content}"
        "p::after{content:'';position:absolute;inset:0 0 0 50%;background:#fff}",
        "p{position:relative;width:max-content}"
        "p::after{content:'';position:absolute;inset:0 0 0 110%;background:#fff}",
    ),
    "clipped-box": Pair(
        f'<div style="height:60px;overflow:hidden"><div style="height:200px"></div>{TEXT}</div>',
        f'<div style="overflow:hidden"><div style="height:200px"></div>{TEXT}</div>',
    ),
    "below-a-locked-page": Pair(
        TALL + TEXT,
        TALL + TEXT,
        "<style>html{overflow:hidden}</style>",
        "<style>html{overflow:auto;scroll-behavior:smooth}</style>",
    ),
    "phone-only": _sheet(
        "@media (max-width:600px){p{display:none}}", "@media (max-width:600px){i{display:none}}"
    ),
    "dark-only": _sheet(
        "@media (prefers-color-scheme:dark){body{background:#000;color:#000}}",
        "@media (prefers-color-scheme:dark){body{background:#000;color:#fff}}",
    ),
    "fades-out": _sheet(
        "@keyframes f{to{opacity:0}} p{animation:f 60s forwards}",
        "@keyframes f{from{opacity:0}} p{animation:f 60s forwards}",
    ),
    "split-text": Pair(
        '<p><b>Synthetic</b> model<br>output: <span style="opacity:0">demo</span></p>',
        "<p><b>Synthetic</b> model<br>output: <span>demo</span></p>",
    ),
}

RAW = "```{{=html}}\n{}\n```\n\n"
LINK = f"[Download](../{VIDEO})"


@dataclass(frozen=True)
class Source:
    """One Quarto page: its front matter and body."""

    front_matter: str
    body: str


#: Pages that Quarto renders. A name ending in ``-ok`` must pass.
QMD = {
    "plain-ok": Source("", RAW.format(CLIP) + LABEL),
    "unlabelled": Source("", RAW.format(CLIP)),
    "q-script-hides": Source("", RAW.format(CLIP) + RAW.format(f"<script>addEventListener('load', () => {{ {HIDE} }});</script>") + LABEL),
    "q-script-hides-ok": Source("", RAW.format(CLIP) + RAW.format("<script>addEventListener('load', () => {});</script>") + LABEL),
    "q-script-removes": Source("", RAW.format(CLIP) + LABEL + "\n\n" + RAW.format("<script>document.querySelectorAll('p').forEach(p => p.remove());</script>")),
    "css": Source("css: hide.css\n", RAW.format(CLIP) + LABEL),
    "css-ok": Source("css: plain.css\n", RAW.format(CLIP) + LABEL),
    "css-nested": Source("format:\n  html:\n    css: hide.css\n", RAW.format(CLIP) + LABEL),
    "css-nested-ok": Source("format:\n  html:\n    css: plain.css\n", RAW.format(CLIP) + LABEL),
    "split-wrapper": Source("", RAW.format(CLIP) + RAW.format("<div hidden>") + LABEL + "\n\n" + RAW.format("</div>")),
    "split-wrapper-ok": Source("", RAW.format(CLIP) + RAW.format("<div>") + LABEL + "\n\n" + RAW.format("</div>")),
    "callout": Source("", RAW.format(CLIP) + f'::: {{.callout-note collapse="true"}}\n## Note\n\n{LABEL}\n:::'),
    "callout-ok": Source("", RAW.format(CLIP) + f"::: {{.callout-note}}\n{LABEL}\n:::"),
    "encoded-link": Source("", LINK.replace(".mp4", "%2Emp4")),
    "encoded-link-ok": Source("", LINK.replace(".mp4", "%2Emp4") + f"\n\n{LABEL}"),
    "reference-id": Source("", f"{LINK}\n\n[More][{LABEL}]\n\n[{LABEL}]: https://example.org"),
    "code-example-ok": Source("", f"```html\n{CLIP}\n```"),
}  # fmt: skip

#: Tags whose poster has no record, in both attribute orders.
POSTERS = {
    "poster-before-src": f'<video poster="../media/plot.png" src="../{VIDEO}"></video>',
    "poster-after-src": f'<video src="../{VIDEO}" poster="../media/plot.png"></video>',
}
#: Ways to use the asset that need a label, although no tag in the page names it.
SCRIPTED = {
    "script-adds-clip": "document.body.append(Object.assign(document.createElement('video'),"
    f" {{src: '../{VIDEO}'}}));",
    "shadow-clip": "document.body.appendChild(document.createElement('div'))"
    f".attachShadow({{mode: 'open'}}).innerHTML = '{CLIP}';",
    "fetched-clip": f"fetch('../{VIDEO}');",
}
#: Files a page needs that do not load.
BROKEN = {
    "missing-stylesheet": ('<link rel="stylesheet" href="gone.css">', "gone.css"),
    "missing-script": ('<script src="gone.js"></script>', "gone.js"),
    "missing-import": ("<style>@import url('gone-import.css');</style>", "gone-import.css"),
    "missing-module": ("<script type='module'>import './gone-module.js';</script>", "gone-module"),
    "unreachable-script": ('<script src="https://gone.invalid/a.js"></script>', "gone.invalid"),
    "refused-script": (
        '<meta http-equiv="Content-Security-Policy" content="script-src \'none\'">'
        '<script src="../media/ok.js"></script>',
        "ok.js",
    ),
}


def _write_source_pages(root: Path) -> None:
    write_config(root)
    write(root, "scripts/demo.py")
    write(root, "articles/hide.css", b"p { display: none !important; }")
    write(root, "articles/plain.css", b"p { margin: 1em; }")
    for name, source in QMD.items():
        text = f"---\ntitle: Page\n{source.front_matter}---\n\n{source.body}\n"
        write(root, f"articles/{name}.qmd", text.encode())
    write_record(root, SYNTHETIC, assets=[write(root, VIDEO)])


def _write_built_pages(root: Path) -> None:
    publish(root, "media/plot.png")
    publish(root, "media/hide.css", b"p { display: none; }")
    publish(root, "media/plain.css", b"p { margin: 1em; }")
    publish(root, "media/ok.js", b"")
    for name, pair in HTML.items():
        built_page(root, CLIP + pair.hidden, f"{name}-hidden", pair.hidden_head)
        built_page(root, CLIP + pair.visible, f"{name}-visible", pair.visible_head)
    for name, tag in POSTERS.items():
        built_page(root, tag + TEXT, name)
    for name, script in SCRIPTED.items():
        built_page(root, f"<script>{script}</script>", name)
        built_page(root, f"{TEXT}<script>{script}</script>", f"{name}-labelled")
    for name, (head, _) in BROKEN.items():
        built_page(root, TEXT, name, head)
    built_page(root, "<script>location.replace('plain-ok.html');</script>", "redirect")
    built_page(root, "<script>location.replace('unlabelled.html');</script>", "redirect-bad")


def _quarto() -> str:
    path = shutil.which("quarto")
    assert path, "these tests need Quarto and must not be skipped"
    return path


@pytest.fixture(scope="module")
def failures(tmp_path_factory: pytest.TempPathFactory) -> list[str]:
    """Build every page, run the gate once with the real browser, return its failures."""
    root = tmp_path_factory.mktemp("site")
    _write_source_pages(root)
    done = subprocess.run(
        [_quarto(), "render", "--to", "html"], cwd=root, capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr[-2000:]
    _write_built_pages(root)
    return gate.check_site(root, root / "_site", date(2026, 12, 30), gate.browser_probe)


def _of(failures: list[str], name: str) -> list[str]:
    return [failure for failure in failures if failure.startswith(f"articles/{name}.html ")]


def _is_label_failure(failure: str) -> bool:
    return "the synthetic label of record demo is not visible" in failure


@pytest.mark.parametrize("name", HTML)
def test_a_hidden_label_fails_and_a_visible_one_passes(failures: list[str], name: str) -> None:
    hidden = _of(failures, f"{name}-hidden")
    assert hidden and all(_is_label_failure(failure) for failure in hidden)
    assert _of(failures, f"{name}-visible") == []


@pytest.mark.parametrize(("name", "views"), [("phone-only", "phone"), ("dark-only", "dark")])
def test_the_failing_views_are_named(failures: list[str], name: str, views: str) -> None:
    found = _of(failures, f"{name}-hidden")
    assert len(found) == 2
    assert all(views in failure.split("]")[0] for failure in found)


@pytest.mark.parametrize("name", QMD)
def test_pages_rendered_by_quarto(failures: list[str], name: str) -> None:
    found = _of(failures, name)
    assert bool(found) is not name.endswith("-ok"), found
    assert all(_is_label_failure(failure) for failure in found)


def test_a_poster_is_gated_in_both_attribute_orders(failures: list[str]) -> None:
    assert "media/plot.png: no publish record covers this asset" in failures
    for name in POSTERS:
        assert _of(failures, name) == []


@pytest.mark.parametrize("name", POSTERS)
def test_the_browser_reports_the_poster_in_each_order(tmp_path: Path, name: str) -> None:
    publish(tmp_path, "media/plot.png")
    built_page(tmp_path, POSTERS[name])
    [report] = gate.browser_probe(_request(tmp_path))
    assert gate.Reference(f"{ORIGIN}/media/plot.png", "media") in report.references


@pytest.mark.parametrize(
    ("tag", "attribute", "kind"),
    [("a", "href", "link"), ("video", "src", "media"), ("iframe", "src", "media")],
)
def test_a_file_made_by_a_script_is_media_only_where_it_plays(
    tmp_path: Path, tag: str, attribute: str, kind: str
) -> None:
    script = (
        f"const element = document.createElement('{tag}');"
        f"element.{attribute} = URL.createObjectURL(new Blob(['{{}}']));"
        "document.body.append(element);"
    )
    built_page(tmp_path, f"<script>{script}</script>")
    [report] = gate.browser_probe(_request(tmp_path))
    assert {ref.kind for ref in report.references if ref.url.startswith("blob:")} >= {kind}
    assert kind == "media" or not any(
        ref.kind == "media" for ref in report.references if ref.url.startswith("blob:")
    )


@pytest.mark.parametrize("name", SCRIPTED)
def test_an_asset_that_a_script_uses_needs_the_label(failures: list[str], name: str) -> None:
    found = _of(failures, name)
    assert found and all(_is_label_failure(failure) for failure in found)
    assert _of(failures, f"{name}-labelled") == []


@pytest.mark.parametrize("name", BROKEN)
def test_a_needed_file_that_does_not_load_fails(failures: list[str], name: str) -> None:
    found = _of(failures, name)
    assert any(BROKEN[name][1] in failure and "did not load" in failure for failure in found)


def test_a_redirect_is_judged_by_the_page_it_leads_to(failures: list[str]) -> None:
    assert _of(failures, "redirect") == []
    assert any(_is_label_failure(failure) for failure in _of(failures, "redirect-bad"))


def _request(root: Path, **changes: int) -> gate.ProbeRequest:
    pages = ("articles/page.html",)
    return gate.ProbeRequest(
        root / "_site", ORIGIN, pages, gate.SCAN_VIEWS[:1], {"demo": LABEL}, **changes
    )


@pytest.mark.parametrize(
    "script",
    ["while (true) {}", "addEventListener('load', () => setTimeout(() => { while (true) {} }))"],
    ids=["while-loading", "after-loading"],
)
def test_a_page_that_hangs_is_a_problem(tmp_path: Path, script: str) -> None:
    built_page(tmp_path, f"{TEXT}<script>{script}</script>")
    [report] = gate.browser_probe(_request(tmp_path, load_timeout_ms=2000))
    assert any("could not be rendered" in problem for problem in report.problems)


def test_a_page_that_is_missing_or_leaves_the_site_is_a_problem(tmp_path: Path) -> None:
    built_page(tmp_path, "", "other")
    [report] = gate.browser_probe(_request(tmp_path))
    assert any("HTTP 404" in problem for problem in report.problems)
    built_page(tmp_path, "<script>location.href = 'about:blank';</script>")
    [report] = gate.browser_probe(_request(tmp_path))
    assert report.problems


def test_a_missing_browser_stops_the_gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    built_page(tmp_path, TEXT)
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path / "none"))
    with pytest.raises(gate.GateError, match="browser run failed"):
        gate.browser_probe(_request(tmp_path))
