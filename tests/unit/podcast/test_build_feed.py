"""The podcast feed builder renders approved episodes only, byte-identically (#6274)."""

import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import jsonschema
import pytest
import yaml
from defusedxml import ElementTree

from scripts.podcast import build_feed
from scripts.podcast.build_feed import ALLOWLIST, FEED, MANIFEST
from src.tools.podcast.allowlist import AllowlistError, SourceAllowlist
from src.tools.podcast.feed import (
    Channel,
    Episode,
    FeedError,
    load_episodes,
    render_feed,
)

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]
ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
SOURCE = "https://affinedrift.com/articles/putting-roll-models.html"
GUID = "urn:affinedrift:podcast:ep001-upstreamdrift-putting-core"


@pytest.fixture
def allowlist() -> SourceAllowlist:
    return SourceAllowlist(
        site_paths=frozenset({"/articles/putting-roll-models.html"}),
        repo_revisions=frozenset(),
        repo_files=frozenset(),
        repo_directories=(),
    )


@pytest.fixture
def channel() -> Channel:
    return Channel(
        title="AffineDrift Daily",
        link="https://affinedrift.com",
        description="Daily lessons in golf mechanics and multibody dynamics.",
        author="AffineDrift",
        category="Science",
        image="https://affinedrift.com/podcast/cover.png",
    )


def _episode(**overrides: object) -> Episode:
    base = Episode(
        lesson_id="ep001-upstreamdrift-putting-core",
        guid=GUID,
        title="Putting Roll Models",
        description="Why one shared putting core beats eleven private copies.",
        published=date(2026, 12, 22),
        source_rev="e407c4b0fa7b02fb3654ab62e4bb1ae4abad74f9",
        recipe_version="r1",
        series="affinedrift",
        learning_objective="Explain the shared putting core.",
        recall_question="What does one putting core replace?",
        sources=(SOURCE,),
        show_notes=(("Putting roll models", SOURCE),),
        review_status="approved",
        audio_url="https://cdn.affinedrift.com/ep001.mp3",
        audio_bytes=4_200_000,
        duration_seconds=612,
    )
    return replace(base, **overrides)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "path",
    [
        "channel/title",
        "channel/link",
        "channel/description",
        "channel/lastBuildDate",
        "channel/item/title",
        "channel/item/description",
        "channel/item/pubDate",
        "channel/item/guid",
        "channel/item/enclosure",
    ],
)
def test_approved_episode_renders_required_rss_tags(
    allowlist: SourceAllowlist, channel: Channel, path: str
) -> None:
    root = ElementTree.fromstring(render_feed([_episode()], allowlist, channel))
    assert root.tag == "rss"
    assert root.get("version") == "2.0"
    assert root.find(path) is not None, path


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("channel/" + ITUNES + "author", "AffineDrift"),
        ("channel/" + ITUNES + "category", None),
        ("channel/" + ITUNES + "explicit", "false"),
        ("channel/item/" + ITUNES + "duration", "10:12"),
    ],
)
def test_approved_episode_renders_required_itunes_tags(
    allowlist: SourceAllowlist, channel: Channel, path: str, expected: str | None
) -> None:
    root = ElementTree.fromstring(render_feed([_episode()], allowlist, channel))
    node = root.find(path)
    assert node is not None, path
    image = root.find("channel/" + ITUNES + "image")
    assert image is not None
    assert image.get("href") == channel.image
    assert root.find("channel/" + ITUNES + "category").get("text") == "Science"
    if expected is not None:
        assert node.text == expected


def test_enclosure_and_guid_carry_the_documented_attributes(
    allowlist: SourceAllowlist, channel: Channel
) -> None:
    root = ElementTree.fromstring(render_feed([_episode()], allowlist, channel))
    enclosure = root.find("channel/item/enclosure")
    assert enclosure is not None
    assert enclosure.get("url") == "https://cdn.affinedrift.com/ep001.mp3"
    assert enclosure.get("length") == "4200000"
    assert enclosure.get("type") == "audio/mpeg"
    guid = root.find("channel/item/guid")
    assert guid is not None
    assert guid.get("isPermaLink") == "false"
    assert guid.text == GUID


def test_draft_episode_is_not_rendered(allowlist: SourceAllowlist, channel: Channel) -> None:
    draft = _episode(
        lesson_id="ep002-draft",
        guid="urn:affinedrift:podcast:ep002-draft",
        title="Unpublished",
        review_status="draft",
        audio_url=None,
        audio_bytes=None,
        duration_seconds=None,
    )
    root = ElementTree.fromstring(render_feed([_episode(), draft], allowlist, channel))
    titles = [item.findtext("title") for item in root.findall("channel/item")]
    assert titles == ["Putting Roll Models"]
    assert "Unpublished" not in render_feed([_episode(), draft], allowlist, channel)


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"audio_url": None}, "audio_url"),
        ({"audio_url": ""}, "audio_url"),
        ({"audio_bytes": None}, "audio_bytes"),
        ({"audio_bytes": 0}, "audio_bytes"),
        ({"duration_seconds": None}, "duration_seconds"),
        ({"duration_seconds": 0}, "duration_seconds"),
    ],
)
def test_approved_episode_without_audio_fails_closed(
    allowlist: SourceAllowlist, channel: Channel, overrides: dict[str, object], reason: str
) -> None:
    with pytest.raises(FeedError, match=reason):
        render_feed([_episode(**overrides)], allowlist, channel)


