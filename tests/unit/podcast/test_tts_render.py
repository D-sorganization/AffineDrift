"""Multi-speaker TTS render and per-episode cost/retry log contracts (#6275)."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

from src.tools.podcast.allowlist import SourceAllowlist
from src.tools.podcast.episode_script import Claim, EpisodeScript, ScriptError, Turn, load_script
from src.tools.podcast.tts_render import (
    RenderError,
    SynthesisOutcome,
    TransientSynthesisError,
    _spoken_text,
    render_episode,
    verify_render_log,
)

pytestmark = pytest.mark.unit

PUTTING = "https://affinedrift.com/articles/putting-roll-models.html"
DRIFT = "https://affinedrift.com/articles/drift-control-ratio.html"
PUBLIC = SourceAllowlist(
    site_paths=frozenset(
        {"/articles/putting-roll-models.html", "/articles/drift-control-ratio.html"}
    ),
    repo_revisions=frozenset(),
    repo_files=frozenset(),
    repo_directories=(),
)
VOICES = {"host_a": "voice-a", "host_b": "voice-b"}


def _script(tmp_path: Path) -> Any:
    raw: dict[str, Any] = {
        "lesson_id": "ep002-shaft-rebound",
        "title": "When the Shaft Rebounds",
        "learning_objective": "Explain how a rebounding shaft changes the delivered loft.",
        "recall_question": "Which two quantities decide the delivered loft?",
        "pronunciation_cues": [
            {"written": "ZTCF target", "spoken": "zee tee target"},
            {"written": "ZTCF", "spoken": "zee tee see eff"},
            {"written": "m/s", "spoken": "meters per second"},
        ],
        "claims": [
            {
                "ref": "c1",
                "text": "Eleven private putting models collapsed into one core.",
                "source": PUTTING,
            },
            {"ref": "c2", "text": "Shaft load scales with the speed of the head.", "source": DRIFT},
        ],
        "turns": [
            {
                "speaker": "host_a",
                "text": "Welcome. The ZTCF target matters today.",
                "claims": ["c1"],
            },
            {
                "speaker": "host_b",
                "text": "Name the ZTCF first, then the speed in m/s.",
                "claims": ["c1"],
            },
            {
                "speaker": "host_a",
                "text": "Speed loads the shaft before rebound.",
                "claims": ["c2"],
            },
            {"speaker": "host_b", "text": "So loft follows speed and rebound.", "claims": ["c2"]},
        ],
    }
    for claim in raw["claims"]:
        claim["passage"] = claim["text"]
    path = tmp_path / "ep002.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return load_script(path, PUBLIC)


class FakeSynth:
    """Deterministic synthesizer: records calls, optionally fails transiently N times."""

    def __init__(self, failures_before_success: int = 0, outcome: Any = None) -> None:
        self.calls: list[tuple[str, str, str]] = []
        self.remaining = failures_before_success
        self.outcome = outcome or SynthesisOutcome(audio=b"mp3-bytes", cost_usd=0.25)

    def synthesize(self, *, voice_id: str, speaker: str, spoken_text: str) -> Any:
        self.calls.append((voice_id, speaker, spoken_text))
        if self.remaining > 0:
            self.remaining -= 1
            raise TransientSynthesisError("transient provider failure")
        return self.outcome


def test_render_applies_cues_per_host_and_logs_cost(tmp_path: Path) -> None:
    synth = FakeSynth()
    result = render_episode(_script(tmp_path), synth, voices=VOICES)
    assert result.audio == b"mp3-bytes" * 4
    assert synth.calls[0] == ("voice-a", "host_a", "Welcome. The zee tee target matters today.")
    assert synth.calls[1] == (
        "voice-b",
        "host_b",
        "Name the zee tee see eff first, then the speed in meters per second.",
    )
    log = result.log
    assert log.lesson_id == "ep002-shaft-rebound"
    assert log.attempts == 4 and log.retries == 0
    assert log.total_cost_usd == pytest.approx(1.0)
    assert log.total_audio_bytes == 4 * len(b"mp3-bytes")
    assert verify_render_log(_script(tmp_path), log, voices=VOICES) is None


def test_transient_failure_is_retried_and_counted(tmp_path: Path) -> None:
    synth = FakeSynth(failures_before_success=1)
    result = render_episode(_script(tmp_path), synth, voices=VOICES, max_retries=2)
    assert result.log.attempts == 5
    assert result.log.retries == 1
    assert verify_render_log(_script(tmp_path), result.log, voices=VOICES) is None


def test_exhausted_retries_raise_render_error(tmp_path: Path) -> None:
    synth = FakeSynth(failures_before_success=10)
    with pytest.raises(RenderError, match="exhausted"):
        render_episode(_script(tmp_path), synth, voices=VOICES, max_retries=1)


@pytest.mark.parametrize(
    ("voices", "max_retries", "match"),
    [
        (VOICES, True, "max_retries"),
        (VOICES, 1.5, "max_retries"),
        (VOICES, -1, "max_retries"),
        (VOICES, 6, "max_retries"),
        ({"host_a": "voice-a"}, 1, "voices"),
        ({**VOICES, "host_c": "voice-c"}, 1, "voices"),
        ({"host_a": "", "host_b": "voice-b"}, 1, "voices"),
        ({"host_a": True, "host_b": "voice-b"}, 1, "voices"),
        ({"host_a": "voice-a", "host_b": "voice-a"}, 1, "voices"),
        ("voice-a", 1, "voices"),
    ],
)
def test_render_rejects_bad_contract_inputs(
    tmp_path: Path, voices: Any, max_retries: Any, match: str
) -> None:
    with pytest.raises(RenderError, match=match):
        render_episode(_script(tmp_path), FakeSynth(), voices=voices, max_retries=max_retries)


@pytest.mark.parametrize(
    "voices",
    [
        {"host_a": "Kore", "host_b": "Kore"},
        {"host_a": "Kore", "host_b": "kore"},
        {"host_a": "Kore", "host_b": " Kore "},
    ],
)
def test_render_refuses_one_shared_voice_for_both_hosts(
    tmp_path: Path, voices: dict[str, str]
) -> None:
    """Deliverable 1 asks for multi-speaker TTS, so one voice for both hosts is not a render.

    The script gate already forces the two hosts to alternate, so a shared voice yields audio
    that reads as a single narrator while every record still claims a two-host episode.
    """
    synth = FakeSynth()
    with pytest.raises(RenderError, match="distinct"):
        render_episode(_script(tmp_path), synth, voices=voices)
    assert synth.calls == []


def test_verify_render_log_refuses_a_collapsed_voice_mapping(tmp_path: Path) -> None:
    script = _script(tmp_path)
    log = render_episode(script, FakeSynth(), voices=VOICES).log
    with pytest.raises(RenderError, match="distinct"):
        verify_render_log(script, log, voices={"host_a": "voice-a", "host_b": "voice-a"})


@pytest.mark.parametrize(
    "outcome",
    [
        SynthesisOutcome(audio=b"", cost_usd=0.1),
        SynthesisOutcome(audio=b"x", cost_usd=-0.1),
        SynthesisOutcome(audio=b"x", cost_usd=math.nan),
        SynthesisOutcome(audio=b"x", cost_usd=math.inf),
        SynthesisOutcome(audio=b"x", cost_usd=True),  # type: ignore[arg-type]
        SynthesisOutcome(audio="not-bytes", cost_usd=0.1),  # type: ignore[arg-type]
        SynthesisOutcome(audio=b"x", cost_usd="0.1"),  # type: ignore[arg-type]
        "not-an-outcome",
    ],
)
def test_render_rejects_bad_synthesis_outcomes(tmp_path: Path, outcome: Any) -> None:
    with pytest.raises(RenderError, match="synthesizer|audio|cost"):
        render_episode(_script(tmp_path), FakeSynth(outcome=outcome), voices=VOICES)


def test_verify_rejects_forged_log(tmp_path: Path) -> None:
    script = _script(tmp_path)
    log = render_episode(script, FakeSynth(), voices=VOICES).log
    forged_cost = replace(log, total_cost_usd=log.total_cost_usd + 1.0)
    with pytest.raises(RenderError, match="total_cost_usd"):
        verify_render_log(script, forged_cost, voices=VOICES)
    forged_segment = replace(
        log, segments=(*log.segments[:-1], replace(log.segments[-1], spoken_text="forged"))
    )
    with pytest.raises(RenderError, match="segment"):
        verify_render_log(script, forged_segment, voices=VOICES)
    forged_attempts = replace(log, attempts=log.attempts + 1)
    with pytest.raises(RenderError, match="attempts|retries"):
        verify_render_log(script, forged_attempts, voices=VOICES)
    with pytest.raises(RenderError, match="lesson_id"):
        verify_render_log(script, replace(log, lesson_id="ep999-forged"), voices=VOICES)


@pytest.mark.parametrize(
    ("field", "value"),
    [("voice_id", "zzz"), ("voice_id", "voice-b"), ("index", 99), ("index", True)],
)
def test_verify_rejects_forged_segment_field(tmp_path: Path, field: str, value: Any) -> None:
    script = _script(tmp_path)
    log = render_episode(script, FakeSynth(), voices=VOICES).log
    first = replace(log.segments[0], **{field: value})
    with pytest.raises(RenderError, match="segment 1"):
        verify_render_log(script, replace(log, segments=(first, *log.segments[1:])), voices=VOICES)


def test_verify_rejects_impossible_retries_and_non_segments(tmp_path: Path) -> None:
    script = _script(tmp_path)
    log = render_episode(script, FakeSynth(), voices=VOICES).log
    with pytest.raises(RenderError, match="retries"):
        verify_render_log(script, replace(log, retries=1000, attempts=1004), voices=VOICES)
    with pytest.raises(RenderError, match="SegmentLog"):
        verify_render_log(script, replace(log, segments=(None,) * 4), voices=VOICES)
    with pytest.raises(RenderError, match="segment count"):
        verify_render_log(script, replace(log, segments=None), voices=VOICES)


@pytest.mark.parametrize(
    ("cues", "text", "expected"),
    [
        ((("m/s", r"meters\per\1 second"),), "in m/s.", r"in meters\per\1 second."),
        ((("ZTCF", "zee CF"), ("CF", "see eff")), "ZTCF and CF.", "zee CF and see eff."),
        ((), "plain text", "plain text"),
    ],
)
def test_cues_apply_literally_in_one_pass(
    cues: tuple[tuple[str, str], ...], text: str, expected: str
) -> None:
    assert _spoken_text(SimpleNamespace(cues=cues), text) == expected  # type: ignore[arg-type]


def test_aborted_render_reports_segments_already_paid_for(tmp_path: Path) -> None:
    class FailsOnThirdCall(FakeSynth):
        def synthesize(self, **request: Any) -> Any:
            if len(self.calls) >= 2:
                raise TransientSynthesisError("down")
            return super().synthesize(**request)

    with pytest.raises(RenderError, match="exhausted") as caught:
        render_episode(_script(tmp_path), FailsOnThirdCall(), voices=VOICES, max_retries=0)
    assert [segment.cost_usd for segment in caught.value.completed] == [0.25, 0.25]


@pytest.mark.parametrize("failure", [RuntimeError, ConnectionError, TimeoutError])
def test_provider_abort_reports_segments_already_paid_for(
    tmp_path: Path, failure: type[Exception]
) -> None:
    original = failure("provider aborted")

    class AbortsOnThirdCall(FakeSynth):
        def synthesize(self, **request: Any) -> Any:
            if len(self.calls) >= 2:
                self.calls.append(("aborted", "", ""))
                raise original
            self.outcome = SynthesisOutcome(b"mp3", cost_usd=0.25 * (len(self.calls) + 1))
            return super().synthesize(**request)

    synth = AbortsOnThirdCall()
    with pytest.raises(RenderError, match="turn 3") as caught:
        render_episode(_script(tmp_path), synth, voices=VOICES, max_retries=2)
    assert caught.value.__cause__ is original
    assert [(s.index, s.speaker, s.cost_usd) for s in caught.value.completed] == [
        (1, "host_a", 0.25),
        (2, "host_b", 0.5),
    ]
    assert len(synth.calls) == 3  # a non-transient failure is never retried


def _cued_script(cues: tuple[tuple[str, str], ...], text: str) -> EpisodeScript:
    return EpisodeScript(
        lesson_id="ep003-overlap",
        title="Overlap",
        learning_objective="Hear overlapping cues.",
        recall_question="Which cue wins?",
        cues=cues,
        claims=(Claim("c1", "Drift is modelled.", DRIFT, "Drift is modelled."),),
        turns=(Turn("host_a", text, ("c1",)), Turn("host_b", "Understood.")),
    )


@pytest.mark.parametrize(
    ("cues", "text", "expected"),
    [
        (
            (("my ZTCF", "my zee"), ("ZTCF = drift", "zee equals drift")),
            "Say my ZTCF = drift now, then my ZTCF.",
            "Say my zee equals drift now, then my zee.",
        ),
        # The longest cue claims the first "=", so "= =" must still find its later match.
        (
            (("ZTCF =", "zee equals"), ("= =", "equals twice")),
            "Say ZTCF = = = now.",
            "Say zee equals equals twice now.",
        ),
    ],
)
@pytest.mark.parametrize("reverse", [False, True])
def test_overlapping_cues_render_what_the_gate_accepted(
    cues: tuple[tuple[str, str], ...], text: str, expected: str, reverse: bool
) -> None:
    script = _cued_script(cues[::-1] if reverse else cues, text)
    log = render_episode(script, FakeSynth(), voices=VOICES).log
    assert log.segments[0].spoken_text == expected
    assert verify_render_log(script, log, voices=VOICES) is None


def test_gate_refuses_a_symbol_only_a_cascading_cue_would_cover() -> None:
    # Removing "%%" first would leave "x = y"; the render never sees that text.
    cues = (("x = y", "x equals y"), ("%% long cue", "percents"))
    with pytest.raises(ScriptError, match="uncued"):
        _cued_script(cues, "First x = y, then x%% long cue= y.")
