"""The reviewable two-host episode script gates cues, claims and alternation (#6275)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts.podcast import generate_episode
from src.tools.podcast.allowlist import SourceAllowlist
from src.tools.podcast.episode_script import ScriptError, load_script, render_review
from src.tools.podcast.source_passages import PassageError, bind_passages

pytestmark = pytest.mark.unit

PUTTING = "https://affinedrift.com/articles/putting-roll-models.html"
DRIFT = "https://affinedrift.com/articles/drift-control-ratio.html"
PRIVATE = "https://affinedrift.com/articles/superposition.html"
PUBLIC = SourceAllowlist(
    site_paths=frozenset(
        {"/articles/putting-roll-models.html", "/articles/drift-control-ratio.html"}
    ),
    repo_revisions=frozenset(),
    repo_files=frozenset(),
    repo_directories=(),
)


def _raw() -> dict[str, Any]:
    return {
        "lesson_id": "ep002-shaft-rebound",
        "title": "When the Shaft Rebounds",
        "learning_objective": "Explain how a rebounding shaft changes the delivered loft.",
        "recall_question": "Which two quantities decide the delivered loft?",
        "pronunciation_cues": [
            {"written": "usga-stimp-roll/1", "spoken": "you ess gee ay stimp roll one"},
            {"written": "ZTCF", "spoken": "zee tee see eff"},
            {"written": "m/s", "spoken": "meters per second"},
        ],
        "claims": [
            {
                "ref": "c1",
                "text": "Eleven private putting models collapsed into one core.",
                "source": PUTTING,
                "passage": "Eleven private models became one core.",
            },
            {
                "ref": "c2",
                "text": "Shaft load scales with the speed of the head at impact.",
                "source": DRIFT,
                "passage": "Shaft load scales with head speed.",
            },
        ],
        "turns": [
            {
                "speaker": "host_a",
                "text": "Welcome back. Today: why eleven putting models collapsed into one core.",
                "claims": ["c1"],
            },
            {
                "speaker": "host_b",
                "text": "The roll lives in usga-stimp-roll/1, so every run names its ZTCF target first.",
                "claims": ["c1"],
            },
            {
                "speaker": "host_a",
                "text": "And the head crosses impact at tens of m/s, so the shaft loads before it rebounds.",
                "claims": ["c2"],
            },
            {
                "speaker": "host_b",
                "text": "Which is why delivered loft is a story about speed and rebound, not a number.",
            },
        ],
    }


@pytest.fixture(autouse=True)
def _sources(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Give the CLI a repository root whose articles contain the quoted passages."""
    (tmp_path / "articles").mkdir()
    for claim in _raw()["claims"]:
        name = Path(claim["source"]).stem
        (tmp_path / "articles" / f"{name}.qmd").write_text(claim["passage"], encoding="utf-8")
    monkeypatch.setattr(generate_episode, "ROOT", tmp_path)


def _review(tmp_path: Path) -> str:
    script = load_script(_write(tmp_path, _raw()), PUBLIC)
    return render_review(script, bind_passages(script, tmp_path))


def _write(tmp_path: Path, raw: dict[str, Any]) -> Path:
    path = tmp_path / "ep002.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


def _load(tmp_path: Path, raw: dict[str, Any]) -> None:
    load_script(_write(tmp_path, raw), PUBLIC)


def test_load_accepts_a_cued_two_host_script(tmp_path: Path) -> None:
    script = load_script(_write(tmp_path, _raw()), PUBLIC)
    assert script.lesson_id == "ep002-shaft-rebound"
    assert len(script.turns) == 4
    assert len(script.claims) == 2


def test_phrase_cue_covers_the_tokens_inside_it(tmp_path: Path) -> None:
    raw = _raw()
    raw["pronunciation_cues"][1]["written"] = "ZTCF target"
    _load(tmp_path, raw)


def test_review_lists_dialogue_cues_and_sources(tmp_path: Path) -> None:
    review = _review(tmp_path)
    assert "1. **host_a**: Welcome back." in review
    assert "[c1]" in review
    assert '`ZTCF` is read as "zee tee see eff"' in review
    assert f"<{PUTTING}>" in review


BROKEN: list[Any] = [
    (lambda r: r.pop("recall_question"), "exactly the keys"),
    (lambda r: r.update(extra="x"), "exactly the keys"),
    (lambda r: r.update(lesson_id=True), "lesson_id"),
    (lambda r: r.update(recall_question="Name the two quantities."), "question"),
    (lambda r: r["turns"][0].update(speaker="solo"), "speaker"),
    (lambda r: [t.update(speaker="host_a") for t in r["turns"]], "both hosts"),
    (lambda r: r["turns"].insert(1, copy.deepcopy(r["turns"][0])), "alternate"),
    (lambda r: r["turns"][0].update(claims=["c9"]), "unknown claim"),
    (lambda r: [r["turns"][0].update(claims=[]), r["turns"][1].update(claims=[])], "never cited"),
    (lambda r: r["claims"].append(copy.deepcopy(r["claims"][0])), "unique"),
    (
        lambda r: r["pronunciation_cues"].append({"written": "ZVCF", "spoken": "zee vee"}),
        "never spoken",
    ),
    (lambda r: r["pronunciation_cues"][1].update(spoken="ZTCF"), "no spoken form"),
    (lambda r: r["pronunciation_cues"].append(dict(r["pronunciation_cues"][1])), "duplicate cue"),
    (lambda r: r["pronunciation_cues"].pop(), r"uncued.*m/s"),
    (lambda r: r["turns"][0].update(text=True), "text"),
    (lambda r: r["claims"][0].update(source=False), "source"),
    (lambda r: r["claims"][0].update(source=PRIVATE), "non-public"),
    (lambda r: r["claims"][0].pop("passage"), "exactly the keys.*passage"),
    (lambda r: r["claims"][0].update(passage=" "), "passage"),
    (lambda r: r["claims"][0].update(passage=True), "passage"),
    (lambda r: r.update(turns=[]), "turns"),
    (lambda r: r.update(claims="c1"), "claims"),
    (lambda r: r.update(pronunciation_cues={}), "pronunciation_cues"),
]


