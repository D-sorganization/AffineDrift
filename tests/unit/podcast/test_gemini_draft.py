"""Tests for the concrete Gemini script-drafter provider binding (#6275, deliverable 1)."""

from __future__ import annotations

import json
import math
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
import requests

from scripts.podcast import generate_episode as ge
from src.tools.podcast import gemini_draft as gd
from src.tools.podcast import script_draft as sd
from src.tools.podcast.allowlist import SourceAllowlist
from src.tools.podcast.episode_script import HOSTS, REQUIRED_KEYS, Claim, ScriptError

pytestmark = pytest.mark.unit
KEY, MODEL = "gemini-draft-secret-0123456789", "gemini-2.5-flash"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
ENV = {"GEMINI_API_KEY": KEY, "GEMINI_SCRIPT_MODEL": MODEL}
SITE, LID = "/articles/putting-roll-models.html", "ep002-putting-roll"
PUBLIC = SourceAllowlist(frozenset({SITE}), frozenset(), frozenset(), ())
ALLOW = f"site_paths: [{SITE}]\nrepo_revisions: []\nrepo_files: []\nrepo_directories: []\n"
ARTICLE = "ZTCF and ZVCF compare torque and velocity on usga-stimp-roll/1 greens.\n"
REF = "articles-putting-roll-models-01"
CLAIM = Claim(REF, ARTICLE.strip(), f"https://affinedrift.com{SITE}", ARTICLE.strip())
CUES = [
    {"written": w, "spoken": s}
    for w, s in (("ZTCF", "z t c f"), ("ZVCF", "z v c f"), ("usga-stimp-roll/1", "stimp one"))
]


def _doc() -> dict[str, Any]:
    cl = {"ref": REF, "text": "ZTCF.", "source": CLAIM.source_url, "passage": CLAIM.passage}
    t1 = {"speaker": "host_a", "text": "ZTCF, ZVCF, usga-stimp-roll/1.", "claims": [REF]}
    return {
        "lesson_id": LID,
        "title": "Putting Roll Counterfactuals",
        "learning_objective": "Compare ZTCF and ZVCF on a putting roll.",
        "recall_question": "What does usga-stimp-roll/1 measure?",
        "pronunciation_cues": [dict(c) for c in CUES],
        "claims": [cl],
        "turns": [t1, {"speaker": "host_b", "text": "Both counterfactuals stay grounded."}],
    }


def _resp(status: int = 200, body: str = "") -> requests.Response:
    r = requests.Response()
    r.status_code, r._content, r.raw = status, body.encode("utf-8"), BytesIO()
    return r


