"""Tests for the fail-closed showcase publish gate (#6424).

Every fixture here is made up for the test. No value describes a real swing.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import re
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts import check_showcase_publish_gate as gate
from src.tools.visible_page_text import disclosures

ROOT = Path(__file__).resolve().parents[1]
VIDEO = "static/explainers/demo.mp4"
LABEL = "Synthetic model output: demo"
TODAY = date(2026, 12, 30)
QUARTO = {
    "project": {"render": ["articles/**/*.qmd"], "resources": ["static/explainers/", "extra/"]}
}
SYNTHETIC: dict[str, Any] = {
    "schema": "affinedrift/showcase-publish-record/v1",
    "id": "demo",
    "origin": "synthetic",
    "assets": [],
    "label": LABEL,
    "sources": ["scripts/demo.py"],
}
SWING: dict[str, Any] = {
    "schema": "affinedrift/showcase-publish-record/v1",
    "id": "demo",
    "origin": "swing_derived",
    "assets": [],
    "source_rights": {
        "confirmed_in_writing": True,
        "basis": "Made-up test clearance",
        "recorded_on": "2026-12-01",
    },
    "energy_closure": {
        "method": "Made-up work-energy check",
        "relative_residual": -0.001,
        "tolerance": 0.01,
    },
    "conventions": {"grip": "One combined boundary", "shaft": "Rigid shaft"},
    "inertia_status": {"status": "qualified", "note": "Made-up test statement"},
    "owner_sign_off": {
        "approved": True,
        "role": "owner",
        "signed_on": "2026-12-02",
        "reference": "https://github.com/D-sorganization/AffineDrift/issues/1#issuecomment-1",
    },
}


def _write(root: Path, relative: str, data: bytes = b"made-up bytes") -> dict[str, str]:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {"path": relative, "sha256": hashlib.sha256(data).hexdigest()}


def _page(root: Path, body: str, frontmatter: str = "") -> None:
    _write(root, "articles/page.qmd", f"---\ntitle: Page\n{frontmatter}---\n\n{body}\n".encode())


def _record(root: Path, template: dict[str, Any], name: str = "demo", **changes: Any) -> None:
    record = copy.deepcopy(template)
    record.update(changes)
    _write(root, f"{gate.RECORDS_DIR}/{name}.json", json.dumps(record).encode())


@pytest.fixture
def site(tmp_path: Path) -> Path:
    """A site with one showcase video, embedded and labelled, but no record."""
    (tmp_path / "_quarto.yml").write_text(yaml.safe_dump(QUARTO), encoding="utf-8")
    _write(tmp_path, "scripts/demo.py")
    _write(tmp_path, VIDEO)
    _page(tmp_path, f'<video src="../{VIDEO}"></video>\n\n{LABEL}')
    return tmp_path


def _assets(root: Path) -> list[dict[str, str]]:
    return [_write(root, VIDEO)]


def _failures(root: Path) -> list[str]:
    return gate.check_site(root, TODAY).failures


def test_complete_records_pass(site: Path) -> None:
    for template in (SYNTHETIC, SWING):
        _record(site, template, assets=_assets(site))
        assert _failures(site) == []


def test_asset_without_a_record_fails(site: Path) -> None:
    assert _failures(site) == [f"{VIDEO}: no publish record covers this asset"]


@pytest.mark.parametrize(
    "field",
    ["source_rights", "energy_closure", "conventions", "inertia_status", "owner_sign_off"],
)
def test_each_swing_evidence_block_is_required(site: Path, field: str) -> None:
    record = {key: value for key, value in SWING.items() if key != field}
    _record(site, record, assets=_assets(site))
    assert any(field in failure for failure in _failures(site))


@pytest.mark.parametrize(
    ("block", "field", "value"),
    [
        ("source_rights", "confirmed_in_writing", False),
        ("source_rights", "confirmed_in_writing", 1),
        ("source_rights", "basis", " "),
        ("source_rights", "basis", "TBD"),
        ("source_rights", "recorded_on", "2027-01-01"),
        ("energy_closure", "relative_residual", 0.02),
        ("energy_closure", "relative_residual", -0.02),
        ("energy_closure", "relative_residual", True),
        ("energy_closure", "relative_residual", float("nan")),
        ("energy_closure", "relative_residual", "0.001"),
        ("energy_closure", "tolerance", 0),
        ("energy_closure", "tolerance", float("inf")),
        ("conventions", "grip", ""),
        ("conventions", "shaft", "pending"),
        ("inertia_status", "status", "unknown"),
        ("owner_sign_off", "approved", False),
        ("owner_sign_off", "role", "agent"),
        ("owner_sign_off", "signed_on", "2026-13-01"),
        ("owner_sign_off", "signed_on", "2027-01-01"),
        ("owner_sign_off", "signed_on", "2026-11-30"),
        ("owner_sign_off", "reference", "agreed in chat"),
    ],
)
def test_unusable_swing_evidence_fails(site: Path, block: str, field: str, value: Any) -> None:
    changed = {**SWING[block], field: value}
    _record(site, SWING, assets=_assets(site), **{block: changed})
    assert _failures(site)


def test_overflowing_number_fails(site: Path) -> None:
    _record(site, SWING, assets=_assets(site))
    path = site / gate.RECORDS_DIR / "demo.json"
    path.write_text(path.read_text(encoding="utf-8").replace("-0.001", "-1e999"), encoding="utf-8")
    assert _failures(site)


@pytest.mark.parametrize(
    "content",
    [b"", b"{", b"[]", b"null", b"\xff\xfe", b'{"id": "a", "id": "b"}', b"[" * 200_000],
    ids=["empty", "truncated", "list", "null", "not-utf8", "duplicate-key", "deep"],
)
def test_unreadable_record_fails_and_covers_nothing(site: Path, content: bytes) -> None:
    _write(site, f"{gate.RECORDS_DIR}/demo.json", content)
    failures = _failures(site)
    assert any(f.startswith(f"{gate.RECORDS_DIR}/demo.json: ") for f in failures)
    assert f"{VIDEO}: no publish record covers this asset" in failures


def test_changed_missing_and_escaping_assets_fail(site: Path) -> None:
    assets = _assets(site)
    _record(site, SYNTHETIC, assets=assets)
    _write(site, VIDEO, b"re-rendered")
    assert any("sha256" in failure for failure in _failures(site))
    gone = {**assets[0], "path": "static/explainers/gone.mp4"}
    _record(site, SYNTHETIC, assets=[*_assets(site), gone])
    assert any("gone.mp4" in failure for failure in _failures(site))
    _record(site, SYNTHETIC, assets=[*_assets(site), {**assets[0], "path": "../outside.mp4"}])
    assert _failures(site)


def test_an_asset_cannot_have_two_records(site: Path) -> None:
    _record(site, SWING, assets=_assets(site))
    _record(site, SYNTHETIC, "other", id="other", assets=_assets(site))
    assert any("more than one record" in failure for failure in _failures(site))


def test_record_id_must_match_its_file_name(site: Path) -> None:
    _record(site, SYNTHETIC, "other", assets=_assets(site))
    assert any("file name" in failure for failure in _failures(site))


def test_page_must_show_the_synthetic_label(site: Path) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    embed = f'<video src="../{VIDEO}"></video>'
    for body in (embed, f"{embed}\n<!-- {LABEL} -->"):
        _page(site, body)
        assert any("label" in failure for failure in _failures(site))
    _page(site, f"{embed}\n\nSynthetic model\noutput: demo")
    assert _failures(site) == []


def test_shortcode_caption_can_carry_the_label(site: Path) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _page(site, f'{{{{< vis-video src="../{VIDEO}" caption="{LABEL}" >}}}}')
    assert _failures(site) == []


def _legacy_ztcf(root: Path) -> dict[str, Any]:
    """Swap the demo clip for the real ztcf files and return their record."""
    record: dict[str, Any] = json.loads(
        (ROOT / gate.RECORDS_DIR / "ztcf.json").read_text(encoding="utf-8")
    )
    (root / VIDEO).unlink()
    for source in record["sources"]:
        _write(root, source)
    for asset in record["assets"]:
        _write(root, asset["path"], (ROOT / asset["path"]).read_bytes())
    return record


def test_old_label_still_clears_the_original_files(site: Path) -> None:
    record = _legacy_ztcf(site)
    _record(site, record, "ztcf")
    _page(site, f'<video src="../static/explainers/ztcf.mp4"></video>\n\n{record["label"]}')
    assert _failures(site) == []


@pytest.mark.parametrize(
    "path",
    ["static/showcase/new.mp4", "static/explainers/ztcf.mp4"],
    ids=["addition", "replacement"],
)
def test_added_or_replaced_asset_loses_the_old_label(site: Path, path: str) -> None:
    record = _legacy_ztcf(site)
    kept = [asset for asset in record["assets"] if asset["path"] != path]
    assets = [*kept, _write(site, path)]
    embed = f'<video src="../{path}"></video>'
    _record(site, record, "ztcf", assets=assets)
    _page(site, f"{embed}\n\n{record['label']}")
    assert any('as "synthetic"' in failure for failure in _failures(site))
    _record(site, record, "ztcf", assets=assets, label=LABEL)
    _page(site, f"{embed}\n\n{LABEL}")
    assert _failures(site) == []


@pytest.mark.parametrize(
    "markup",
    [
        "<span hidden>{label}</span>",
        "<span hidden />{label}",
        '<div style="display: none">\n\n{label}\n\n</div>',
        '<p style="visibility:hidden">{label}</p>',
        "<div hidden><p>note</p>{label}</div>",
        '<span class="visually-hidden">{label}</span>',
        '<span title="> {label}">note</span>',
        "<template>{label}</template>",
        "<script>const note = '{label}';</script>",
        "<video>{label}</video>",
        "<details><summary>More</summary>{label}</details>",
        '::: {.callout-note collapse="true"}\n{label}\n:::',
        # Review 6573909033: no list of hiding styles can be complete.
        '<div style="opacity:calc(0)">{label}</div>',
        '<div style="--amount:0;opacity:var(--amount)">{label}</div>',
        '<div style="transform:scale(0)">{label}</div>',
        '<div style="color:#fff;background-color:#fff">{label}</div>',
        '<div style="opacity:calc(0)">\n\n{label}\n\n</div>',
        '::: {{style="transform:scale(0)"}}\n{label}\n:::',
        '<span style="opacity: 0">{label}</span>',
        '<span style="opacity: 0.0">{label}</span>',
        '<span style="font-size: 0.0em">{label}</span>',
        '<span style="opacity: .00 !important">{label}</span>',
        '<span style="opacity:0%">{label}</span>',
        '<span style="font-size:0.00px">{label}</span>',
        '[{label}]{style="opacity: 0.0"}',
        '<span style="opacity:/**/0.0">{label}</span>',
        '<span style="opacity: -0.5">{label}</span>',
        '<div style="visibility: collapse">{label}</div>',
        '[{label}]{style="visibility:collapse"}',
        '<span style="color: transparent">{label}</span>',
        '<span style="COLOR:Transparent !important">{label}</span>',
        '<span style="-webkit-text-fill-color: transparent">{label}</span>',
        '<span style="color: rgba(0, 0, 0, 0)">{label}</span>',
        '<span style="color: rgb(0 0 0 / 0%)">{label}</span>',
        '<span style="color: #0000">{label}</span>',
        '<span style="color: #ffffff00">{label}</span>',
        '::: {{style="color: transparent"}}\n{label}\n:::',
        '<div class="collapse">{label}</div>',
        "<svg><desc>{label}</desc></svg>",
        "::: {.hidden}\n{label}\n:::",
        '::: {.content-visible when-format="pdf"}\n::: {.note}\n{label}\n:::\n:::',
        "::: {.hidden}\n```{=html}\n<p>{label}</p>\n```\n:::",
        "[{label}]{.hidden}",
        '[{label}]{class="hidden"}',
        '[[{label}](https://example.com)]{style="display:none"}',
        '![](../media/plot.png){fig-alt="{label}"}',
        '[note](https://example.com "{label}")',
        '[note]: https://example.com "{label}"',
        "```{=latex}\n{label}\n```",
        "```{python}\n# {label}\n```",
        '{{< vis-video src="../static/explainers/demo.mp4" alt="{label}" >}}',
        "See ![{label}](../media/plot.png) for details.",
        "See ![{label}][plot] for details.",
        "![{label}](../media/plot.png) ![b](../media/other.png)",
        "| ![{label}](../media/plot.png) |\n|---|",
        '## More {title="{label}"}',
        '## More {#sec-more data-note="{label}"}',
        'Text `code`{title="{label}"}',
        "## {label} {.hidden}",
        "## Aside {.hidden}\n\n{label}",
        "`{label}`{=latex}",
        "`<span hidden>{label}</span>`{=html}",
        "[^note]: {label}",
        '[plot]: https://example.com\n  "{label}"',
        "\\textbf{{label}}",
        "\\begin{comment}\n{label}\n\\end{comment}",
        "`{label}`{.hidden}",
        "{label} {.hidden}\n---",
        "<?php {label} ?>",
        "![a ![{label}](b.png) c](../media/plot.png)",
        "![{label}](../media/plot.png)<!-- note -->",
        "Text.\n\n---\nnote: '{label}'\n---",
        "```{=html}\n<!--\n```\n\n{label}",
        "```{=html}\n<p>{label}</p>",
        "[r]: https://example.org\n<script>\n\n{label}",
    ],
)
def test_label_in_content_that_is_not_displayed_fails(site: Path, markup: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _page(site, f'<video src="../{VIDEO}"></video>\n\n' + markup.replace("{label}", LABEL))
    assert any("does not show the synthetic label" in failure for failure in _failures(site))


FIGURE = (
    '<figure class="explainer-video" id="explainer-demo">\n'
    '<video controls preload="none" width="640">\n'
    '  <source src="../static/explainers/demo.mp4" type="video/mp4">\n'
    '  <track kind="captions" default>\n'
    "</video>\n"
    "<figcaption><strong>Clip</strong> (44 s). {label}, from <code>a.py</code>.</figcaption>\n"
    '<details id="t">\n<summary>Transcript</summary>\n<p>Words.</p>\n</details>\n'
    "</figure>"
)


@pytest.mark.parametrize(
    "markup",
    [
        "{label}",
        "**{label}**",
        "Intro text with `code` (and a note).\n\n{label}",
        "- item\n\n{label}",
        "## Heading {{#sec-clip .unnumbered}}\n\n{label}",
        "## Aside {{.hidden}}\n\nnote\n\n## Shown\n\n{label}",
        "Aside {{.hidden}}\n---\n\nnote\n\nShown\n---\n\n{label}",
        "::: {{.hidden}}\nnote\n:::\n\n{label}",
        "::: {{.callout-note}}\nnote\n:::\n{label}",
        "<div hidden>note</div>\n\n{label}",
        '<link rel="stylesheet" href="x.css">\n\n<script src="x.js"></script>\n\n{label}',
        "<!-- a note -->\n\n{label}",
        "See <https://example.org>.\n\n{label}",
        "```\n<div>\n```\n\n{label}",
        "```{{=html}}\n<div><p>x</p></div>\n```\n\n{label}",
        "```{{=html}}\n" + FIGURE + "\n```",
    ],
)
def test_a_disclosure_in_an_accepted_form_passes(site: Path, markup: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _page(site, f'<video src="../{VIDEO}"></video>\n\n' + markup.format(label=LABEL))
    assert _failures(site) == []


@pytest.mark.parametrize(
    "markup",
    [
        # Readers would see most of these, but source alone cannot show it.
        "<span hidden>note</span> {label}",
        "Synthetic <strong>model output</strong>: demo",
        "::: {{.callout-note}}\n{label}\n:::",
        "::: {{.note}}\n\n{label}\n\n:::",
        "<details open><summary>More</summary>{label}</details>",
        '<span style="opacity: 0.9">{label}</span>',
        '<span style="color: #000">{label}</span>',
        "[{label}]{{.lead}}",
        "{label} {{#sec-clip}}",
        "![{label}](../media/plot.png)",
        "[{label}](https://example.org)",
        "## {label}",
        "> {label}",
        "| {label} |\n|---|",
        "    {label}",
        "`<b>{label}</b>`{{=html}}",
        "<p>{label}</p>",
        "```{{=html}}\n<p>{label}</p>\n```",
        '```{{=html}}\n<figure style="opacity:0"><figcaption>{label}</figcaption></figure>\n```',
        '```{{=html}}\n<figure class="x"><figcaption>{label}</figcaption></figure>\n```',
        '<div class="x">\n\n```{{=html}}\n<figure><figcaption>{label}</figcaption></figure>\n```',
        "<div>\n\n{label}\n\n</div>",
        "<div>\n\n`</div>`\n\n{label}",
        "<div>\n\n\\</div>\n\n{label}",
        "<div>\n\n    </div>\n\n{label}",
        "<div><b></div>\n\n{label}",
        "text\n~~~\n<div>\n~~~\n\n{label}",
        "## Aside {{.hidden}}\n\ntext\n## Not a heading\n\n{label}",
        "\\begin{{comment}}\n\n{label}\n\n\\end{{comment}}",
        "<style>p {{ opacity: 0 }}</style>\n\n{label}",
        "Aside {{.hidden}}\n---\n\n{label}",
        "Aside {{.hidden}}\n===\n\n## Sub\n\n{label}",
    ],
)
def test_a_disclosure_in_any_other_form_fails(site: Path, markup: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _page(site, f'<video src="../{VIDEO}"></video>\n\n' + markup.format(label=LABEL))
    [failure] = _failures(site)
    assert "does not show the synthetic label of record demo" in failure
    assert "in an accepted form: a plain top-level paragraph" in failure


@pytest.mark.parametrize(
    "info",
    [
        "{=html}",
        "{=html5}",
        "{=html4}",
        "{=HTML}",
        "{=Html5}",
        "{ =html }",
        "{=revealjs}",
        "{=s5}",
        "{=slidy}",
        "{=slideous}",
        "{=dzslides}",
    ],
)
@pytest.mark.parametrize("wrapper", ["div hidden", "details"])
def test_a_label_inside_a_raw_wrapper_fails(site: Path, info: str, wrapper: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    closer = wrapper.split()[0]
    body = f"```{info}\n<{wrapper}>\n```\n\n{LABEL}\n\n```{info}\n</{closer}>\n```"
    _page(site, f'<video src="../{VIDEO}"></video>\n\n{body}')
    assert any("does not show the synthetic label" in failure for failure in _failures(site))


@pytest.mark.parametrize(
    "before",
    [
        # Output of code, of another shortcode or of an unread file is unknown.
        "```{python}\nprint('x')\n```",
        "```{r, output='asis'}\ncat('x')\n```",
        "```{=unknown}\nx\n```",
        "```two words\n\n<div hidden>\n\n```",
        "{{< raw-wrapper >}}",
        "Value `{python} opening_tag`.",
        # Pandoc renders this pair of rules, so it is not metadata.
        "text\n\n---\n<div hidden>\n---",
    ],
)
def test_a_label_after_anything_unreadable_fails(site: Path, before: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _page(site, f'<video src="../{VIDEO}"></video>\n\n{before}\n\n{LABEL}')
    assert any("does not show the synthetic label" in failure for failure in _failures(site))


@pytest.mark.parametrize("setting", ["include-before-body: open.html\n", "body-classes: hidden\n"])
def test_a_page_with_an_unread_wrapper_setting_fails(site: Path, setting: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _page(site, f'<video src="../{VIDEO}"></video>\n\n{LABEL}', setting)
    assert any("does not show the synthetic label" in failure for failure in _failures(site))


@pytest.mark.parametrize(
    "before",
    [
        "```{=html5}\n<div><p>Note.</p></div>\n```",
        "```{=html4}\n<div hidden>Note.</div>\n```",
        "```{=latex}\n<div>\n```",
        "```html\n<div hidden>\n```",
        '```{.python filename="a.py"}\n# <div>\n```',
    ],
)
def test_a_label_after_a_readable_block_passes(site: Path, before: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _page(site, f'<video src="../{VIDEO}"></video>\n\n{before}\n\n{LABEL}')
    assert _failures(site) == []


def test_the_generated_explainers_are_in_the_accepted_form() -> None:
    for name in ("ztcf", "drift-vs-control"):
        include = ROOT / "_includes/generated/explainers" / f"{name}.qmd"
        label = gate.LEGACY_EXCEPTIONS[name].label
        [caption] = disclosures(include.read_text(encoding="utf-8"))
        assert label in " ".join(caption.split())
    css = (ROOT / "css/components/explainer-video.css").read_text(encoding="utf-8")
    assert not re.search(r"display:\s*none|visibility|opacity|color:|transform|position", css)


@pytest.mark.parametrize(
    "label",
    [
        "Model output: demo",
        "Non-synthetic demo",
        "Not synthetic",
        "Not  synthetic",
        "non synthetic",
        "Non\u2011synthetic",
        "Not a synthetic clip",
        "This isn't synthetic",
    ],
)
def test_label_must_say_synthetic(site: Path, label: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site), label=label)
    _page(site, f'<video src="../{VIDEO}"></video>\n\n{label}')
    assert any("synthetic" in failure for failure in _failures(site))


@pytest.mark.parametrize(
    "caption",
    [
        "Not synthetic",
        "non-synthetic",
        "NOT  synthetic",
        "**Not** synthetic",
        "Not\\\nsynthetic",
        "Not a <em>synthetic</em>",
        "Not a synthetic",
        "unsynthetic",
    ],
)
def test_denying_the_label_does_not_show_it(site: Path, caption: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site), label="synthetic")
    _page(site, f'<video src="../{VIDEO}"></video>\n\n{caption}')
    assert any("does not show the synthetic label" in failure for failure in _failures(site))


@pytest.mark.parametrize(
    "caption",
    ["synthetic", "A synthetic clip", "Not measured: synthetic", "_synthetic_"],
)
def test_affirming_the_label_shows_it(site: Path, caption: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site), label="synthetic")
    _page(site, f'<video src="../{VIDEO}"></video>\n\n{caption}')
    assert _failures(site) == []


def test_label_whitespace_does_not_matter(site: Path) -> None:
    _record(site, SYNTHETIC, assets=_assets(site), label="Synthetic  model\noutput: demo")
    assert _failures(site) == []


def test_synthetic_record_needs_its_label_and_existing_sources(site: Path) -> None:
    for field in ("label", "sources"):
        record = {key: value for key, value in SYNTHETIC.items() if key != field}
        _record(site, record, assets=_assets(site))
        assert any(field in failure for failure in _failures(site))
    _record(site, SYNTHETIC, assets=_assets(site), sources=["scripts/gone.py"])
    assert any("scripts/gone.py" in failure for failure in _failures(site))


def test_two_records_cannot_share_a_label(site: Path) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    other = _write(site, "static/explainers/other.mp4")
    _record(site, SYNTHETIC, "other", id="other", assets=[other])
    assert any("label is shared" in failure for failure in _failures(site))


def test_draft_page_warns_about_a_label_but_still_needs_a_record(site: Path) -> None:
    _page(site, f'<video src="../{VIDEO}"></video>', "draft: true\n")
    assert _failures(site)
    _record(site, SYNTHETIC, assets=_assets(site))
    report = gate.check_site(site, TODAY)
    assert report.failures == []
    assert len(report.warnings) == 1


@pytest.mark.parametrize(
    "body",
    [
        "![Clip](../media/swing.MP4)",
        "[Download](/media/swing.MP4)",
        "{{< video ../media/swing.MP4 >}}",
        "{{< include /_includes/clip.qmd >}}",
        '<video src="https://example.com/swing.mp4"></video>',
        '<video poster="../media/swing.png"></video>',
        '<video><track src="../media/swing.vtt"></video>',
        "{{< video ../media/gone.mp4 >}}",
    ],
)
def test_media_elsewhere_on_a_page_is_gated(site: Path, body: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    for name in ("swing.MP4", "swing.png", "swing.vtt"):
        _write(site, f"media/{name}")
    _write(site, "_includes/clip.qmd", b"![Clip](/media/swing.MP4)")
    _page(site, body)
    assert _failures(site)


SWING_CLIP = '<video src="../media/swing.mp4"></video>'
UNRECORDED = "media/swing.mp4: no publish record covers this asset"
POSTER = "static/showcase/demo.poster.png"


@pytest.mark.parametrize(
    "block",
    [
        "```{=html}\n{clip}\n```",
        "````{=html}\n{clip}\n````",
        "````` {=html}\n{clip}\n``````",
        "~~~{=html}\n{clip}\n~~~",
        "~~~~ {=html}\n{clip}\n~~~~",
        "```{=html5}\n{clip}\n```",
        "```\n\n{clip}",
        "~~~\n```\n~~~\n\n{clip}\n\n```\ncode\n```",
        "````\n```\n````\n\n{clip}",
        "```not a fence``` here.\n\n{clip}",
        "    ```\n\n{clip}\n\n```\ncode\n```",
        "- item\n\n  ```\n- item\n  {clip}\n```",
        "text\n~~~\n{clip}\n~~~",
        "<!--\n```\n-->\n\n{clip}\n\n```\ncode\n```",
        "<pre>\n```\n</pre>\n\n{clip}\n\n```\ncode\n```",
    ],
)
def test_video_that_reaches_the_page_needs_a_record(site: Path, block: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _write(site, "media/swing.mp4")
    _page(
        site,
        f'<video src="../{VIDEO}"></video>\n\n{LABEL}\n\n' + block.replace("{clip}", SWING_CLIP),
    )
    assert _failures(site) == [UNRECORDED]


@pytest.mark.parametrize(
    "block",
    [
        "```html\n{clip}\n```",
        "````markdown\n```{=html}\n{clip}\n```\n````",
        "~~~html\n{clip}\n~~~",
        "```\n{clip}\n```",
        "````\n{clip}\n````",
    ],
)
def test_video_in_a_literal_code_example_is_ignored(site: Path, block: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _write(site, "media/swing.mp4")
    _page(
        site,
        f'<video src="../{VIDEO}"></video>\n\n{LABEL}\n\n' + block.replace("{clip}", SWING_CLIP),
    )
    assert _failures(site) == []


@pytest.mark.parametrize("ticks", ["```", "````"])
def test_recorded_video_in_a_raw_block_needs_its_label(site: Path, ticks: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _page(site, f'{ticks}{{=html}}\n<video src="../{VIDEO}"></video>\n{ticks}')
    assert any("does not show the synthetic label" in failure for failure in _failures(site))


@pytest.mark.parametrize(
    "markup",
    [
        "![Demo]({url})",
        '![Demo](<{url}> "Poster")',
        "![Demo][poster]\n\n[poster]: {url}",
        "![poster][]\n\n[poster]: {url}",
        "![poster]\n\n[poster]: {url}",
        '<img src="{url}" alt="Demo">',
        "<img alt=Demo src={url}>",
        '<picture><source srcset="{url} 2x"><img src="x.png"></picture>',
        "[Poster]({url})",
        "![Demo](/static/showcase/demo.poster.png)",
        "![Demo](https://affinedrift.com/static/showcase/demo.poster.png)",
        "![Demo](../static/showcase/demo%2Eposter.png)",
        "![Demo](../static/showcase/demo\\.poster\\.png)",
    ],
)
def test_a_showcase_image_needs_its_label(site: Path, markup: str) -> None:
    assets = [*_assets(site), _write(site, POSTER)]
    _record(site, SYNTHETIC, assets=assets)
    embed = markup.replace("{url}", f"../{POSTER}")
    _page(site, embed)
    assert any("does not show the synthetic label" in failure for failure in _failures(site))
    _page(site, f"{embed}\n\n{LABEL}")
    assert _failures(site) == []


def test_ordinary_images_stay_out_of_scope(site: Path) -> None:
    _record(site, SYNTHETIC, assets=[*_assets(site), _write(site, POSTER)])
    _write(site, "media/demo.poster.png")
    _page(site, '![Plot](../media/demo.poster.png)\n\n<img src="../media/other.png">')
    assert _failures(site) == []


@pytest.mark.parametrize(
    "markup",
    [
        "[More][{label}]\n\n[{label}]: https://example.org",
        "[More][{label}]",
        "[More **now**][{label}]\n\n[{label}]: https://example.org",
        "Text[^{label}].\n\n[^{label}]: A note.",
    ],
)
def test_a_reference_identifier_is_not_displayed(site: Path, markup: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _page(site, f'<video src="../{VIDEO}"></video>\n\n' + markup.replace("{label}", LABEL))
    assert any("does not show the synthetic label" in failure for failure in _failures(site))


@pytest.mark.parametrize(
    "markup", ["(@synthetic) A list item.", "See [@synthetic].", "See @synthetic for details."]
)
def test_a_citation_or_list_key_is_not_displayed(site: Path, markup: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site), label="synthetic")
    _page(site, f'<video src="../{VIDEO}"></video>\n\n{markup}')
    assert any("does not show the synthetic label" in failure for failure in _failures(site))


@pytest.mark.parametrize(
    "link",
    [
        "[Download](../media/swing.mp4)",
        "[Download](../media/swing%2Emp4)",
        "[Download](../media/swing%2emp4)",
        "[Download](../media/swing%2E%6D%70%34)",
        "[Download](../media/swing&period;mp4)",
        "[Download](../media/swing&#46;mp4)",
        "[Download](../media/swing\\.mp4)",
        "[Download](../media%2Fswing%2Emp4?raw#t)",
        "[Download][clip]\n\n[clip]: ../media/swing%2Emp4",
        '<a href="../media/swing%2Emp4">Download</a>',
        '<div data-clip="../media/swing%2Emp4"></div>',
    ],
)
def test_an_encoded_video_link_needs_a_record(site: Path, link: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _write(site, "media/swing.mp4")
    _page(site, f'<video src="../{VIDEO}"></video>\n\n{LABEL}\n\n{link}')
    assert UNRECORDED in _failures(site)


def test_a_twice_encoded_video_link_fails_closed(site: Path) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _write(site, "media/swing.mp4")
    _page(site, f"{LABEL}\n\n[Download](../media/swing%252Emp4)")
    assert any("cannot be checked" in failure for failure in _failures(site))


@pytest.mark.parametrize(
    "tag",
    [
        '<video poster="{png}" src="{clip}"></video>',
        '<video src="{clip}" poster="{png}"></video>',
        "<video\n  poster='{png}'\n  src='{clip}'></video>",
        "<video poster={png} src={clip}></video>",
        '<video poster="{png}"src="{clip}"></video>',
        '<video title="a > b" poster="{png}" src="{clip}"></video>',
        '<video src="{clip}" title="a > b" poster="{png}"></video>',
        '<video><source type="video/mp4" src="{clip}"></video>\n<video poster="{png}"></video>',
        '<video src="{clip}"><track captions="{png}" src="{clip}"></video>',
    ],
)
def test_each_media_attribute_is_checked(site: Path, tag: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _write(site, "media/swing.png")
    _page(site, tag.format(png="../media/swing.png", clip=f"../{VIDEO}") + f"\n\n{LABEL}")
    assert _failures(site) == [UNRECORDED.replace("swing.mp4", "swing.png")]


@pytest.mark.parametrize(
    "tag",
    [
        '<video title="a > b" src="../media/swing.png"></video>',
        '<video title=it\'s src="../media/swing.png"></video>',
        '<video/src="../media/swing.png"></video>',
    ],
)
def test_a_source_after_an_awkward_attribute_is_checked(site: Path, tag: str) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _write(site, "media/swing.png")
    _page(site, f"{tag}\n\n{LABEL}")
    assert UNRECORDED.replace("swing.mp4", "swing.png") in _failures(site)


def test_unembedded_published_files_are_gated(site: Path) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    _write(site, "static/explainers/swing-plot.png")
    _write(site, "extra/deep/clip.webm")
    assert _failures(site) == [
        "extra/deep/clip.webm: no publish record covers this asset",
        "static/explainers/swing-plot.png: no publish record covers this asset",
    ]


def test_cli_reports_failure_and_success(site: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    assert gate.main(["--root", str(site)]) == 1
    assert VIDEO in caplog.text
    _record(site, SYNTHETIC, assets=_assets(site))
    assert gate.main(["--root", str(site)]) == 0


@pytest.mark.parametrize("config", [None, "[", "project: {render: []}", "project: {resources: 3}"])
def test_unreadable_site_configuration_fails(site: Path, config: str | None) -> None:
    _record(site, SYNTHETIC, assets=_assets(site))
    (site / "_quarto.yml").unlink()
    if config is not None:
        (site / "_quarto.yml").write_text(config, encoding="utf-8")
    assert gate.main(["--root", str(site)]) == 1


def test_current_site_passes_and_fails_when_a_real_record_is_removed(tmp_path: Path) -> None:
    assert gate.check_site(ROOT, date.today()).failures == []
    shutil.copy(ROOT / "_quarto.yml", tmp_path)
    shutil.copytree(ROOT / "static/explainers", tmp_path / "static/explainers")
    _page(tmp_path, "No media here.")
    assert any("static/explainers/ztcf.mp4" in failure for failure in _failures(tmp_path))


def test_only_the_two_existing_explainers_keep_their_old_label() -> None:
    """New assets must say "synthetic"; do not add to this set."""
    assert set(gate.LEGACY_EXCEPTIONS) == {"drift-vs-control", "ztcf"}


def _steps(workflow: str, job: str) -> list[str]:
    """Return the command or action name of each step in a workflow job."""
    text = (ROOT / ".github/workflows" / workflow).read_text(encoding="utf-8")
    steps = yaml.safe_load(text)["jobs"][job]["steps"]
    return [str(step.get("run") or step.get("uses")) for step in steps]


def test_gate_blocks_pull_requests_and_runs_before_the_deploy_render() -> None:
    command = "python3 scripts/check_showcase_publish_gate.py"
    assert command in _steps("ci-standard.yml", "static-checks")
    deploy = _steps("deploy-website.yml", "build")
    render = [
        i for i, step in enumerate(deploy) if step.startswith("quarto-dev/quarto-actions/render")
    ]
    assert render and deploy.index(command) < render[0]
