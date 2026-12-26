"""Queued episodes release one per day, alternating series, never early (#6275)."""

from datetime import date, timedelta
from pathlib import Path
from types import ModuleType

import pytest
import yaml
from defusedxml import ElementTree

from scripts.podcast import build_feed, check_queue
from src.tools.podcast.allowlist import SourceAllowlist
from src.tools.podcast.feed import Episode, FeedError, render_feed
from src.tools.podcast.release_queue import (
    SERIES,
    queued_days,
    releases_started,
    require_daily_schedule,
)

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]
DEPLOY_WORKFLOW = ROOT / ".github/workflows/deploy-website.yml"
START = date(2026, 12, 22)
SOURCE = "https://affinedrift.com/articles/putting-roll-models.html"
PUBLIC = SourceAllowlist(
    site_paths=frozenset({"/articles/putting-roll-models.html"}),
    repo_revisions=frozenset(),
    repo_files=frozenset(),
    repo_directories=(),
)


def _deploy_workflow() -> dict[str, object]:
    """Return the parsed ``deploy-website.yml`` mapping."""
    return yaml.safe_load(DEPLOY_WORKFLOW.read_text(encoding="utf-8"))


def _entry(
    offset: int, *, series: str | None = None, status: str = "approved"
) -> dict[str, object]:
    lesson_id = f"ep{offset + 1:03d}-lesson"
    return {
        "lesson_id": lesson_id,
        "guid": f"urn:affinedrift:podcast:{lesson_id}",
        "title": lesson_id,
        "description": "A lesson.",
        "published": START + timedelta(days=offset),
        "source_rev": "e407c4b0fa7b02fb3654ab62e4bb1ae4abad74f9",
        "recipe_version": "r1",
        "series": series or SERIES[offset % 2],
        "learning_objective": "Explain it.",
        "recall_question": "What is it?",
        "sources": [SOURCE],
        "show_notes_links": [],
        "review_status": status,
        "audio_url": f"https://audio.example.test/{lesson_id}.mp3",
        "audio_bytes": 1000,
        "duration_seconds": 60,
    }


def _episode(offset: int, *, series: str | None = None, status: str = "approved") -> Episode:
    entry = _entry(offset, series=series, status=status)
    del entry["show_notes_links"]
    entry["sources"] = (SOURCE,)
    return Episode(**entry, show_notes=())  # type: ignore[arg-type]


def _titles(xml: str) -> list[str | None]:
    return [item.findtext("title") for item in ElementTree.fromstring(xml).findall("channel/item")]


def test_future_episode_is_withheld_until_its_date() -> None:
    episodes = [_episode(0), _episode(1), _episode(2)]
    xml = render_feed(episodes, PUBLIC, as_of=START + timedelta(days=1))
    assert _titles(xml) == ["ep001-lesson", "ep002-lesson"]
    assert "<lastBuildDate>Wed, 23 Dec 2026 00:00:00 +0000</lastBuildDate>" in xml


def test_release_date_before_the_first_episode_builds_an_empty_feed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = tmp_path / "episodes.yaml"
    manifest.write_text(yaml.safe_dump([_entry(0)]), encoding="utf-8")
    monkeypatch.setattr(build_feed, "MANIFEST", manifest)
    output = tmp_path / "feed.xml"
    day_before = (START - timedelta(days=1)).isoformat()
    assert build_feed.main(["--as-of", day_before, "--output", str(output)]) == 0
    xml = output.read_text(encoding="utf-8")
    assert ElementTree.fromstring(xml).find("channel") is not None
    assert _titles(xml) == []
    assert "lastBuildDate" not in xml


def test_alternating_daily_schedule_is_accepted_in_any_manifest_order() -> None:
    require_daily_schedule([_episode(2), _episode(0), _episode(1)])


def test_two_approved_episodes_on_one_day_are_refused() -> None:
    with pytest.raises(FeedError, match="2026-12-22"):
        require_daily_schedule([_episode(0), _episode(0, series=SERIES[1])])


def test_consecutive_episodes_from_one_series_are_refused() -> None:
    with pytest.raises(FeedError, match="alternate"):
        require_daily_schedule([_episode(0), _episode(1, series=SERIES[0])])


def test_drafts_do_not_occupy_the_schedule() -> None:
    require_daily_schedule([_episode(0), _episode(0, status="draft"), _episode(1)])


def test_unknown_series_is_refused() -> None:
    with pytest.raises(FeedError, match="series"):
        _episode(0, series="other")


def test_queued_days_counts_consecutive_approved_days_after_the_date() -> None:
    episodes = [_episode(0), _episode(1), _episode(2), _episode(3, status="draft"), _episode(4)]
    assert queued_days(episodes, START) == 2
    assert queued_days(episodes, START + timedelta(days=2)) == 0


def _run_queue_check(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    entries: list[dict[str, object]],
    argv: list[str],
) -> int:
    """Point ``check_queue`` at ``entries`` and return its exit code."""
    manifest = tmp_path / "episodes.yaml"
    manifest.write_text(yaml.safe_dump(entries), encoding="utf-8")
    monkeypatch.setattr(check_queue, "MANIFEST", manifest)
    return check_queue.main(argv)


