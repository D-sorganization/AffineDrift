"""Private teaching page contract. Rendering itself is exercised in the browser suite."""

import json
from pathlib import Path

from scripts import render_counterfactual_views as page
from src.affine_control.counterfactual_ledger_view import project_ledger_view
from src.affine_control.counterfactual_teaching_bundle import (
    TEACHING_BUNDLE_SETTINGS_PATH,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)


def test_one_teaching_run_supplies_both_views() -> None:
    settings = load_teaching_bundle_settings()
    bundle = build_teaching_bundle(settings)
    payload = json.loads(page.page_data(TEACHING_BUNDLE_SETTINGS_PATH))
    assert payload["ledger"] == project_ledger_view(bundle, plant=settings.plant)
    keys = "provenance control_hold t q v u_ref u_rollout x_ref_0 x_rollout_0".split()
    assert payload["trajectory"] == {k: bundle[k] for k in keys}
    assert "rollouts" not in payload["ledger"]


def test_invalid_preload_does_not_overwrite_previous_render(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    raw = json.loads(TEACHING_BUNDLE_SETTINGS_PATH.read_text(encoding="utf-8"))
    bad.write_text(json.dumps({**raw, "q0_rad": [0.3, 0.1]}), encoding="utf-8")
    out = tmp_path / "view.html"
    out.write_bytes(b"previous")
    assert page.main(["--settings", str(bad), "--out", str(out)]) == 1
    assert out.read_bytes() == b"previous"
