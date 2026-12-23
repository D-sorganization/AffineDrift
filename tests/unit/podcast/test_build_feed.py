"""The podcast feed is Apple-compliant, deterministic, and approval-gated (#6274)."""

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
import yaml
from defusedxml import ElementTree
from PIL import Image

from scripts.podcast.allowlist import AllowlistError, load_allowlist
from scripts.podcast.build_feed import ManifestError, build_feed, load_manifest, main

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]
ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
ALLOWLIST = load_allowlist(ROOT / "podcast/allowlist.yaml")


def _episode(number: int = 1, **changes: Any) -> dict[str, Any]:
    lesson_id = f"ep{number:03d}-test-lesson"
    return {
        "lesson_id": lesson_id,
        "guid": f"affinedrift.com:podcast:{lesson_id}",
        "title": "Drift & Control",
        "learning_objective": "Separate drift from control.",
        "recall_question": "Is drift < control?",
        "source_rev": sorted(ALLOWLIST.repo_revisions)[0],
        "recipe_version": "1.0.0",
        "sources": ["https://affinedrift.com/articles/putting-roll-models.html"],
        "show_notes_links": ["https://affinedrift.com/articles/putting-roll-models.html"],
        "review_status": "approved",
        "published_at": f"2026-12-{number:02d}T12:00:00Z",
        "audio_url": f"https://media.example.com/{lesson_id}.mp3",
        "audio_bytes": 1234,
        "duration_seconds": 600,
    } | changes


def _manifest(*episodes: dict[str, Any]) -> dict[str, Any]:
    return {"schema_version": 1, "episodes": list(episodes)}


def _channel(manifest: dict[str, Any]) -> Any:
    channel = ElementTree.fromstring(build_feed(manifest, ALLOWLIST)).find("channel")
    assert channel is not None
    return channel


def test_feed_has_required_rss_and_apple_tags() -> None:
    channel = _channel(_manifest(_episode()))
    for tag in ("title", "link", "description", "language", f"{ITUNES}author"):
        assert channel.findtext(tag), tag
    assert channel.findtext(f"{ITUNES}explicit") == "false"
    assert channel.find(f"{ITUNES}category").get("text")
    assert channel.find(f"{ITUNES}image").get("href").startswith("https://affinedrift.com/")

    item = channel.find("item")
    assert item.findtext("title") == "Drift & Control"
    assert "Is drift < control?" in item.findtext("description")
    assert item.find("enclosure").attrib == {
        "url": "https://media.example.com/ep001-test-lesson.mp3",
        "length": "1234",
        "type": "audio/mpeg",
    }
    assert item.findtext(f"{ITUNES}duration") == "600"
    assert item.findtext(f"{ITUNES}explicit") == "false"
    assert item.findtext("pubDate") == "Tue, 01 Dec 2026 12:00:00 GMT"
    assert item.find("guid").attrib == {"isPermaLink": "false"}


def test_only_approved_episodes_render_newest_first() -> None:
    channel = _channel(_manifest(_episode(1), _episode(2, review_status="draft"), _episode(3)))
    assert [item.findtext("guid") for item in channel.findall("item")] == [
        "affinedrift.com:podcast:ep003-test-lesson",
        "affinedrift.com:podcast:ep001-test-lesson",
    ]


def test_rebuild_is_identical_and_corrections_keep_the_guid() -> None:
    manifest = _manifest(_episode(1), _episode(2))
    before = deepcopy(manifest)
    first = build_feed(manifest, ALLOWLIST)
    assert build_feed(manifest, ALLOWLIST) == first
    assert manifest == before
    assert build_feed(_manifest(_episode(2), _episode(1)), ALLOWLIST) == first

    corrected = _episode(1, title="Corrected", audio_bytes=99, recipe_version="1.0.1")
    guid = _channel(_manifest(corrected)).find("item").findtext("guid")
    assert guid == "affinedrift.com:podcast:ep001-test-lesson"


@pytest.mark.parametrize(
    "changes",
    [
        {"audio_url": ""},
        {"audio_url": None},
        {"audio_url": "http://media.example.com/a.mp3"},
        {"audio_bytes": 0},
        {"audio_bytes": None},
        {"duration_seconds": 0},
        {"published_at": None},
        {"published_at": "2026-02-30T12:00:00Z"},
        {"guid": "affinedrift.com:podcast:changed"},
        {"review_status": "published"},
        {"source_rev": "main"},
        {"title": ""},
        {"title": "bad\x00title"},
        {"unexpected": "field"},
    ],
)
def test_invalid_approved_episode_is_refused(changes: dict[str, Any]) -> None:
    with pytest.raises(ManifestError):
        build_feed(_manifest(_episode(**changes)), ALLOWLIST)


def test_duplicate_lessons_are_refused() -> None:
    with pytest.raises(ManifestError, match="duplicate"):
        build_feed(_manifest(_episode(), _episode()), ALLOWLIST)


@pytest.mark.parametrize("field", ["sources", "show_notes_links"])
@pytest.mark.parametrize("status", ["draft", "approved"])
def test_unlisted_links_fail_closed(field: str, status: str) -> None:
    episode = _episode(review_status=status) | {field: ["https://example.com/private"]}
    with pytest.raises(AllowlistError):
        build_feed(_manifest(episode), ALLOWLIST)


def test_repo_source_must_match_the_episode_revision() -> None:
    rev = sorted(ALLOWLIST.repo_revisions)[0]
    source = f"https://github.com/D-sorganization/UpstreamDrift/blob/{rev}/README.md"
    build_feed(_manifest(_episode(sources=[source])), ALLOWLIST)
    with pytest.raises(ManifestError, match="source_rev"):
        build_feed(_manifest(_episode(sources=[source], source_rev="b" * 40)), ALLOWLIST)


def test_failed_build_leaves_the_published_feed_untouched(tmp_path: Path) -> None:
    manifest, output = tmp_path / "episodes.yaml", tmp_path / "feed.xml"
    manifest.write_text(yaml.safe_dump(_manifest(_episode())), encoding="utf-8")
    args = ["--manifest", str(manifest), "--output", str(output)]
    assert main([*args, "--check"]) == 1
    assert main(args) == 0
    assert main([*args, "--check"]) == 0

    published = output.read_bytes()
    manifest.write_text(yaml.safe_dump(_manifest(_episode(audio_bytes=0))), encoding="utf-8")
    assert main(args) == 1
    assert output.read_bytes() == published


def test_committed_feed_is_current_and_deployed() -> None:
    xml = build_feed(load_manifest(ROOT / "podcast/episodes.yaml"), ALLOWLIST)
    assert (ROOT / "podcast/feed.xml").read_text(encoding="utf-8") == xml
    resources = yaml.safe_load((ROOT / "_quarto.yml").read_text(encoding="utf-8"))["project"][
        "resources"
    ]
    assert {"podcast/feed.xml", "podcast/cover.png"} <= set(resources)
    with Image.open(ROOT / "podcast/cover.png") as cover:
        assert cover.mode == "RGB"
        assert cover.width == cover.height
        assert 1400 <= cover.width <= 3000
