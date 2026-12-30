"""Content edits must not throw away a cached Quarto render of unchanged pages.

The e2e cache key is the whole render fingerprint, so any content edit misses.
The miss has to restore the exact base-commit render and re-render only the
documents whose output can change. Shared inputs still take the full render.
Prefix restore-keys stay forbidden: an inexact tree is never the tested site.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from scripts.quarto_cache_key import (
    cache_key_for_index,
    compute_cache_key,
    index_bytes_from_ls_tree,
)
from scripts.quarto_render_git import _sources
from scripts.quarto_render_scope import (
    MAX_INCREMENTAL_DOCUMENTS,
    FileChange,
    RenderCatalog,
    ScopeError,
    _has_listing,
    catalog_from_repo,
    main,
    plan_render_scope,
)

ROOT = Path(__file__).resolve().parents[1]
CI_WORKFLOW = ROOT / ".github" / "workflows" / "ci-standard.yml"
SEED_WORKFLOW = ROOT / ".github" / "workflows" / "seed-quarto-e2e-cache.yml"
_PAGE = "---\ntitle: Page\n---\n\n# Stable {#sec-stable}\n\nBody.\n"
_OTHER = "---\ntitle: Other\n---\n\nSee @sec-stable.\n"


def _catalog(*rendered: str, resources: tuple[str, ...] = ()) -> RenderCatalog:
    return RenderCatalog(
        rendered=frozenset(rendered),
        resource_patterns=resources,
        extra_sensitive=frozenset(),
    )


def _head_catalog(
    *render_patterns: str, files: tuple[str, ...] = (), resources: tuple[str, ...] = ()
) -> RenderCatalog:
    """The shape ``catalog_from_repo`` yields at HEAD: resolved files plus raw patterns.

    A deleted route is absent from ``files`` (its glob ran against the HEAD
    tree), so only the ordered patterns can still recognise it as a route.
    """
    return RenderCatalog(
        rendered=frozenset(files),
        resource_patterns=resources,
        extra_sensitive=frozenset(),
        render_patterns=render_patterns,
    )


def _edit(path: str, old: str, new: str) -> FileChange:
    return FileChange(path=path, status="M", old_text=old, new_text=new)


def test_body_edit_re_renders_only_that_document() -> None:
    scope = plan_render_scope(
        (_edit("page.qmd", _PAGE, _PAGE.replace("Body.", "Updated.")),),
        _catalog("page.qmd", "other.qmd"),
        {"page.qmd": _PAGE.replace("Body.", "Updated."), "other.qmd": _OTHER},
    )

    assert scope.mode == "incremental"
    assert scope.documents == ("page.qmd",)


def test_incremental_refreshes_only_rendered_active_listings() -> None:
    listing = "---\nlisting:\n  contents: ../articles/*.qmd\n---\n"
    sources = {
        "resources/articles.qmd": listing,
        "all.qmd": "---\nlisting: true\n---\n",
        "off.qmd": "---\nlisting: false\n---\n",
        "example.qmd": _OTHER + "\nlisting: true\n",
    }
    scope = plan_render_scope(
        (_edit("page.qmd", _PAGE, _PAGE + "More."),),
        _catalog("page.qmd", *sources),
        {**sources, "page.qmd": _PAGE + "More.", "draft.qmd": listing},
    )

    assert scope.mode == "incremental"
    assert scope.documents == ("all.qmd", "page.qmd", "resources/articles.qmd")


def test_incremental_refreshes_listings_quarto_yaml_cannot_parse() -> None:
    sources = {
        "tagged.qmd": "---\nlisting: !quarto-listing\n  contents: ../articles/*.qmd\n---\n",
        "empty.qmd": "---\nlisting:\n---\n",
    }
    scope = plan_render_scope(
        (_edit("page.qmd", _PAGE, _PAGE + "More."),),
        _catalog("page.qmd", *sources),
        {**sources, "page.qmd": _PAGE + "More."},
    )

    assert scope.mode == "incremental"
    assert scope.documents == ("page.qmd", "tagged.qmd")


def test_listing_refresh_counts_toward_incremental_limit() -> None:
    sources = {f"{i}.qmd": "---\nlisting: true\n---\n" for i in range(MAX_INCREMENTAL_DOCUMENTS)}
    scope = plan_render_scope(
        (_edit("page.qmd", _PAGE, _PAGE + "More."),),
        _catalog("page.qmd", *sources),
        {**sources, "page.qmd": _PAGE + "More."},
    )

    assert scope.mode == "full"
    assert scope.documents == ()


@pytest.mark.parametrize(
    "value",
    [
        "",
        "null",
        "0",
        "1",
        "''",
        "'   '",
        "[]",
        "{}",
        "{enabled: false}",
        "[null, false, true, '', {}, {enabled: false}]",
        "[&blank [], *blank]",
    ],
)
def test_inactive_listing(value: str) -> None:
    assert not _has_listing(f"---\nlisting: {value}\n---\n")


@pytest.mark.parametrize(
    "header",
    [
        r'"\u006cisting": true',
        r'"\x6cisting": posts',
        "listing: [null, {contents: posts}]",
        "listing: [false, posts]",
        "listing: &loop [*loop]",
        pytest.param("listing: " + "[" * 1600 + "]" * 1600, id="deep"),
    ],
)
def test_active_or_uncertain_listing(header: str) -> None:
    assert _has_listing(f"---\n{header}\n---\n")


@pytest.mark.parametrize("invalid", [None, b"listing: true", 42])
def test_listing_requires_text(invalid: object) -> None:
    with pytest.raises(TypeError):
        _has_listing(invalid)  # type: ignore[arg-type]


def test_listing_rejects_nul() -> None:
    with pytest.raises(ScopeError):
        _has_listing("---\nlisting: true\x00\n---\n")


def test_source_loading_rejects_invalid_utf8(tmp_path: Path) -> None:
    (tmp_path / "page.qmd").write_bytes(b"\xff\xfe")
    with pytest.raises(ScopeError):
        _sources(tmp_path, frozenset({"page.qmd"}))


@pytest.mark.parametrize("missing", ["page.qmd", "other.qmd"])
def test_missing_render_source_requires_full_render(missing: str) -> None:
    sources = {"page.qmd": _PAGE + "More.", "other.qmd": _OTHER}
    catalog = _catalog(*sources)
    del sources[missing]
    change = _edit("page.qmd", _PAGE, _PAGE + "More.")
    assert plan_render_scope((change,), catalog, sources).mode == "full"


def test_listing_expands_crossrefs_and_cyclic_includes_at_limit() -> None:
    sources = {
        "list.qmd": "---\nlisting: true\n---\n# Posts {#sec-posts}",
        "hub.qmd": "See @sec-posts. {{< include nav.qmd >}}",
        "nav.qmd": "{{< include hub.qmd >}}",
    }
    changes = []
    for i in range(MAX_INCREMENTAL_DOCUMENTS - len(sources)):
        path = f"{i}.qmd"
        sources[path] = _PAGE + "More."
        changes.append(_edit(path, _PAGE, sources[path]))
    scope = plan_render_scope(changes, _catalog(*sources), sources)
    assert scope.mode == "incremental"
    assert set(scope.documents) == set(sources)


def test_changed_crossref_target_pulls_the_dependent_document() -> None:
    old = "---\ntitle: Page\n---\n\n# Before {#sec-stable}\n"
    new = "---\ntitle: Page\n---\n\n# After {#sec-stable}\n"
    scope = plan_render_scope(
        (_edit("page.qmd", old, new),),
        _catalog("page.qmd", "other.qmd"),
        {"page.qmd": new, "other.qmd": _OTHER},
    )

    assert scope.mode == "incremental"
    assert scope.documents == ("other.qmd", "page.qmd")


def test_include_of_a_changed_document_is_re_rendered() -> None:
    includer = "---\ntitle: Chapter\n---\n\n{{< include ../page.qmd >}}\n"
    scope = plan_render_scope(
        (_edit("page.qmd", _PAGE, _PAGE.replace("Body.", "Updated.")),),
        _catalog("page.qmd", "chapters/chapter.qmd"),
        {"page.qmd": _PAGE.replace("Body.", "Updated."), "chapters/chapter.qmd": includer},
    )

    assert scope.documents == ("chapters/chapter.qmd", "page.qmd")


def test_frontmatter_title_change_uses_the_full_render() -> None:
    old = "---\ntitle: Before\n---\n\nBody.\n"
    new = "---\ntitle: After\n---\n\nBody.\n"
    scope = plan_render_scope((_edit("page.qmd", old, new),), _catalog("page.qmd"), {})

    assert scope.mode == "full"
    assert scope.documents == ()


def test_added_or_deleted_rendered_document_uses_the_full_render() -> None:
    catalog = _catalog("page.qmd")
    added = FileChange(path="page.qmd", status="A", new_text=_PAGE)
    deleted = FileChange(path="page.qmd", status="D", old_text=_PAGE)

    assert plan_render_scope((added,), catalog, {}).mode == "full"
    assert plan_render_scope((deleted,), catalog, {}).mode == "full"


def test_deleted_route_missing_from_head_catalog_uses_the_full_render() -> None:
    """Production catalog_from_repo cannot list a deleted page; patterns still bind it."""
    catalog = _head_catalog("page.qmd", "!drafts/**")
    deleted = FileChange(path="page.qmd", status="D")

    assert plan_render_scope((deleted,), catalog, {}).mode == "full"


def test_moved_route_off_the_render_list_uses_the_full_render() -> None:
    catalog = _head_catalog("page.qmd", "!drafts/**")
    moved = FileChange(path="drafts/page.qmd", status="R", old_path="page.qmd")

    assert plan_render_scope((moved,), catalog, {}).mode == "full"


def test_deleting_an_unpublished_document_still_reuses() -> None:
    catalog = _head_catalog("page.qmd", "!drafts/**")
    deleted = FileChange(path="drafts/note.qmd", status="D")

    assert plan_render_scope((deleted,), catalog, {}).mode == "reuse"


def test_binary_change_is_never_reused() -> None:
    catalog = _head_catalog("page.qmd", files=("page.qmd",))
    change = FileChange(path="static/logo.png", status="M", binary=True)

    assert plan_render_scope((change,), catalog, {"page.qmd": _PAGE}).mode == "full"


def test_shared_input_and_resource_changes_use_the_full_render() -> None:
    catalog = _catalog("page.qmd", resources=("data/",))
    css = FileChange(path="css/site.css", status="M")
    data = FileChange(path="data/readings.csv", status="M")
    config = FileChange(path="_quarto.yml", status="M")

    assert plan_render_scope((css,), catalog, {}).mode == "full"
    assert plan_render_scope((data,), catalog, {}).mode == "full"
    assert plan_render_scope((config,), catalog, {}).mode == "full"


def test_non_render_content_reuses_the_base_site() -> None:
    change = FileChange(path="src/affine_control/model.py", status="M")
    scope = plan_render_scope((change,), _catalog("page.qmd"), {"page.qmd": _PAGE})

    assert scope.mode == "reuse"
    assert scope.documents == ()


def test_unpublished_qmd_outside_the_render_list_reuses_the_base_site() -> None:
    change = _edit("drafts/note.qmd", _PAGE, _PAGE.replace("Body.", "Updated."))
    scope = plan_render_scope((change,), _catalog("page.qmd"), {"page.qmd": _PAGE})

    assert scope.mode == "reuse"


def test_too_many_changed_documents_fall_back_to_the_full_render() -> None:
    changes = tuple(
        _edit(f"page-{index}.qmd", _PAGE, _PAGE.replace("Body.", f"Update {index}."))
        for index in range(MAX_INCREMENTAL_DOCUMENTS + 1)
    )
    catalog = _catalog(*(change.path for change in changes))

    assert plan_render_scope(changes, catalog, {}).mode == "full"


def test_unproven_body_edit_falls_back_to_the_full_render() -> None:
    change = FileChange(path="page.qmd", status="M", old_text=None, new_text=_PAGE)
    scope = plan_render_scope((change,), _catalog("page.qmd"), {})

    assert scope.mode == "full"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [  # noqa: S607 -- fixed local test executable
            "git",
            "-c",
            "core.hooksPath=",
            "-c",
            "user.name=Render Scope Test",
            "-c",
            "user.email=render-scope@example.com",
            "-C",
            str(repo),
            *args,
        ],
        capture_output=True,
        check=True,
        timeout=15,
    )


def _commit_repo(repo: Path, files: dict[str, str], message: str) -> None:
    for relative, content in files.items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    _git(repo, "add", "--all")
    _git(repo, "commit", "-m", message)


@pytest.fixture
def scoped_repo(tmp_path: Path) -> Path:
    """A two-commit site whose second commit changes only page body text."""
    _git(tmp_path, "init", "--quiet", "--initial-branch=main")
    quarto = "project:\n  type: website\n  render:\n    - page.qmd\n    - '!drafts/**'\n"
    _commit_repo(tmp_path, {"_quarto.yml": quarto, "page.qmd": _PAGE}, "base")
    _commit_repo(tmp_path, {"page.qmd": _PAGE.replace("Body.", "Updated.")}, "edit")
    return tmp_path


def test_plan_cli_names_the_exact_base_key_and_changed_document(scoped_repo: Path) -> None:
    output = scoped_repo / "github-output.txt"
    documents = scoped_repo / "documents.txt"
    parent = _git(scoped_repo, "rev-parse", "HEAD~1").stdout.decode().strip()
    _git(scoped_repo, "checkout", "--quiet", "--detach", parent)
    parent_key = compute_cache_key(scoped_repo)
    _git(scoped_repo, "checkout", "--quiet", "main")

    exit_code = main(
        [
            "plan",
            "--repo-root",
            str(scoped_repo),
            "--base-ref",
            "HEAD~1",
            "--documents-out",
            str(documents),
            "--github-output",
            str(output),
        ]
    )

    recorded = output.read_text(encoding="utf-8")
    assert exit_code == 0
    assert "mode=incremental\n" in recorded
    assert f"base_key={parent_key}\n" in recorded
    assert documents.read_text(encoding="utf-8").splitlines() == ["page.qmd"]


def _site_repo(tmp_path: Path) -> Path:
    """A tiny Quarto site on one base commit; the caller commits the head change."""
    _git(tmp_path, "init", "--quiet", "--initial-branch=main")
    quarto = "project:\n  type: website\n  render:\n    - page.qmd\n    - '!drafts/**'\n"
    _commit_repo(
        tmp_path,
        {"_quarto.yml": quarto, "page.qmd": _PAGE, "README.md": "Notes.\n"},
        "base",
    )
    return tmp_path


def _plan_mode(repo: Path) -> str:
    output = repo / "plan-output.txt"
    documents = repo / "plan-documents.txt"
    exit_code = main(
        [
            "plan",
            "--repo-root",
            str(repo),
            "--base-ref",
            "HEAD~1",
            "--documents-out",
            str(documents),
            "--github-output",
            str(output),
        ]
    )

    assert exit_code == 0
    recorded = output.read_text(encoding="utf-8")
    return next(line.split("=", 1)[1] for line in recorded.splitlines() if line.startswith("mode="))


def test_plan_cli_deleted_rendered_page_forces_the_full_render(tmp_path: Path) -> None:
    repo = _site_repo(tmp_path)
    (repo / "page.qmd").unlink()
    _git(repo, "add", "--all")
    _git(repo, "commit", "-m", "retire the page")

    assert _plan_mode(repo) == "full"


def test_plan_cli_moved_rendered_page_forces_the_full_render(tmp_path: Path) -> None:
    repo = _site_repo(tmp_path)
    (repo / "drafts").mkdir()
    _git(repo, "mv", "page.qmd", "drafts/page.qmd")
    _git(repo, "commit", "-m", "unpublish the page")

    assert _plan_mode(repo) == "full"


def test_plan_cli_binary_asset_change_forces_the_full_render(tmp_path: Path) -> None:
    repo = _site_repo(tmp_path)
    image = repo / "static" / "logo.png"
    image.parent.mkdir()
    image.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x01")
    _git(repo, "add", "--all")
    _git(repo, "commit", "-m", "add the logo")
    image.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x02")
    _git(repo, "add", "--all")
    _git(repo, "commit", "-m", "redraw the logo")

    assert _plan_mode(repo) == "full"


def test_plan_cli_unrendered_text_edit_still_reuses(tmp_path: Path) -> None:
    repo = _site_repo(tmp_path)
    _commit_repo(tmp_path, {"README.md": "Updated notes.\n"}, "docs only")

    assert _plan_mode(repo) == "reuse"


def test_ls_tree_fingerprint_matches_a_clean_checkout(scoped_repo: Path) -> None:
    parent = _git(scoped_repo, "rev-parse", "HEAD~1").stdout.decode().strip()
    ls_tree = _git(scoped_repo, "ls-tree", "-r", "-z", parent)
    _git(scoped_repo, "checkout", "--quiet", "--detach", parent)

    assert cache_key_for_index(index_bytes_from_ls_tree(ls_tree.stdout)) == compute_cache_key(
        scoped_repo
    )


def test_render_command_updates_only_the_named_documents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    document = tmp_path / "page.qmd"
    document.write_text(_PAGE, encoding="utf-8")
    listing = tmp_path / "documents.txt"
    listing.write_text("page.qmd\n", encoding="utf-8")
    seen: dict[str, object] = {}

    def fake_run(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen["args"] = args
        seen["cwd"] = kwargs.get("cwd")
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr("scripts.quarto_render_git.subprocess.run", fake_run)

    exit_code = main(["render", "--repo-root", str(tmp_path), "--documents", str(listing)])

    assert exit_code == 0
    assert seen["args"] == ["quarto", "render", "page.qmd", "--to", "html", "--no-clean"]
    assert seen["cwd"] == tmp_path


def test_render_command_rejects_documents_outside_the_repository(tmp_path: Path) -> None:
    listing = tmp_path / "documents.txt"
    listing.write_text("../page.qmd\n", encoding="utf-8")

    with pytest.raises(SystemExit):
        main(["render", "--repo-root", str(tmp_path), "--documents", str(listing)])


def test_module_entrypoint_imports_the_git_helper() -> None:
    """The e2e job runs the planner as a module so ``scripts`` imports resolve."""
    completed = subprocess.run(
        [sys.executable, "-m", "scripts.quarto_render_scope", "plan", "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert "--base-ref" in completed.stdout


def test_real_project_catalog_follows_the_quarto_render_list() -> None:
    catalog = catalog_from_repo(ROOT)

    assert "index.qmd" in catalog.rendered
    assert "articles/slack-takeup-identifiability.qmd" not in catalog.rendered
    assert "*.qmd" in catalog.render_patterns
    scope = plan_render_scope(
        (FileChange(path="scripts/post_render_search.py", status="M"),),
        catalog,
        {},
    )
    assert scope.mode == "full"


def test_real_catalog_deleting_a_published_route_never_reuses_a_ghost() -> None:
    catalog = catalog_from_repo(ROOT)
    ghost = FileChange(path="articles/deleted-study.qmd", status="D")
    unpublished = FileChange(path="articles/slack-takeup-identifiability.qmd", status="D")

    assert plan_render_scope((ghost,), catalog, {}).mode == "full"
    assert plan_render_scope((unpublished,), catalog, {}).mode == "reuse"


def _step(text: str, name: str) -> str:
    block = text.split(f"- name: {name}\n", maxsplit=1)[1]
    return block.split("\n      - ", maxsplit=1)[0]


def test_e2e_restores_the_exact_base_render_for_a_content_miss() -> None:
    """A content miss updates the base site; it does not prefix-match another tree."""
    text = CI_WORKFLOW.read_text(encoding="utf-8")
    e2e = text.split("  e2e-tests:", maxsplit=1)[1]

    assert "Plan Quarto render scope" in e2e
    assert "python3 -m scripts.quarto_render_scope plan" in e2e
    assert "python3 -m scripts.quarto_render_scope render" in e2e
    assert "python3 scripts/quarto_render_scope.py" not in e2e
    assert "run: quarto render --to html" in e2e
    plan_at = e2e.index("Plan Quarto render scope")
    render_at = e2e.index("run: quarto render --to html")
    update_at = e2e.index("python3 -m scripts.quarto_render_scope render")
    save_at = e2e.index("- name: Save Quarto render cache")
    assert plan_at < render_at < update_at < save_at

    base = _step(e2e, "Restore base Quarto render")
    assert "uses: actions/cache/restore@" in base
    assert "key: ${{ steps.render_scope.outputs.base_key }}" in base
    assert "restore-keys" not in base
    assert "steps.render_scope.outputs.mode == 'full'" in e2e
    save = _step(e2e, "Save Quarto render cache")
    assert "steps.quarto_cache.outputs.cache-hit != 'true'" in save
    assert "steps.render_scope.outputs.mode == 'reuse'" in save


def test_seed_workflow_scopes_a_main_push_the_same_way() -> None:
    text = SEED_WORKFLOW.read_text(encoding="utf-8")

    assert "fetch-depth: 2" in text
    assert "python3 -m scripts.quarto_render_scope plan" in text
    assert "python3 -m scripts.quarto_render_scope render" in text
    assert "python3 scripts/quarto_render_scope.py" not in text
    assert "restore-keys" not in text
    assert text.index("run: quarto render --to html") < text.index(
        "- name: Save seeded Quarto render cache"
    )
