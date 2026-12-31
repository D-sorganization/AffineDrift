"""Tests for the records and decisions of the showcase publish gate (#6424, #6428).

The browser is replaced by a stand-in here. ``test_showcase_rendered_labels_6428.py``
runs the real one.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts import check_showcase_publish_gate as gate
from scripts import showcase_publish_records as records
from tests.showcase_gate_support import (
    ORIGIN,
    QUARTO,
    RECORDS_DIR,
    ROOT,
    SWING,
    SYNTHETIC,
    TODAY,
    VIDEO,
    built_page,
    publish,
    write,
    write_config,
    write_record,
)

UNRECORDED = f"{VIDEO}: no publish record covers this asset"
SHOWN = gate.Sighting(before="", visible=True, reason="")


class FakeBrowser:
    """Reports the same references and label sightings for every page and view."""

    def __init__(self) -> None:
        self.references: tuple[gate.Reference, ...] = (
            gate.Reference(f"{ORIGIN}/{VIDEO}", "media"),
        )
        self.sightings: dict[str, tuple[gate.Sighting, ...]] = {"demo": (SHOWN,)}
        self.problems: tuple[str, ...] = ()
        self.requests: list[gate.ProbeRequest] = []
        self.edit: Callable[[list[gate.PageView]], list[gate.PageView]] = lambda views: views

    def __call__(self, request: gate.ProbeRequest) -> list[gate.PageView]:
        self.requests.append(request)
        return self.edit(
            [
                gate.PageView(page, view.id, self.problems, self.references, self.sightings)
                for page in request.pages
                for view in request.views
            ]
        )


@pytest.fixture
def browser() -> FakeBrowser:
    return FakeBrowser()


@pytest.fixture
def site(tmp_path: Path) -> Path:
    """A built site with one showcase video on one page, but no record."""
    write_config(tmp_path)
    write(tmp_path, "scripts/demo.py")
    publish(tmp_path, VIDEO)
    built_page(tmp_path, "")
    return tmp_path


def _assets(root: Path) -> list[dict[str, str]]:
    return [publish(root, VIDEO)]


def _failures(root: Path, browser: FakeBrowser) -> list[str]:
    return gate.check_site(root, root / "_site", TODAY, browser)


# --- Records -----------------------------------------------------------------


def test_complete_records_pass(site: Path, browser: FakeBrowser) -> None:
    for template in (SYNTHETIC, SWING):
        write_record(site, template, assets=_assets(site))
        assert _failures(site, browser) == []


def test_asset_without_a_record_fails(site: Path, browser: FakeBrowser) -> None:
    assert _failures(site, browser) == [UNRECORDED]


@pytest.mark.parametrize(
    "field",
    ["source_rights", "energy_closure", "conventions", "inertia_status", "owner_sign_off"],
)
def test_each_swing_evidence_block_is_required(
    site: Path, browser: FakeBrowser, field: str
) -> None:
    record = {key: value for key, value in SWING.items() if key != field}
    write_record(site, record, assets=_assets(site))
    assert any(field in failure for failure in _failures(site, browser))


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
def test_unusable_swing_evidence_fails(
    site: Path, browser: FakeBrowser, block: str, field: str, value: Any
) -> None:
    changed = {**SWING, block: {**SWING[block], field: value}}
    write_record(site, changed, assets=_assets(site))
    assert UNRECORDED in _failures(site, browser)


def test_overflowing_number_fails(site: Path, browser: FakeBrowser) -> None:
    write_record(site, SWING, assets=_assets(site))
    path = site / RECORDS_DIR / "demo.json"
    path.write_text(path.read_text(encoding="utf-8").replace("-0.001", "-1e999"), encoding="utf-8")
    assert UNRECORDED in _failures(site, browser)


@pytest.mark.parametrize(
    "content",
    [b"", b"{", b"[]", b"null", b"\xff\xfe", b'{"id": "a", "id": "b"}', b"[" * 200_000],
    ids=["empty", "truncated", "list", "null", "not-utf8", "duplicate-key", "deep"],
)
def test_unreadable_record_fails_and_covers_nothing(
    site: Path, browser: FakeBrowser, content: bytes
) -> None:
    write(site, f"{RECORDS_DIR}/demo.json", content)
    failures = _failures(site, browser)
    assert any(failure.startswith(f"{RECORDS_DIR}/demo.json: ") for failure in failures)
    assert UNRECORDED in failures


def test_changed_missing_and_escaping_assets_fail(site: Path, browser: FakeBrowser) -> None:
    assets = _assets(site)
    write_record(site, SYNTHETIC, assets=assets)
    write(site, VIDEO, b"re-rendered")
    assert any("sha256" in failure for failure in _failures(site, browser))
    gone = {**assets[0], "path": "static/explainers/gone.mp4"}
    write_record(site, SYNTHETIC, assets=[*_assets(site), gone])
    assert any("gone.mp4" in failure for failure in _failures(site, browser))
    escaping = {**assets[0], "path": "../outside.mp4"}
    write_record(site, SYNTHETIC, assets=[*_assets(site), escaping])
    assert UNRECORDED in _failures(site, browser)


def test_the_built_copy_must_match_the_record(site: Path, browser: FakeBrowser) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    write(site / "_site", VIDEO, b"swapped during the build")
    assert _failures(site, browser) == [f"{VIDEO}: the built file does not match its record"]


def test_an_asset_cannot_have_two_records(site: Path, browser: FakeBrowser) -> None:
    write_record(site, SWING, assets=_assets(site))
    write_record(site, SYNTHETIC, "other", id="other", assets=_assets(site))
    assert any("more than one record" in failure for failure in _failures(site, browser))


def test_two_records_cannot_share_a_label(site: Path, browser: FakeBrowser) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    other = publish(site, "static/explainers/other.mp4")
    write_record(site, SYNTHETIC, "other", id="other", assets=[other])
    assert any("label is shared" in failure for failure in _failures(site, browser))


def test_record_id_must_match_its_file_name(site: Path, browser: FakeBrowser) -> None:
    write_record(site, SYNTHETIC, "other", assets=_assets(site))
    assert any("file name" in failure for failure in _failures(site, browser))


def test_synthetic_record_needs_its_label_and_existing_sources(
    site: Path, browser: FakeBrowser
) -> None:
    for field in ("label", "sources"):
        record = {key: value for key, value in SYNTHETIC.items() if key != field}
        write_record(site, record, assets=_assets(site))
        assert any(field in failure for failure in _failures(site, browser))
    write_record(site, SYNTHETIC, assets=_assets(site), sources=["scripts/gone.py"])
    assert any("scripts/gone.py" in failure for failure in _failures(site, browser))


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
def test_label_must_say_synthetic(site: Path, browser: FakeBrowser, label: str) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site), label=label)
    assert any('as "synthetic"' in failure for failure in _failures(site, browser))


@pytest.mark.parametrize(
    "path",
    ["static/showcase/new.mp4", "static/explainers/ztcf.mp4"],
    ids=["addition", "replacement"],
)
def test_added_or_replaced_asset_loses_the_old_label(
    site: Path, browser: FakeBrowser, path: str
) -> None:
    record = json.loads((ROOT / RECORDS_DIR / "ztcf.json").read_text(encoding="utf-8"))
    for source in record["sources"]:
        write(site, source)
    for asset in record["assets"]:
        publish(site, asset["path"], (ROOT / asset["path"]).read_bytes())
    write_record(site, SYNTHETIC, assets=_assets(site))
    write_record(site, record, "ztcf")
    assert _failures(site, browser) == []
    kept = [asset for asset in record["assets"] if asset["path"] != path]
    write_record(site, record, "ztcf", assets=[*kept, publish(site, path)])
    assert any('as "synthetic"' in failure for failure in _failures(site, browser))


def test_only_the_two_existing_explainers_keep_their_old_label() -> None:
    """New assets must say "synthetic"; do not add to this set."""
    assert set(records.LEGACY_EXCEPTIONS) == {"drift-vs-control", "ztcf"}


# --- Page inventory and references -------------------------------------------


def test_published_files_are_gated_even_if_no_page_uses_them(
    site: Path, browser: FakeBrowser
) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    publish(site, "static/explainers/swing-plot.png")
    publish(site, "extra/deep/clip.WEBM")
    publish(site, "media/ordinary.png")
    assert _failures(site, browser) == [
        "extra/deep/clip.WEBM: no publish record covers this asset",
        "static/explainers/swing-plot.png: no publish record covers this asset",
    ]


@pytest.mark.parametrize(
    ("url", "kind", "problem"),
    [
        ("/media/swing.png", "media", "media/swing.png: no publish record"),
        ("/media/swing%2Epng", "media", "media/swing.png: no publish record"),
        ("/media/swing.png", "link", None),
        ("/media/swing.png", "mention", None),
        ("https://example.com/a.mp4", "link", "cannot be checked"),
        ("https://example.com/a.png", "media", "cannot be checked"),
        ("https://example.com/a.mp4", "mention", None),
        ("/media/gone.mp4", "link", "cannot be checked"),
        ("/media/swing%252Emp4", "link", "cannot be checked"),
        ("/../../secret.mp4", "link", "cannot be checked"),
        ("/%2E%2E/scripts/demo.py", "media", "cannot be checked"),
        ("/media/%00.mp4", "link", "cannot be checked"),
        ("data:video/mp4;base64,AAAA", "link", "cannot be checked"),
        ("blob:https://affinedrift.com/1", "media", "cannot be checked"),
        ("blob:https://affinedrift.com/1", "link", None),
        ("https://[bad/a.mp4", "link", "cannot be checked"),
        ("https://example.com/", "link", None),
    ],
)
def test_references_are_resolved_against_the_built_site(
    site: Path, browser: FakeBrowser, url: str, kind: str, problem: str | None
) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    publish(site, "media/swing.png")
    full = f"{ORIGIN}{url}" if url.startswith("/") else url
    browser.references = (gate.Reference(full, kind),)
    failures = _failures(site, browser)
    assert bool(failures) is (problem is not None)
    assert all(str(problem) in failure for failure in failures)


@pytest.mark.parametrize("kind", ["media", "link", "mention"])
def test_any_reference_to_a_recorded_asset_needs_the_label(
    site: Path, browser: FakeBrowser, kind: str
) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    browser.references = (gate.Reference(f"{ORIGIN}/{VIDEO}", kind),)
    browser.sightings = {}
    [first, *_] = _failures(site, browser)
    assert first == (
        "articles/page.html [desktop-light]: the synthetic label of record demo is not "
        "visible: the text is not on the page"
    )


def test_a_page_without_the_asset_needs_no_label(site: Path, browser: FakeBrowser) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    browser.references = ()
    browser.sightings = {}
    assert _failures(site, browser) == []


def test_the_label_must_be_visible_in_every_view(site: Path, browser: FakeBrowser) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    hidden = gate.Sighting(before="", visible=False, reason="covered")
    for view in ("desktop-light", "phone-light", "desktop-dark", "phone-dark"):

        def _hide(views: list[gate.PageView], hidden_in: str = view) -> list[gate.PageView]:
            return [
                replace(item, sightings={"demo": (hidden,)}) if item.view == hidden_in else item
                for item in views
            ]

        browser.edit = _hide
        [failure] = _failures(site, browser)
        assert f"[{view}]" in failure and failure.endswith("covered")


@pytest.mark.parametrize(
    ("before", "passes"),
    [
        ("", True),
        ("Not measured: ", True),
        ("Not ", False),
        ("non-", False),
        ("NOT a ", False),
        ("This isn\u2019t a purely ", False),
    ],
)
def test_denying_the_label_does_not_show_it(
    site: Path, browser: FakeBrowser, before: str, passes: bool
) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    browser.sightings = {"demo": (replace(SHOWN, before=before),)}
    assert (_failures(site, browser) == []) is passes


# --- Failing closed ----------------------------------------------------------


def test_an_empty_page_inventory_fails(site: Path, browser: FakeBrowser) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    (site / "_site/articles/page.html").unlink()
    with pytest.raises(gate.GateError, match="no pages"):
        _failures(site, browser)


def test_a_source_page_that_was_not_built_fails(site: Path, browser: FakeBrowser) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    write(site, "articles/unbuilt.qmd")
    write(site, "articles/_includes/fragment.qmd")
    assert _failures(site, browser) == ["articles/unbuilt.html: this page was not built"]


def test_a_page_problem_fails(site: Path, browser: FakeBrowser) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    browser.problems = ("script did not load",)
    assert "articles/page.html [desktop-light]: script did not load" in _failures(site, browser)


@pytest.mark.parametrize("edit", [lambda views: views[1:], lambda views: [*views, views[0]]])
def test_a_page_the_browser_did_not_report_once_fails(
    site: Path, browser: FakeBrowser, edit: Callable[[list[gate.PageView]], list[gate.PageView]]
) -> None:
    write_record(site, SYNTHETIC, assets=_assets(site))
    browser.edit = edit
    with pytest.raises(gate.GateError, match="exactly once"):
        _failures(site, browser)


@pytest.mark.parametrize("site_url", [None, 3, "", "affinedrift.com", "file:///tmp"])
def test_an_unusable_site_address_fails(site: Path, browser: FakeBrowser, site_url: Any) -> None:
    write_config(site, {**QUARTO, "website": {"site-url": site_url}})
    with pytest.raises(gate.GateError, match="site-url"):
        _failures(site, browser)


REQUEST = gate.ProbeRequest(Path("_site"), ORIGIN, ("a.html",), gate.SCAN_VIEWS, {})


@pytest.mark.parametrize(
    "stdout",
    ["", "{", "[]", '{"results": 3}', '{"results": [{"page": "a.html"}]}'],
)
def test_an_unreadable_browser_report_fails(monkeypatch: pytest.MonkeyPatch, stdout: str) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, stdout, ""),
    )
    with pytest.raises(gate.GateError, match="report"):
        gate.browser_probe(REQUEST)


@pytest.mark.parametrize("error", [FileNotFoundError("node"), subprocess.TimeoutExpired("node", 1)])
def test_a_browser_run_that_cannot_finish_fails(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    def _raise(*args: object, **kwargs: object) -> None:
        raise error

    monkeypatch.setattr(subprocess, "run", _raise)
    with pytest.raises(gate.GateError, match="could not finish"):
        gate.browser_probe(REQUEST)


def test_a_failed_browser_run_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, 1, "", "no browser"),
    )
    with pytest.raises(gate.GateError, match="no browser"):
        gate.browser_probe(REQUEST)


def test_cli_reports_failure_and_success(
    site: Path,
    browser: FakeBrowser,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(gate, "browser_probe", browser)
    assert gate.main(["--root", str(site)]) == 1
    assert UNRECORDED in caplog.text
    write_record(site, SYNTHETIC, assets=_assets(site))
    assert gate.main(["--root", str(site)]) == 0
    assert gate.main(["--root", str(site), "--site", str(site / "elsewhere")]) == 1


@pytest.mark.parametrize("config", [None, "[", "[]", "project: {type: website}"])
def test_unreadable_site_configuration_fails(
    site: Path, browser: FakeBrowser, monkeypatch: pytest.MonkeyPatch, config: str | None
) -> None:
    monkeypatch.setattr(gate, "browser_probe", browser)
    (site / "_quarto.yml").unlink()
    if config is not None:
        (site / "_quarto.yml").write_text(config, encoding="utf-8")
    assert gate.main(["--root", str(site)]) == 1


# --- Repository wiring -------------------------------------------------------


def test_the_repository_records_are_valid_and_cover_the_explainers(tmp_path: Path) -> None:
    loaded, failures = records.load_records(ROOT, date.today())
    assert failures == []
    covered = {asset for record in loaded for asset in record.assets}
    explainers = {
        path.relative_to(ROOT).as_posix() for path in (ROOT / "static/explainers").iterdir()
    }
    assert explainers <= covered
    shutil.copytree(ROOT / "static/explainers", tmp_path / "static/explainers")
    assert gate.published_files(tmp_path, frozenset()) == explainers


COMMAND = "python3 scripts/check_showcase_publish_gate.py"


def _steps(workflow: str, job: str) -> list[dict[str, Any]]:
    text = (ROOT / ".github/workflows" / workflow).read_text(encoding="utf-8")
    steps: list[dict[str, Any]] = yaml.safe_load(text)["jobs"][job]["steps"]
    return steps


def _index(steps: list[dict[str, Any]], key: str, start: str) -> int:
    [index] = [i for i, step in enumerate(steps) if str(step.get(key, "")).startswith(start)]
    return index


def test_deploy_runs_the_gate_on_the_final_build_before_upload() -> None:
    steps = _steps("deploy-website.yml", "build")
    index = _index(steps, "run", COMMAND)
    assert not {"if", "continue-on-error"} & steps[index].keys()
    assert _index(steps, "name", "Render Website") < index
    assert _index(steps, "name", "Minify deploy frontend assets") < index
    assert _index(steps, "name", "Prune internal artifacts") < index
    assert index < _index(steps, "uses", "actions/upload-pages-artifact")


def test_pull_requests_run_the_gate_and_its_browser_tests() -> None:
    steps = _steps("ci-standard.yml", "e2e-tests")
    built = "steps.e2e_changes.outputs.run == 'true'"
    tests = "python -m pytest tests/test_showcase_rendered_labels_6428.py"
    for index in (_index(steps, "run", COMMAND), _index(steps, "run", tests)):
        assert steps[index]["if"] == built
        assert "continue-on-error" not in steps[index]
        assert index > _index(steps, "name", "Sync Frontend Assets")


@pytest.mark.parametrize(
    "path",
    [
        "evidence/showcase_records/ztcf.json",
        "static/explainers/new.mp4",
        "static/showcase/new.png",
        "scripts/check_showcase_publish_gate.py",
        "scripts/showcase_publish_records.py",
        "scripts/showcase_render_probe.js",
        "tests/test_showcase_rendered_labels_6428.py",
        "tests/showcase_gate_support.py",
    ],
)
def test_changes_to_the_gate_or_its_assets_trigger_the_browser_lane(path: str) -> None:
    from scripts.e2e_relevant_paths import is_e2e_relevant

    assert is_e2e_relevant(path)
