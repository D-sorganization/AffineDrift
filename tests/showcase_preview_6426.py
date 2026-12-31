"""Build two local-only Quarto pages from identical synthetic explainer inputs (#6426)."""

from __future__ import annotations

import argparse
import shutil
import subprocess
from functools import partial
from html import escape
from pathlib import Path
from typing import Any

import numpy as np
from bs4 import BeautifulSoup

from scripts.bundle_css import bundle
from scripts.explainer_scenes import Cue, Explainer
from scripts.generate_explainer_videos import asset_path, encode, render_include, render_vtt

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(__file__).resolve().relative_to(ROOT).as_posix()
TIMES = range(0, 9, 2)


def _height(t: float, peaks: int) -> float:
    phase = (t * peaks / 8) % 1
    return (8 if peaks == 1 else 6) * 4 * phase * (1 - phase)


def _paint(ax: Any, t: float, *, peaks: int) -> None:
    """Use the same height function for the film, poster, scrubber and table."""
    ink, tint = ("#135580", "#eaf4fa") if peaks == 1 else ("#963e22", "#fcf0e6")
    ax.figure.set_facecolor(tint)
    ax.set_position((0, 0, 1, 1))
    ax.set_aspect("auto")
    # Leave the lower third clear for native controls and captions on a phone.
    ax.set(xlim=(-1.45, 8.8), ylim=(-6.5, 12))
    for y in (0, 4, 8):
        ax.hlines(y, 0, 8, color=ink, alpha=0.25, linewidth=1)
        ax.text(-0.24, y, f"{y} cm", color=ink, ha="right", va="center", size=16)
    for x in TIMES:
        ax.vlines(x, 0, 8, color=ink, alpha=0.12, linewidth=1)
        ax.text(x, 9.4, f"{x} s", color=ink, ha="center", size=16)
    x = np.linspace(0, 8, 161)
    y = np.array([_height(value, peaks) for value in x])
    ax.fill_between(x, 0, y, color=ink, alpha=0.08)
    ax.plot(x, y, color=ink, linewidth=2.5, linestyle="--", alpha=0.78)
    ax.plot(x[x <= t], y[x <= t], color=ink, linewidth=4)
    height = _height(t, peaks)
    ax.vlines(t, 0, height, color=ink, linewidth=1.6, linestyle=":")
    ax.scatter(t, height, s=950, color=ink, alpha=0.13, zorder=3)
    ax.scatter(t, height, s=280, color=ink, edgecolors="white", linewidths=2, zorder=4)


def _clip(peaks: int, title: str, start: str, finish: str) -> Explainer:
    return Explainer(
        id=f"arc-{peaks}",
        title=title,
        duration=8,
        cues=(Cue(0, 4, start), Cue(4, 8, finish)),
        sources=(SOURCE,),
        paint=partial(_paint, peaks=peaks),
        poster_time=4 if peaks == 1 else 6,
    )


CLIPS = {
    peaks: _clip(peaks, title, start, finish)
    for peaks, title, start, finish in (
        (1, "One High Arc", "The blue dot rises from zero to 8 cm.", "It falls back to zero."),
        (
            2,
            "Two Low Arcs",
            "The orange dot reaches 6 cm and returns to zero.",
            "It repeats the arc.",
        ),
    )
}


def _card(peaks: int, clip: Explainer) -> str:
    """Keep the original captioned player and its matching disclosure together."""
    embed = BeautifulSoup(render_include(clip), "html.parser")
    title_id = f"{clip.id}-name"
    title = escape(clip.title)
    embed.video["aria-labelledby"] = title_id
    embed.summary["aria-label"] = f"Transcript for {clip.title}"
    samples, rows = [], []
    for second in TIMES:
        value = int(_height(second, peaks))
        checked = " checked" if second == clip.poster_time else ""
        samples.append(f"""<label style="--height: {value}">
<input type="radio" name="{clip.id}" value="{second}"{checked}
 aria-label="{second} seconds, {value} centimeters">
<span>{second} s</span><b aria-hidden="true">{value} cm</b>
</label>""")
        rows.append(f'<tr><th scope="row">{second}</th><td>{value}</td></tr>')
    return f"""<article aria-labelledby="{title_id}">
<h2><span>Synthetic · </span><strong id="{title_id}">{title}</strong></h2>
<figure class="explainer-video">
{embed.video}
<figcaption>{clip.duration} seconds · English captions</figcaption>
</figure>
<div class="sample-plot" role="radiogroup" aria-label="Height by Time for {title}">
<strong>Height</strong>
<div class="sample-times">{"".join(samples)}</div>
</div>
{embed.details}
<details>
<summary aria-label="Data Table for {title}">Data Table</summary>
<table>
<caption>{title} · Height by Time</caption>
<thead><tr><th scope="col">Time (s)</th><th scope="col">Height (cm)</th></tr></thead>
<tbody>{"".join(rows)}</tbody>
</table>
</details>
</article>"""


def page(upgraded: bool) -> str:
    """Use the current generated includes as the comparison baseline."""
    if upgraded:
        intro = "Select a time below each clip to compare the dots’ heights."
        cards = "\n".join(_card(peaks, clip) for peaks, clip in CLIPS.items())
        body = f"""```{{=html}}
<div class="showcase-gallery">
{cards}
</div>
<small>Generated from <code>{SOURCE}</code></small>
```"""
    else:
        intro = "Follow the dot and compare its height every two seconds."
        body = "\n\n".join(f"Synthetic · {c.title}\n\n{render_include(c)}" for c in CLIPS.values())
    return f"""---
title: "Motion Gallery"
draft: true
listing: false
page-layout: full
{"css: ../gallery.css" if upgraded else ""}
---

:::: {{.motion-preview}}
Private preview · Owner sign-off required

# Motion Gallery

{intro}

{body}

::::
"""


def build(destination: Path) -> None:
    """Render only to a fresh folder outside the checkout. No site config is modified."""
    root = destination.resolve()
    if root.is_relative_to(ROOT):
        raise ValueError("Choose a new directory outside the checkout")
    if root.exists():
        raise FileExistsError(root)
    quarto = shutil.which("quarto")
    version = (ROOT / ".quarto-version").read_text(encoding="utf-8").strip()
    if not quarto or subprocess.check_output([quarto, "--version"], text=True).strip() != version:
        raise RuntimeError(f"This fixture needs Quarto {version}")
    root.mkdir()
    (root / "pages").mkdir()
    for clip in CLIPS.values():
        encode(clip, root)
        (root / asset_path(clip, "captions")).write_text(render_vtt(clip), encoding="utf-8")
    (root / "styles.css").write_text(bundle(ROOT / "styles.css", ROOT), encoding="utf-8")
    shutil.copy(ROOT / "tests/fixtures/showcase_6426/css/gallery.css", root)
    shutil.copy(ROOT / "custom.scss", root)
    shutil.copytree(ROOT / "fonts", root / "fonts")
    for name in ("before", "after"):
        (root / "pages" / f"{name}.qmd").write_text(page(name == "after"), encoding="utf-8")
    (root / "_quarto.yml").write_text(
        """project:
  type: default
  render: [pages/before.qmd, pages/after.qmd]
format:
  html:
    theme: [cosmo, custom.scss]
    css: [styles.css]
    toc: false
    anchor-sections: false
""",
        encoding="utf-8",
    )
    subprocess.run([quarto, "render", "--to", "html", "--no-execute"], cwd=root, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
