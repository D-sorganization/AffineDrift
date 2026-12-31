"""Private showcase preview contracts. No rendered site or publication records required."""

from pathlib import Path

import pytest
import yaml
from bs4 import BeautifulSoup

from scripts.generate_explainer_videos import render_include, render_vtt
from tests import showcase_preview_6426 as preview


@pytest.mark.parametrize("upgraded", [False, True])
def test_synthetic_only_and_unlisted(upgraded: bool) -> None:
    """Both comparisons stay visibly synthetic with the publication hold intact."""
    _, metadata, body = preview.page(upgraded).split("---", 2)
    front = yaml.safe_load(metadata)
    assert front["draft"] is True and front["listing"] is False
    assert "Owner sign-off required" in body
    for clip in preview.CLIPS.values():
        assert f"Synthetic · {clip.title}" in BeautifulSoup(body, "html.parser").get_text()
        if not upgraded:
            assert render_include(clip) in body


def test_gallery_keeps_the_player_and_adds_a_text_equivalent() -> None:
    """Check each poster, source, caption track, transcript and exact plot alternative."""
    page = BeautifulSoup(preview.page(True), "html.parser")
    ids = [element["id"] for element in page.select("[id]")]
    assert len(ids) == len(set(ids))
    cards = page.select(".showcase-gallery article")
    assert len(cards) == 2
    expected = [[0, 6, 8, 6, 0], [0, 6, 0, 6, 0]]
    for clip, card, heights in zip(preview.CLIPS.values(), cards, expected, strict=True):
        original = BeautifulSoup(render_include(clip), "html.parser").video
        video = card.video
        assert card.find(id=video["aria-labelledby"]).text == clip.title
        assert video["preload"] == "none" and video["poster"] == original["poster"]
        assert {"playsinline", "controls"} <= video.attrs.keys()
        assert not {"autoplay", "loop", "muted"} & video.attrs.keys()
        assert video.select("source, track") == original.select("source, track")
        transcript = card.find("details", id=video["aria-describedby"])
        assert [s["aria-label"] for s in card.select("summary")] == [
            f"Transcript for {clip.title}",
            f"Data Table for {clip.title}",
        ]
        assert [p.text for p in transcript.select("p")] == [cue.text for cue in clip.cues]
        assert all(cue.text in render_vtt(clip) for cue in clip.cues)
        table = card.table
        assert clip.title in table.caption.text
        assert [th.text for th in table.select("th[scope=col]")] == ["Time (s)", "Height (cm)"]
        assert [int(th.text) for th in table.select("th[scope=row]")] == [0, 2, 4, 6, 8]
        assert [int(td.text) for td in table.select("td")] == heights
        assert [int(r["value"]) for r in card.select('input[type="radio"]')] == list(range(0, 9, 2))
        assert len(card.select("input[checked]")) == 1
        assert int(card.select_one("input[checked]")["value"]) == clip.poster_time
        for label, second, height in zip(card.select("label"), preview.TIMES, heights, strict=True):
            assert label.b.text == f"{height} cm"
            assert label.input["aria-label"] == f"{second} seconds, {height} centimeters"


def test_preview_refuses_site_paths_and_existing_directories() -> None:
    """Fail before encoding or writing over any checkout content."""
    with pytest.raises(ValueError, match="outside"):
        preview.build(preview.ROOT / "_site" / "gallery")
    with pytest.raises(FileExistsError):
        preview.build(preview.ROOT.parent)


def test_quarto_version_is_pinned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A version mismatch must stop before creating even the preview directory."""
    monkeypatch.setattr(preview.shutil, "which", lambda tool: "quarto")
    monkeypatch.setattr(preview, "encode", lambda *args: pytest.fail("unverified encode"))
    monkeypatch.setattr(preview.subprocess, "check_output", lambda *args, **kw: "0.0.0")
    with pytest.raises(RuntimeError, match="Quarto"):
        preview.build(tmp_path / "wrong-version")
    assert not (tmp_path / "wrong-version").exists()
