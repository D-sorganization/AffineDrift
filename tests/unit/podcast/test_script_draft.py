"""Tests for claim-grounded podcast script drafting and verification (#6275)."""

from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts.podcast import generate_episode as ge
from src.tools.podcast import script_draft as sd
from src.tools.podcast.allowlist import SourceAllowlist
from src.tools.podcast.claim_extraction import ExtractionError, ExtractionLimits
from src.tools.podcast.episode_script import Claim, ScriptError, load_script

pytestmark = pytest.mark.unit
SITE = "/articles/putting-roll-models.html"
LID = "ep002-putting-roll"
PUBLIC = SourceAllowlist(frozenset({SITE}), frozenset(), frozenset(), ())
ALLOW = f"site_paths: [{SITE}]\nrepo_revisions: []\nrepo_files: []\nrepo_directories: []\n"
ARTICLE = "ZTCF and ZVCF compare torque and velocity on usga-stimp-roll/1 greens.\n"
CUES = [
    dict(written=w, spoken=s)
    for w, s in (("ZTCF", "z t c f"), ("ZVCF", "z v c f"), ("usga-stimp-roll/1", "stimp one"))
]


class FakeDrafter:
    def __init__(self, mut: Callable[[Any], Any] | None = None, fail: Exception | None = None):
        self.calls: list[tuple[str, tuple[Claim, ...]]] = []
        self._mut, self._fail = mut, fail

    def draft(self, *, lesson_id: str, claims: tuple[Claim, ...]) -> Any:
        self.calls.append((lesson_id, claims))
        if self._fail is not None:
            raise self._fail
        c = claims[0]
        cl = {"ref": c.ref, "text": "ZTCF.", "source": c.source_url, "passage": c.passage}
        t1 = {"speaker": "host_a", "text": "ZTCF, ZVCF, usga-stimp-roll/1.", "claims": [c.ref]}
        doc = {
            "lesson_id": lesson_id,
            "title": "Putting Roll Counterfactuals",
            "learning_objective": "Compare ZTCF and ZVCF on a putting roll.",
            "recall_question": "What does usga-stimp-roll/1 measure?",
            "pronunciation_cues": [dict(x) for x in CUES],
            "claims": [cl],
            "turns": [t1, {"speaker": "host_b", "text": "Both counterfactuals stay grounded."}],
        }
        return self._mut(doc) if self._mut is not None else doc


def _setup(root: Path, *, overwrite: bool = False) -> tuple[sd.DraftTargets, sd.DraftContext]:
    (root / "articles").mkdir(parents=True, exist_ok=True)
    (root / "articles/putting-roll-models.qmd").write_text(ARTICLE, encoding="utf-8")
    (root / "allowlist.yaml").write_text(ALLOW, encoding="utf-8")
    t = sd.DraftTargets(root / "ep002.yaml", root / "ep002.md", overwrite)
    return t, sd.DraftContext(PUBLIC, root)


def _forge(doc: dict[str, Any], field: str, val: str) -> dict[str, Any]:
    doc["claims"][0][field] = val
    if field == "ref":
        doc["turns"][0]["claims"] = [val]
    return doc


def test_draft_extracts_validates_writes_and_verifies(tmp_path: Path) -> None:
    t, ctx = _setup(tmp_path)
    drafter = FakeDrafter()
    res = sd.draft_episode_script(LID, drafter, t, ctx)
    assert drafter.calls[0][0] == LID and len(drafter.calls) == 1
    assert t.script_path.read_text("utf-8") == res.yaml_text
    assert t.review_path.read_text("utf-8") == res.review_text
    assert (
        load_script(t.script_path, PUBLIC) == res.script and sd.verify_drafted_script(t, ctx) == res
    )


def test_draft_refuses_forged_output_provider_errors_and_overwrite(tmp_path: Path) -> None:
    bad: list[tuple[Callable[[dict[str, Any]], Any], str]] = [
        (lambda d: _forge(d, "ref", "forged-01"), "extracted"),
        (lambda d: _forge(d, "passage", "Altered."), "passage"),
        (lambda d: _forge(d, "source", "https://evil.test/x.html"), "public"),
        (lambda d: d.__setitem__("lesson_id", "ep999-wrong") or d, "lesson_id"),
        (lambda d: d.__setitem__("pronunciation_cues", d["pronunciation_cues"][:2]) or d, "uncued"),
        (lambda d: d.__setitem__("recall_question", "Not a question") or d, "question"),
        (lambda _d: ["not", "a", "mapping"], "exact"),
    ]
    for idx, (mut, match) in enumerate(bad):
        t, ctx = _setup(tmp_path / f"b{idx}")
        with pytest.raises(ScriptError, match=match):
            sd.draft_episode_script(LID, FakeDrafter(mut), t, ctx)
        assert not t.script_path.exists() and not t.review_path.exists()
    t, ctx = _setup(tmp_path / "err")
    for err, match in ((RuntimeError("x"), "RuntimeError"), (ScriptError("custom"), "custom")):
        with pytest.raises(ScriptError, match=match):
            sd.draft_episode_script(LID, FakeDrafter(fail=err), t, ctx)
    t.script_path.write_text("existing: true\n", encoding="utf-8")
    drafter = FakeDrafter()
    with pytest.raises(ScriptError, match="already exists"):
        sd.draft_episode_script(LID, drafter, t, ctx)
    assert drafter.calls == [] and t.script_path.read_text("utf-8") == "existing: true\n"
    over = sd.DraftTargets(t.script_path, t.review_path, True)
    assert sd.draft_episode_script(LID, drafter, over, ctx).script.lesson_id == LID


