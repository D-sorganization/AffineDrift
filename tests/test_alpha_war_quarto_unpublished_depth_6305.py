"""Verdict-level depth for the Alpha War unpublished guard (#6305).

Ported from the superseded draft #6125 as behaviour of the delegating guard:
every case asserts a verdict or a refusal of the public contract, never the
internals of the retired second interpreter. Frontmatter depth is left to #6269.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from src.alpha_war import quarto_unpublished as guard
from src.alpha_war.quarto_unpublished import (
    DEFAULT_V1_DRAFT_REL,
    UnpublishedRenderReport,
    check_unpublished_render_contract,
)
from tests.test_alpha_war_quarto_unpublished_6293 import _SAMPLE, _write

_DRAFT = DEFAULT_V1_DRAFT_REL.as_posix()
_BASE_SITEMAP = 'SITEMAP_CONTENT_DIRS = ["pages"]\n'


def _repo(
    root: Path, *, render: tuple[str, ...] = ("*.qmd",), sitemap: str = _BASE_SITEMAP
) -> Path:
    """Build the smallest tree the contract reads."""
    entries = "".join(f"    - '{pattern}'\n" for pattern in render)
    _write(root / "_quarto.yml", f"project:\n  render:\n{entries}")
    _write(root / "scripts" / "generate_sitemap.py", sitemap)
    _write(root / "research" / "alpha-war" / "references.bib", "@book{key1,\n}\n")
    return root


def _report(root: Path, sample: str | None = _SAMPLE) -> UnpublishedRenderReport:
    return check_unpublished_render_contract(repo_root=root, sample_markdown=sample)


@pytest.mark.parametrize(
    "pattern",
    [
        "*.md",
        "./*.md",
        "draft/*.md",
        "alpha-war-v?.md",
        "research/**",
        "research/alpha-war",
        "research/alpha-war/",
        "research/**/draft/*.md",
        "**/*.md",
        _DRAFT,
        ".",
        "./",
        "/",
    ],
)
def test_render_entry_reaching_a_draft_flips_only_the_render_flag(
    tmp_path: Path, pattern: str
) -> None:
    report = _report(_repo(tmp_path, render=("*.qmd", pattern)))
    assert report.site_render_excluded is False
    assert report.sitemap_excluded is True


@pytest.mark.parametrize(
    "render",
    [
        ("/*.md",),
        ("draft",),
        ("research/*.md",),
        ("..research/**",),
        ("**/*.md", "!research/alpha-war/**"),
        ("**/*.md", "!alpha-war/**"),
        ("**/*.md", "!draft"),
    ],
)
def test_render_list_missing_or_removing_the_drafts_stays_excluded(
    tmp_path: Path, render: tuple[str, ...]
) -> None:
    assert _report(_repo(tmp_path, render=("*.qmd", *render))).site_render_excluded is True


@pytest.mark.parametrize(
    "render",
    [
        ("research/{alpha-war,x}/**",),
        ("research/[a]lpha-war/**",),
        ("research/@(alpha-war)/**",),
        ("research/alpha\\-war/**",),
        ("research//alpha-war/**",),
        ("!research/{a,b}/**",),
        ("**/*.md", "!research/alpha-war/**", "!research/{a,b}/**"),
    ],
)
def test_uninterpretable_render_entry_refuses_instead_of_reporting(
    tmp_path: Path, render: tuple[str, ...]
) -> None:
    """A valid exclude earlier in the list must not hide a later bad entry."""
    with pytest.raises(ValueError, match="unsupported Quarto render glob"):
        _report(_repo(tmp_path, render=("*.qmd", *render)))


@pytest.mark.parametrize(
    "entry",
    [
        "",
        ".//",
        "Research",
        "research.",
        "Research.",
        "research./alpha-war",
        "research\\notes",
        "../repo",
        "/",
    ],
)
def test_exposing_sitemap_spelling_flips_only_the_sitemap_flag(tmp_path: Path, entry: str) -> None:
    report = _report(_repo(tmp_path, sitemap=f"SITEMAP_CONTENT_DIRS = {['pages', entry]!r}\n"))
    assert report.sitemap_excluded is False
    assert report.site_render_excluded is True


@pytest.mark.parametrize(
    "mutation",
    [
        'SITEMAP_CONTENT_DIRS += ["research"]\n',
        'SITEMAP_CONTENT_DIRS[:] = ["research"]\n',
        'if True:\n    SITEMAP_CONTENT_DIRS = ["research"]\n',
        '_d = SITEMAP_CONTENT_DIRS\n_d.append("research")\n',
        '_a, _d = 0, SITEMAP_CONTENT_DIRS\n_d.append("research")\n',
        'for _d in [SITEMAP_CONTENT_DIRS]:\n    _d.append("research")\n',
        'def leak(_d=SITEMAP_CONTENT_DIRS):\n    _d.append("research")\nleak()\n',
        'def _m(x):\n    x.append("research")\n_m(SITEMAP_CONTENT_DIRS)\n',
        'globals()["SITEMAP_CONTENT_DIRS"].append("research")\n',
        'import operator\noperator.iadd(SITEMAP_CONTENT_DIRS, ["research"])\n',
        'getattr(SITEMAP_CONTENT_DIRS, "app" + "end")("research")\n',
        "exec(\"SITEMAP_CONTENT_DIRS.append('research')\")\n",
    ],
)
def test_sitemap_mutated_at_import_time_is_reported_exposed(tmp_path: Path, mutation: str) -> None:
    report = _report(_repo(tmp_path, sitemap=_BASE_SITEMAP + mutation))
    assert report.sitemap_excluded is False


@pytest.mark.parametrize(
    "leak",
    [
        'def scan(d):\n    return d\nscan(SITEMAP_CONTENT_DIRS).append("research")\n',
        "def scan(d):\n    return d\ndef relay(x):\n    return scan(x)\n"
        'relay(SITEMAP_CONTENT_DIRS).append("research")\n',
        'def scan(*, d):\n    return d\nscan(d=SITEMAP_CONTENT_DIRS).append("research")\n',
        "def scan(d):\n    return d\n_e = SITEMAP_CONTENT_DIRS\nscan(SITEMAP_CONTENT_DIRS)\n",
        "def scan(d):\n    yield d\nnext(scan(SITEMAP_CONTENT_DIRS))\n",
    ],
)
def test_helper_handing_back_the_live_list_is_refused(tmp_path: Path, leak: str) -> None:
    with pytest.raises(ValueError, match="must not escape"):
        _report(_repo(tmp_path, sitemap=_BASE_SITEMAP + leak))


@pytest.mark.parametrize(
    "harmless",
    [
        '_d = list(SITEMAP_CONTENT_DIRS)\n_d.append("research")\n',
        '_d = SITEMAP_CONTENT_DIRS[:]\n_d.append("research")\n',
        'def scan(d):\n    return [*d]\nscan(SITEMAP_CONTENT_DIRS).append("research")\n',
        "def size(d):\n    return len(d)\nsize(SITEMAP_CONTENT_DIRS)\n",
        "for entry in SITEMAP_CONTENT_DIRS:\n    entry = entry.strip()\n",
    ],
)
def test_copies_and_reads_of_the_sitemap_list_stay_accepted(tmp_path: Path, harmless: str) -> None:
    report = _report(_repo(tmp_path, sitemap=_BASE_SITEMAP + harmless))
    assert report.sitemap_excluded is True


@pytest.mark.parametrize(
    ("sitemap", "reason"),
    [
        ("OTHER = []\n", "never bound"),
        ("del_me = 1\nraise RuntimeError('boom')\n", "import raised RuntimeError"),
        ('SITEMAP_CONTENT_DIRS = ["pages"\n', "not valid Python"),
    ],
)
def test_unanswerable_sitemap_script_is_refused(tmp_path: Path, sitemap: str, reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        _report(_repo(tmp_path, sitemap=sitemap))


def test_draft_on_disk_is_read_and_validated(tmp_path: Path) -> None:
    good = _repo(tmp_path / "good")
    _write(good / DEFAULT_V1_DRAFT_REL, _SAMPLE)
    assert _report(good, sample=None).has_display_math is True
    published = _repo(tmp_path / "published")
    _write(published / DEFAULT_V1_DRAFT_REL, _SAMPLE.replace("draft: true", "draft: false"))
    with pytest.raises(ValueError, match="draft"):
        _report(published, sample=None)


def test_contract_refuses_when_there_is_nothing_to_check(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    with pytest.raises(ValueError, match="no draft markdown"):
        _report(repo, sample=None)
    (repo / "research" / "alpha-war" / "references.bib").unlink()
    with pytest.raises(FileNotFoundError, match="bibliography"):
        _report(repo)


@pytest.mark.parametrize(
    ("mechanism", "stub", "render", "sitemap", "flag"),
    [
        ("_oracle_render_includes", lambda *_: False, ("*.md",), "", "site_render_excluded"),
        (
            "sitemap_content_dirs",
            lambda *_, **__: ["pages"],
            ("*.qmd",),
            'SITEMAP_CONTENT_DIRS += ["research"]\n',
            "sitemap_excluded",
        ),
        (
            "_sitemap_dir_exposes_draft",
            lambda _: False,
            ("*.qmd",),
            'SITEMAP_CONTENT_DIRS += ["Research."]\n',
            "sitemap_excluded",
        ),
    ],
)
def test_exposed_verdict_is_lost_when_its_mechanism_is_broken(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mechanism: str,
    stub: Callable[..., object],
    render: tuple[str, ...],
    sitemap: str,
    flag: str,
) -> None:
    """Automated discrimination: these pins fail if the guard stops doing its work."""
    repo = _repo(tmp_path, render=render, sitemap=_BASE_SITEMAP + sitemap)
    assert getattr(_report(repo), flag) is False
    monkeypatch.setattr(guard, mechanism, stub)
    assert getattr(_report(repo), flag) is True


def test_live_list_refusal_is_lost_without_the_taint_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    leak = "def scan(d):\n    return d\nscan(SITEMAP_CONTENT_DIRS)\n"
    repo = _repo(tmp_path, sitemap=_BASE_SITEMAP + leak)
    with pytest.raises(ValueError, match="must not escape"):
        _report(repo)
    monkeypatch.setattr(guard, "reject_uncopied_parameter_returns", lambda *_: None)
    assert _report(repo).sitemap_excluded is True