def _cand(text: str, finish: str = "STOP") -> str:
    return json.dumps(
        {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": finish}]}
    )


class FakeSession(requests.Session):
    def __init__(self, replies: list[Any]) -> None:
        super().__init__()
        self.replies, self.calls = list(replies), []

    def post(self, url: str, **kwargs: Any) -> requests.Response:
        self.calls.append({"url": url, **kwargs})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def test_config_and_env_guards_enforce_contracts_and_hide_key() -> None:
    cfg = gd.load_config(ENV)
    assert cfg.request_url() == URL and KEY not in repr(cfg)
    assert gd.provider_from_environment({}) is None
    assert isinstance(gd.provider_from_environment(ENV), gd.GeminiScriptDrafter)
    for part, missing in (
        ({"GEMINI_API_KEY": KEY}, "GEMINI_SCRIPT_MODEL"),
        ({"GEMINI_SCRIPT_MODEL": MODEL}, "GEMINI_API_KEY"),
    ):
        with pytest.raises(gd.GeminiDraftError, match=missing) as info:
            gd.provider_from_environment(part)
        assert KEY not in str(info.value)
    for bad_key in ("", "bad\nkey", True):
        with pytest.raises(gd.GeminiDraftError, match="GEMINI_API_KEY"):
            gd.GeminiDraftConfig(bad_key, MODEL)  # type: ignore[arg-type]
    for bad_model in ("bad/model", ""):
        with pytest.raises(gd.GeminiDraftError, match="GEMINI_SCRIPT_MODEL"):
            gd.GeminiDraftConfig(KEY, bad_model)
    for bad_timeout in (True, 0.0, math.nan, math.inf):
        with pytest.raises(gd.GeminiDraftError, match="timeout_seconds"):
            gd.GeminiDraftConfig(KEY, MODEL, bad_timeout)
    bad = (
        (lambda: gd.GeminiScriptDrafter("x", FakeSession([])), "GeminiDraftConfig"),  # type: ignore[arg-type]
        (lambda: gd.GeminiScriptDrafter(cfg, object()), "requests.Session"),  # type: ignore[arg-type]
    )
    for call, match in bad:
        with pytest.raises(gd.GeminiDraftError, match=match):
            call()


def test_build_request_declares_nested_schema_and_gate_rules() -> None:
    req = gd.build_request(LID, (CLAIM,))
    cfg = req["generationConfig"]
    assert cfg["responseMimeType"] == "application/json"
    schema = cfg["responseSchema"]
    assert schema["type"] == "OBJECT" and set(schema["properties"]) == REQUIRED_KEYS
    assert set(schema["required"]) == REQUIRED_KEYS
    cue_item = schema["properties"]["pronunciation_cues"]["items"]
    assert set(cue_item["properties"]) == {"written", "spoken"}
    assert set(cue_item["required"]) == {"written", "spoken"}
    claim_item = schema["properties"]["claims"]["items"]
    assert set(claim_item["properties"]) == {"ref", "text", "source", "passage"}
    assert set(claim_item["required"]) == {"ref", "text", "source", "passage"}
    turn_item = schema["properties"]["turns"]["items"]
    assert set(turn_item["properties"]) == {"speaker", "text", "claims"}
    assert set(turn_item["required"]) == {"speaker", "text"}
    assert turn_item["properties"]["speaker"]["enum"] == list(HOSTS)
    assert turn_item["properties"]["claims"]["type"] == "ARRAY"
    prompt = req["contents"][0]["parts"][0]["text"]
    expected = (
        LID,
        REF,
        CLAIM.passage,
        "ZTCF",
        "ZVCF",
        "usga-stimp-roll/1",
        "written",
        "spoken",
        "speaker",
        "text",
        "claims",
        "ref",
        "source",
        "passage",
        "only claims cited",
        "every listed cue",
        "cite every listed claim",
    )
    assert all(token in prompt for token in expected)
    schema["required"].clear()
    assert set(
        gd.build_request(LID, (CLAIM,))["generationConfig"]["responseSchema"]["required"]
    ) == (REQUIRED_KEYS)


def test_build_request_validates_inputs() -> None:
    for call, match in (
        (lambda: gd.build_request(True, (CLAIM,)), "lesson_id"),  # type: ignore[arg-type]
        (lambda: gd.build_request("bad", (CLAIM,)), "lesson_id"),
        (lambda: gd.build_request(LID, ()), "claims"),
        (lambda: gd.build_request(LID, [CLAIM]), "claims"),  # type: ignore[arg-type]
        (lambda: gd.build_request(LID, ("bad",)), "claims"),  # type: ignore[arg-type]
    ):
        with pytest.raises(gd.GeminiDraftError, match=match):
            call()


def test_draft_posts_with_header_key_and_refuses_bad_replies() -> None:
    cfg = gd.load_config(ENV)
    sess = FakeSession([_resp(200, _cand(json.dumps(_doc())))])
    assert gd.GeminiScriptDrafter(cfg, sess).draft(lesson_id=LID, claims=(CLAIM,)) == _doc()
    call = sess.calls[0]
    assert call["url"] == URL and KEY not in call["url"] and call["allow_redirects"] is False
    assert call["headers"] == {"x-goog-api-key": KEY} and call["timeout"] == cfg.timeout_seconds
    bad: list[tuple[Any, str]] = [
        (requests.Timeout("slow"), "timed out"),
        (requests.ConnectionError("down"), "transport error"),
        (_resp(401, f"bad key {KEY}"), "HTTP 401"),
        (_resp(500, f"err {KEY}"), "HTTP 500"),
        (_resp(200, "not-json"), "not JSON"),
        (_resp(200, "[]"), "not an object"),
        (_resp(200, json.dumps({"candidates": []})), "no candidate"),
        (_resp(200, json.dumps({"candidates": [{}, {}]})), "more than one"),
        (_resp(200, _cand("{}", "MAX_TOKENS")), "finishReason"),
        (
            _resp(200, json.dumps({"candidates": [{"content": {"parts": [{"text": "{}"}]}}]})),
            "finishReason",
        ),
        (
            _resp(200, json.dumps({"candidates": [{"content": {}, "finishReason": "STOP"}]})),
            "no text",
        ),
        (_resp(200, _cand("   ")), "empty"),
        (_resp(200, _cand("{not-json")), "not valid JSON"),
        (_resp(200, _cand("[1, 2]")), "JSON object"),
    ]
    for reply, match in bad:
        with pytest.raises(gd.GeminiDraftError, match=match) as info:
            gd.GeminiScriptDrafter(cfg, FakeSession([reply])).draft(lesson_id=LID, claims=(CLAIM,))
        assert KEY not in str(info.value)


def test_end_to_end_draft_cli_and_forged_record_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "articles").mkdir()
    (tmp_path / "articles/putting-roll-models.qmd").write_text(ARTICLE, encoding="utf-8")
    (tmp_path / "allowlist.yaml").write_text(ALLOW, encoding="utf-8")
    sp, rp = tmp_path / "ep002.yaml", tmp_path / "ep002.md"
    monkeypatch.setattr(ge, "ROOT", tmp_path)
    for var in gd.GEMINI_DRAFT_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    base = [str(sp), f"--allowlist={tmp_path / 'allowlist.yaml'}", f"--output={rp}"]
    draft = [*base, "--draft", f"--lesson-id={LID}"]
    assert ge.main(draft) == 1 and "drafter" in capsys.readouterr().err.lower()
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    assert ge.main(draft) == 1
    err = capsys.readouterr().err
    assert "GEMINI_SCRIPT_MODEL" in err and KEY not in err
    monkeypatch.setenv("GEMINI_SCRIPT_MODEL", MODEL)
    forged = _doc()
    forged["claims"][0]["passage"] = "Forged passage not in article."
    for payload, ok, msg in ((forged, 1, "passage"), (_doc(), 0, "")):
        monkeypatch.setattr(
            gd, "_new_session", lambda p=payload: FakeSession([_resp(200, _cand(json.dumps(p)))])
        )
        assert ge.main(draft) == ok
        if msg:
            assert not sp.exists() and msg in capsys.readouterr().err.lower()
    assert ge.main([*base, "--check"]) == 0
    ctx, targets = sd.DraftContext(PUBLIC, tmp_path), sd.DraftTargets(sp, rp)
    assert sd.verify_drafted_script(targets, ctx).script.lesson_id == LID
    sp.write_text(sp.read_text("utf-8").replace("ZTCF.", "Forged.") + "\n", encoding="utf-8")
    with pytest.raises(ScriptError, match="stale"):
        sd.verify_drafted_script(targets, ctx)
