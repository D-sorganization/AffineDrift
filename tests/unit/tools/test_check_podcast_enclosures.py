"""Every published podcast enclosure is reachable, seekable, and correctly sized (#6275)."""

from io import BytesIO
from pathlib import Path

import pytest
import requests
import yaml

from src.tools.check_podcast_enclosures import check_feed, main

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]
URL = "https://audio.example.test/ep001.mp3"
GOOD_HEADERS = {"Content-Range": "bytes 0-1/1000", "Content-Type": "audio/mpeg"}


class FakeSession(requests.Session):
    """Answer every GET with one canned response, recording what was requested."""

    def __init__(self, status: int = 206, headers: dict[str, str] | None = None) -> None:
        super().__init__()
        self.status = status
        self.reply_headers = GOOD_HEADERS if headers is None else headers
        self.calls: list[tuple[str, dict]] = []

    def get(self, url, **kwargs):  # type: ignore[no-untyped-def, override]
        self.calls.append((url, kwargs))
        response = requests.Response()
        response.status_code = self.status
        response.raw = BytesIO()
        response.headers.update(self.reply_headers)
        return response


def feed(*items: str) -> str:
    return f'<rss version="2.0"><channel>{"".join(items)}</channel></rss>'


def item(url: str = URL, length: str = "1000", mime: str = "audio/mpeg") -> str:
    return f'<item><enclosure url="{url}" length="{length}" type="{mime}"/></item>'


def test_matching_enclosure_passes_using_a_two_byte_range_request() -> None:
    session = FakeSession()
    assert check_feed(feed(item()), session) == []
    [(url, kwargs)] = session.calls
    assert url == URL
    assert kwargs["headers"]["Range"] == "bytes=0-1"
    assert kwargs["allow_redirects"] is False


@pytest.mark.parametrize(
    ("status", "headers", "reason"),
    [
        (404, {}, "HTTP 404"),
        (302, {"Location": "https://elsewhere.test/a.mp3"}, "HTTP 302"),
        (200, {"Content-Type": "audio/mpeg", "Content-Length": "1000"}, "HTTP 200"),
        (206, {**GOOD_HEADERS, "Content-Range": "bytes 0-1/999"}, "999"),
        (206, {**GOOD_HEADERS, "Content-Range": "bytes 0-1/*"}, "Content-Range"),
        (206, {"Content-Type": "audio/mpeg"}, "Content-Range"),
        (206, {**GOOD_HEADERS, "Content-Type": "text/html"}, "text/html"),
    ],
)
def test_bad_audio_response_is_reported(status: int, headers: dict[str, str], reason: str) -> None:
    [error] = check_feed(feed(item()), FakeSession(status, headers))
    assert URL in error
    assert reason in error


@pytest.mark.parametrize(
    "bad_item",
    [
        "<item/>",
        item().replace("</item>", "") + item().replace("<item>", ""),
        item(url="http://audio.example.test/ep001.mp3"),
        item(length="0"),
        item(length="many"),
        item(mime="audio/wav"),
    ],
)
def test_malformed_enclosure_is_reported_without_a_request(bad_item: str) -> None:
    session = FakeSession()
    assert len(check_feed(feed(bad_item), session)) == 1
    assert session.calls == []


def test_every_enclosure_is_checked_and_network_errors_are_reported() -> None:
    class Unreachable(FakeSession):
        def get(self, url, **kwargs):  # type: ignore[no-untyped-def, override]
            raise requests.ConnectionError("refused")

    errors = check_feed(feed(item(), item(url=URL + "2")), Unreachable())
    assert len(errors) == 2
    assert all("refused" in error for error in errors)


def test_main_fails_on_missing_or_unparseable_feed_and_accepts_an_empty_one(
    tmp_path: Path,
) -> None:
    path = tmp_path / "feed.xml"
    assert main(["--feed", str(path)]) == 1
    path.write_text("<html><p></html>", encoding="utf-8")
    assert main(["--feed", str(path)]) == 1
    path.write_text("<html/>", encoding="utf-8")
    assert main(["--feed", str(path)]) == 1
    path.write_text(feed(), encoding="utf-8")
    assert main(["--feed", str(path)]) == 0


def test_deploy_checks_the_rendered_feed_before_uploading_the_site() -> None:
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/deploy-website.yml").read_text(encoding="utf-8")
    )
    steps = workflow["jobs"]["build"]["steps"]
    commands = [step.get("run", "") for step in steps]
    [check] = [i for i, run in enumerate(commands) if "check_podcast_enclosures" in run]
    [render] = [i for i, step in enumerate(steps) if step["name"] == "Render Website"]
    [upload] = [
        i for i, step in enumerate(steps) if "upload-pages-artifact" in step.get("uses", "")
    ]
    assert render < check < upload
    assert "_site/podcast/feed.xml" in commands[check]
    assert "continue-on-error" not in steps[check]
