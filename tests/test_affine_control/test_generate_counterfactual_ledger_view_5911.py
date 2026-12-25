"""Failing-first suite for the #5911 WP-3 ledger-view export CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import generate_counterfactual_ledger_view as cli
from src.affine_control.counterfactual_ledger_view import (
    LedgerViewProjectionError,
    project_ledger_view,
)
from src.affine_control.counterfactual_teaching_bundle import (
    TEACHING_BUNDLE_SETTINGS_PATH,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)

PREVIOUS = b"previous artifact\r\n"


def _bad_settings(tmp_path: Path) -> Path:
    raw = json.loads(TEACHING_BUNDLE_SETTINGS_PATH.read_text(encoding="utf-8"))
    del raw["issue"]
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def _assert_rejected(
    argv: list[str], out: Path, capsys: pytest.CaptureFixture[str], *, previous: bytes | None
) -> str:
    """Run the CLI, require a clean refusal that leaves the directory as it was."""
    if previous is not None:
        out.write_bytes(previous)
    before = sorted(out.parent.iterdir())
    assert cli.main([*argv, "--out", str(out)]) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("ledger view rejected: ")
    assert captured.out == ""
    assert sorted(out.parent.iterdir()) == before
    if previous is not None:
        assert out.read_bytes() == previous
    return captured.err


def test_cli_writes_exactly_the_projected_view(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "view.json"
    assert cli.main(["--out", str(out)]) == 0
    settings = load_teaching_bundle_settings()
    expected = project_ledger_view(build_teaching_bundle(settings), plant=settings.plant)
    text = out.read_bytes().decode("utf-8")
    view = json.loads(text)
    assert view == expected
    assert text == json.dumps(view, sort_keys=True) + "\n"
    assert capsys.readouterr().out == f"wrote {out} ({len(view['time_s'])} frames)\n"
    assert list(tmp_path.iterdir()) == [out]


def test_cli_output_is_byte_identical_across_runs(tmp_path: Path) -> None:
    first, second = tmp_path / "first.json", tmp_path / "second.json"
    assert cli.main(["--out", str(first)]) == 0
    assert cli.main(["--out", str(second)]) == 0
    assert first.read_bytes() == second.read_bytes()


@pytest.mark.parametrize("previous", [None, PREVIOUS])
def test_cli_refuses_bad_settings_without_touching_the_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], previous: bytes | None
) -> None:
    argv = ["--settings", str(_bad_settings(tmp_path))]
    _assert_rejected(argv, tmp_path / "view.json", capsys, previous=previous)


@pytest.mark.parametrize("previous", [None, PREVIOUS])
def test_cli_reports_a_projection_failure_and_writes_nothing(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    previous: bytes | None,
) -> None:
    message = "row 3: power residual exceeds 1e-11"

    def refuse(bundle: object, *, plant: object) -> dict[str, object]:
        raise LedgerViewProjectionError(message)

    monkeypatch.setattr(cli, "project_ledger_view", refuse)
    err = _assert_rejected([], tmp_path / "view.json", capsys, previous=previous)
    assert message in err


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_cli_never_serialises_a_non_finite_value(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    value: float,
) -> None:
    def poisoned(bundle: object, *, plant: object) -> dict[str, object]:
        return {"time_s": [value]}

    monkeypatch.setattr(cli, "project_ledger_view", poisoned)
    _assert_rejected([], tmp_path / "view.json", capsys, previous=PREVIOUS)


def test_failed_replace_keeps_the_old_file_and_removes_the_temp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "view.json"
    out.write_bytes(PREVIOUS)

    def fail(source: Path, target: Path) -> None:
        assert Path(source).parent == out.parent
        raise OSError("disk full")

    monkeypatch.setattr(cli.os, "replace", fail)
    with pytest.raises(OSError, match="disk full"):
        cli.main(["--out", str(out)])
    assert out.read_bytes() == PREVIOUS
    assert list(tmp_path.iterdir()) == [out]


def test_cli_requires_an_output_path() -> None:
    with pytest.raises(SystemExit) as caught:
        cli.main([])
    assert caught.value.code == 2