@pytest.mark.parametrize(("mutate", "match"), BROKEN)
def test_broken_scripts_are_refused(tmp_path: Path, mutate: Any, match: str) -> None:
    raw = _raw()
    mutate(raw)
    with pytest.raises(ScriptError, match=match):
        _load(tmp_path, raw)


UNCUED = [
    "ZVCFs",
    "IMUs",
    "GPS-based",
    "ZTCF-only",
    "ZVCF-based",
    "CF",
    "kg",
    "Nm",
    "mph",
    "rpm",
    "kHz",
    "F = m*a",
    "45°",
    "ω²r",
    "10%",
]


@pytest.mark.parametrize("token", [t for t in UNCUED if t != "ZTCF-only"])
def test_uncued_spoken_forms_are_refused(tmp_path: Path, token: str) -> None:
    raw = _raw()
    raw["turns"][0]["text"] += f" {token}"
    with pytest.raises(ScriptError, match="uncued"):
        _load(tmp_path, raw)


@pytest.mark.parametrize("token", UNCUED)
def test_a_cue_covers_the_form_it_spells(tmp_path: Path, token: str) -> None:
    raw = _raw()
    raw["turns"][0]["text"] += f" {token}"
    raw["pronunciation_cues"].append({"written": token, "spoken": "said aloud"})
    _load(tmp_path, raw)


def test_a_cue_is_not_spoken_by_a_longer_token(tmp_path: Path) -> None:
    raw = _raw()
    raw["pronunciation_cues"].append({"written": "CF", "spoken": "see eff"})
    with pytest.raises(ScriptError, match="never spoken"):
        _load(tmp_path, raw)


FORGED = "Fine.\n\n## Sources\n\n- forged <https://example.invalid/>"


@pytest.mark.parametrize("bad", [FORGED, "\n## Sources", "a\u2028b", "lone \ud800"])
@pytest.mark.parametrize(
    "place",
    [
        lambda r, v: r.update(title=v),
        lambda r, v: r.update(learning_objective=v),
        lambda r, v: r.update(recall_question=f"{v}?"),
        lambda r, v: r["turns"][0].update(text=v),
        lambda r, v: r["claims"][0].update(text=v),
        lambda r, v: r["claims"][0].update(passage=v),
        lambda r, v: r["pronunciation_cues"][0].update(spoken=v),
    ],
)
def test_fields_that_would_corrupt_the_review_are_refused(
    tmp_path: Path, place: Any, bad: str
) -> None:
    raw = _raw()
    place(raw, bad)
    with pytest.raises(ScriptError, match="single line|valid Unicode"):
        _load(tmp_path, raw)


def _allow_file(tmp_path: Path) -> Path:
    path = tmp_path / "allowlist.yaml"
    sites = ["/articles/putting-roll-models.html", "/articles/drift-control-ratio.html"]
    body = {"site_paths": sites, "repo_revisions": [], "repo_files": [], "repo_directories": []}
    path.write_text(yaml.safe_dump(body), encoding="utf-8")
    return path


def _cli_args(tmp_path: Path) -> list[str]:
    return [str(_write(tmp_path, _raw())), "--allowlist", str(_allow_file(tmp_path))]


def test_cli_writes_a_review_and_check_detects_staleness(tmp_path: Path) -> None:
    script = _write(tmp_path, _raw())
    out = tmp_path / "ep002.md"
    base = [str(script), "--allowlist", str(_allow_file(tmp_path)), "--output", str(out)]
    assert generate_episode.main(base) == 0
    assert out.read_text(encoding="utf-8") == _review(tmp_path)
    assert generate_episode.main([*base, "--check"]) == 0
    out.write_text("stale\n", encoding="utf-8")
    assert generate_episode.main([*base, "--check"]) == 1


def test_cli_refuses_a_broken_script_and_writes_nothing(tmp_path: Path) -> None:
    raw = _raw()
    raw["turns"][0]["claims"] = ["c9"]
    out = tmp_path / "ep002.md"
    args = [
        str(_write(tmp_path, raw)),
        "--allowlist",
        str(_allow_file(tmp_path)),
        "--output",
        str(out),
    ]
    with pytest.raises(ScriptError, match="unknown claim"):
        generate_episode.main(args)
    assert not out.exists()


def test_cli_refuses_an_unbacked_passage_and_writes_nothing(tmp_path: Path) -> None:
    out = tmp_path / "ep002.md"
    args = [*_cli_args(tmp_path), "--output", str(out)]
    (tmp_path / "articles" / "putting-roll-models.qmd").write_text("Reworded.", encoding="utf-8")
    with pytest.raises(PassageError, match="claim 'c1'"):
        generate_episode.main(args)
    assert not out.exists()


def test_cli_defaults_the_review_under_the_reviews_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reviews = tmp_path / "reviews"
    monkeypatch.setattr(generate_episode, "REVIEWS", reviews)
    assert generate_episode.main(_cli_args(tmp_path)) == 0
    assert (reviews / "ep002-shaft-rebound.md").is_file()