def _edit_yaml(p: Path, fn: Callable[[dict[str, Any]], Any]) -> None:
    doc = yaml.safe_load(p.read_text("utf-8"))
    fn(doc)
    p.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")


def test_verify_refuses_forged_yaml_and_stale_review(tmp_path: Path) -> None:
    ed = _edit_yaml
    tampers: list[tuple[Callable[[sd.DraftTargets], Any], str]] = [
        (lambda t: ed(t.script_path, lambda d: _forge(d, "passage", "Forged.")), "passage"),
        (lambda t: ed(t.script_path, lambda d: _forge(d, "ref", "forged-01")), "extracted"),
        (lambda t: ed(t.script_path, lambda d: d["pronunciation_cues"].pop()), "uncued"),
        (lambda t: t.script_path.write_text(":\t[\n", encoding="utf-8"), "cannot read"),
        (lambda t: t.script_path.unlink(), "missing"),
        (lambda t: t.review_path.write_text("# Forged\n", encoding="utf-8"), "stale"),
        (lambda t: t.review_path.unlink(), "missing"),
    ]
    for idx, (tamper, match) in enumerate(tampers):
        t, ctx = _setup(tmp_path / f"t{idx}")
        sd.draft_episode_script(LID, FakeDrafter(), t, ctx)
        tamper(t)
        with pytest.raises(ScriptError, match=match):
            sd.verify_drafted_script(t, ctx)


def test_contract_guards_reject_bad_types_bools_and_paths(tmp_path: Path) -> None:
    t, ctx = _setup(tmp_path)
    same, ok = tmp_path / "same.yaml", FakeDrafter()
    for call, exc, match in (
        (lambda: sd.DraftTargets("a.yaml", same), ScriptError, "Path"),
        (lambda: sd.DraftTargets(same, same), ScriptError, "distinct"),
        (lambda: sd.DraftTargets(same, tmp_path / "r.md", 1), ScriptError, "bool"),
        (lambda: sd.DraftContext("bad", tmp_path), ScriptError, "SourceAllowlist"),
        (lambda: sd.DraftContext(PUBLIC, tmp_path / "missing"), ScriptError, "directory"),
        (lambda: sd.DraftContext(PUBLIC, tmp_path, "bad"), ScriptError, "ExtractionLimits"),
        (lambda: ExtractionLimits(min_words=True), ExtractionError, "min_words"),
        (lambda: ExtractionLimits(max_claims=math.nan), ExtractionError, "max_claims"),
        (lambda: sd.script_to_yaml("bad"), ScriptError, "EpisodeScript"),
        (lambda: sd.draft_episode_script(True, ok, t, ctx), ScriptError, "lesson_id"),
        (lambda: sd.draft_episode_script("bad", ok, t, ctx), ScriptError, "lesson_id"),
        (lambda: sd.draft_episode_script("ep002-x", object(), t, ctx), ScriptError, "drafter"),
        (lambda: sd.verify_drafted_script("bad", ctx), ScriptError, "DraftTargets"),
        (lambda: sd.verify_drafted_script(t, "bad"), ScriptError, "DraftContext"),
    ):
        with pytest.raises(exc, match=match):
            call()


def test_cli_draft_mode_gates_provider_and_round_trips_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    t, _ = _setup(tmp_path)
    monkeypatch.setattr(ge, "ROOT", tmp_path)
    base = [
        str(t.script_path),
        f"--allowlist={tmp_path / 'allowlist.yaml'}",
        f"--output={t.review_path}",
    ]
    draft = [*base, "--draft", f"--lesson-id={LID}"]
    assert ge.main([*base, "--draft"], drafter=FakeDrafter()) == 1
    assert "lesson-id" in capsys.readouterr().err.lower()
    assert ge.main(draft) == 1 and not t.script_path.exists()
    assert "drafter" in capsys.readouterr().err.lower()
    assert ge.main(draft, drafter=FakeDrafter()) == 0 and ge.main([*base, "--check"]) == 0
    assert ge.main(draft, drafter=FakeDrafter()) == 1
    assert ge.main([*draft, "--overwrite"], drafter=FakeDrafter()) == 0
    assert ge.main([*draft, "--min-words=1", "--overwrite"], drafter=FakeDrafter()) == 1