def test_releases_have_not_started_while_every_episode_is_a_draft() -> None:
    assert not releases_started([_episode(0, status="draft"), _episode(1, status="draft")])


def test_releases_have_started_once_one_episode_is_approved() -> None:
    assert releases_started([_episode(0, status="draft"), _episode(1)])


def test_releases_started_refuses_a_non_sequence() -> None:
    with pytest.raises(TypeError, match="must be a sequence"):
        releases_started(_episode(0))


def test_releases_started_refuses_entries_that_are_not_episodes() -> None:
    with pytest.raises(TypeError, match="Episode values"):
        releases_started(["ep001"])


def test_queue_check_passes_before_the_show_starts_releasing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unlaunched queue cannot sustain daily release, so it is not a shortfall."""
    drafts = [_entry(i, status="draft") for i in range(3)]
    argv = ["--as-of", START.isoformat()]
    assert _run_queue_check(tmp_path, monkeypatch, drafts, argv) == 0
    assert "has not started releasing" in capsys.readouterr().out


def test_queue_check_requires_the_runway_before_the_first_drop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Approval alone commits the show to a daily cadence, even while its date is ahead."""
    argv = ["--as-of", (START - timedelta(days=1)).isoformat()]
    assert _run_queue_check(tmp_path, monkeypatch, [_entry(0)], argv) == 1


def test_queue_check_requires_the_runway_once_an_episode_is_approved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entries = [_entry(0), _entry(1), _entry(2)]
    assert _run_queue_check(tmp_path, monkeypatch, entries, ["--as-of", START.isoformat()]) == 1


@pytest.mark.parametrize("min_days", ["-1", "seven", "1.5"])
def test_queue_check_refuses_an_unusable_minimum(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, min_days: str
) -> None:
    entries = [_entry(i) for i in range(8)]
    argv = ["--as-of", START.isoformat(), "--min-days", min_days]
    with pytest.raises(SystemExit) as exit_info:
        _run_queue_check(tmp_path, monkeypatch, entries, argv)
    assert exit_info.value.code == 2


@pytest.mark.parametrize(("ready", "expected"), [(7, 0), (6, 1)])
def test_queue_check_requires_a_week_of_approved_episodes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ready: int, expected: int
) -> None:
    manifest = tmp_path / "episodes.yaml"
    manifest.write_text(yaml.safe_dump([_entry(i) for i in range(ready + 1)]), encoding="utf-8")
    monkeypatch.setattr(check_queue, "MANIFEST", manifest)
    assert check_queue.main(["--as-of", START.isoformat()]) == expected


def test_build_feed_writes_a_dated_feed_to_the_requested_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = tmp_path / "episodes.yaml"
    manifest.write_text(yaml.safe_dump([_entry(0), _entry(1)]), encoding="utf-8")
    monkeypatch.setattr(build_feed, "MANIFEST", manifest)
    output = tmp_path / "feed.xml"
    assert build_feed.main(["--as-of", START.isoformat(), "--output", str(output)]) == 0
    assert _titles(output.read_text(encoding="utf-8")) == ["ep001-lesson"]


@pytest.mark.parametrize("script", [build_feed, check_queue])
def test_scripts_refuse_a_broken_schedule(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: ModuleType
) -> None:
    manifest = tmp_path / "episodes.yaml"
    clash = [_entry(0), _entry(1) | {"published": START}]
    manifest.write_text(yaml.safe_dump(clash), encoding="utf-8")
    monkeypatch.setattr(script, "MANIFEST", manifest)
    output = tmp_path / "feed.xml"
    extra = ["--output", str(output)] if script is build_feed else []
    with pytest.raises(FeedError, match="both scheduled"):
        script.main(["--as-of", START.isoformat(), *extra])
    assert not output.exists()


def test_deploy_withholds_future_episodes_before_verifying_audio() -> None:
    steps = _deploy_workflow()["jobs"]["build"]["steps"]
    commands = [step.get("run", "") for step in steps]
    [render] = [i for i, step in enumerate(steps) if step["name"] == "Render Website"]
    [release] = [i for i, run in enumerate(commands) if "scripts.podcast.build_feed" in run]
    [verify] = [i for i, run in enumerate(commands) if "check_podcast_enclosures" in run]
    assert render < release < verify
    assert '--as-of "$(date -u +%F)"' in commands[release]
    assert "--output _site/podcast/feed.xml" in commands[release]


def test_deploy_republishes_the_site_every_day() -> None:
    """``main`` can stay untouched for days, and the withheld feed is date-bound."""
    triggers = _deploy_workflow()[True]
    assert any(
        "cron" in entry for entry in triggers["schedule"]
    ), "a date-bound feed only advances when the site is rebuilt"


def test_podcast_queue_runway_is_checked_after_the_site_deploys() -> None:
    """Alert on a short queue without withholding the episode that is due today."""
    jobs = _deploy_workflow()["jobs"]
    [gate] = [
        name
        for name, job in jobs.items()
        if any("scripts.podcast.check_queue" in step.get("run", "") for step in job["steps"])
    ]
    assert jobs[gate]["needs"] == "deploy"