def test_guid_survives_a_title_correction(allowlist: SourceAllowlist, channel: Channel) -> None:
    before = ElementTree.fromstring(render_feed([_episode()], allowlist, channel))
    after = ElementTree.fromstring(
        render_feed([_episode(title="Putting Roll Models, corrected")], allowlist, channel)
    )
    assert before.findtext("channel/item/guid") == after.findtext("channel/item/guid") == GUID


def test_guid_must_be_derived_from_the_lesson_id() -> None:
    with pytest.raises(FeedError, match="guid"):
        _episode(guid="urn:affinedrift:podcast:ep999-other")


@pytest.mark.parametrize("status", ["", "Approved", "published"])
def test_unknown_review_status_is_refused(status: str) -> None:
    with pytest.raises(FeedError, match="review_status"):
        _episode(review_status=status)


def test_non_allowlisted_source_fails_closed(allowlist: SourceAllowlist, channel: Channel) -> None:
    with pytest.raises(AllowlistError):
        render_feed(
            [_episode(sources=("https://affinedrift.com/articles/private.html",))],
            allowlist,
            channel,
        )


def test_rebuilding_an_unchanged_manifest_is_byte_identical(
    allowlist: SourceAllowlist, channel: Channel
) -> None:
    episodes = [_episode()]
    assert render_feed(episodes, allowlist, channel) == render_feed(episodes, allowlist, channel)


def test_items_are_ordered_by_published_then_lesson_id(
    allowlist: SourceAllowlist, channel: Channel
) -> None:
    episodes = [
        _episode(
            lesson_id=lesson_id,
            guid=f"urn:affinedrift:podcast:{lesson_id}",
            title=lesson_id,
            published=date(2026, 12, day),
        )
        for lesson_id, day in (("ep003", 23), ("ep002", 22), ("ep001", 22))
    ]
    root = ElementTree.fromstring(render_feed(episodes, allowlist, channel))
    titles = [item.findtext("title") for item in root.findall("channel/item")]
    assert titles == ["ep001", "ep002", "ep003"]


def test_non_allowlisted_show_note_fails_closed(
    allowlist: SourceAllowlist, channel: Channel
) -> None:
    private = "https://affinedrift.com/articles/private.html"
    with pytest.raises(AllowlistError):
        render_feed([_episode(show_notes=(("Private", private),))], allowlist, channel)


def test_draft_with_non_allowlisted_source_fails_closed(
    allowlist: SourceAllowlist, channel: Channel
) -> None:
    draft = _episode(
        review_status="draft", sources=("https://affinedrift.com/articles/private.html",)
    )
    with pytest.raises(AllowlistError):
        render_feed([draft], allowlist, channel)


@pytest.mark.parametrize(("content", "expected"), [(None, 0), ("stale", 1)])
def test_check_mode_exit_code_reports_staleness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, content: str | None, expected: int
) -> None:
    feed = tmp_path / "feed.xml"
    feed.write_text(content or FEED.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(build_feed, "FEED", feed)
    assert build_feed.main(["--check"]) == expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        "- title: missing every required field\n",
        "not-a-list\n",
    ],
)
def test_malformed_manifest_is_refused(tmp_path: Path, text: str) -> None:
    path = tmp_path / "episodes.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(FeedError):
        load_episodes(path)


def test_committed_manifest_matches_the_episode_schema() -> None:
    schema = json.loads((ROOT / "schemas/podcast-episode.schema.json").read_text(encoding="utf-8"))
    episodes = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    assert isinstance(episodes, list) and episodes
    # YAML resolves an unquoted date to `datetime.date`; the schema describes the JSON form.
    for entry in episodes:
        if isinstance(entry.get("published"), date):
            entry["published"] = entry["published"].isoformat()
    jsonschema.validate(episodes, schema)
    assert load_episodes(MANIFEST)


def test_committed_feed_is_current() -> None:
    from src.tools.podcast.allowlist import load_allowlist

    rendered = render_feed(load_episodes(MANIFEST), load_allowlist(ALLOWLIST))
    assert FEED.read_text(encoding="utf-8") == rendered
    ElementTree.fromstring(rendered)


def test_feed_is_published_as_a_quarto_resource() -> None:
    config = (ROOT / "_quarto.yml").read_text(encoding="utf-8")
    assert "    - podcast/feed.xml\n" in config, "an unlisted feed.xml is never served"
