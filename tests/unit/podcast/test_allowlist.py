"""The podcast source allowlist admits only explicit public sources (#6274)."""

from pathlib import Path

import pytest

from src.tools.podcast.allowlist import AllowlistError, SourceAllowlist, load_allowlist

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]
REV = "a" * 40
BLOB = f"https://github.com/D-sorganization/UpstreamDrift/blob/{REV}"


@pytest.fixture
def allowlist() -> SourceAllowlist:
    return SourceAllowlist(
        site_paths=frozenset({"/articles/putting-roll-models.html"}),
        repo_revisions=frozenset({REV}),
        repo_files=frozenset({"README.md"}),
        repo_directories=("docs/adr/",),
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://affinedrift.com/articles/putting-roll-models.html",
        f"{BLOB}/README.md",
        f"{BLOB}/docs/adr/0058-one-shared-putting-core.md",
    ],
)
def test_allowlisted_sources_are_accepted(allowlist: SourceAllowlist, url: str) -> None:
    allowlist.require(url)


@pytest.mark.parametrize(
    "url",
    [
        "",
        "/etc/passwd",
        "docs/adr/0058-one-shared-putting-core.md",
        "file:///home/user/notes.md",
        "http://affinedrift.com/articles/putting-roll-models.html",
        "https://affinedrift.com.evil.test/articles/putting-roll-models.html",
        "https://user@affinedrift.com/articles/putting-roll-models.html",
        "https://affinedrift.com:8443/articles/putting-roll-models.html",
        "https://affinedrift.com/articles/putting-roll-models.html?next=x",
        "https://affinedrift.com/articles/unlisted-draft.html",
        "https://github.com/D-sorganization/Private/blob/" + REV + "/README.md",
        "https://github.com/D-sorganization/UpstreamDrift/blob/main/README.md",
        "https://github.com/D-sorganization/UpstreamDrift/blob/" + "b" * 40 + "/README.md",
        f"{BLOB}/src/secret.py",
        f"{BLOB}/docs/adr/",
        f"{BLOB}/docs/adr/../../.env",
        f"{BLOB}/docs/adr/%2e%2e/%2e%2e/.env",
        f"{BLOB}/docs/adr//0058.md",
        f"{BLOB}/docs/adr/..\\..\\.env",
        f"{BLOB}/docs/adr/0058.md\n",
    ],
)
def test_everything_else_fails_closed(allowlist: SourceAllowlist, url: str) -> None:
    with pytest.raises(AllowlistError):
        allowlist.require(url)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "site_paths: []\n",
        "site_paths: ['/articles/']\nrepo_revisions: []\nrepo_files: []\nrepo_directories: []\n",
        "site_paths: []\nrepo_revisions: [main]\nrepo_files: []\nrepo_directories: []\n",
        "site_paths: []\nrepo_revisions: []\nrepo_files: []\nrepo_directories: ['']\n",
    ],
)
def test_malformed_allowlist_is_refused(tmp_path: Path, text: str) -> None:
    path = tmp_path / "allowlist.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(AllowlistError):
        load_allowlist(path)


def test_committed_site_paths_are_rendered_pages() -> None:
    config = (ROOT / "_quarto.yml").read_text(encoding="utf-8")
    site_paths = load_allowlist(ROOT / "podcast/allowlist.yaml").site_paths
    assert site_paths
    for site_path in site_paths:
        source = site_path.removeprefix("/").replace(".html", ".qmd")
        assert (ROOT / source).is_file(), source
        assert f'"!{source}"' not in config, f"{source} is an unpublished draft"
