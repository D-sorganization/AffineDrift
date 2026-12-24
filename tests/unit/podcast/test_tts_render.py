"""Multi-speaker TTS render and per-episode cost/retry log contracts (#6275)."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
import yaml

from src.tools.podcast.allowlist import SourceAllowlist
from src.tools.podcast.episode_script import load_script
from src.tools.podcast.tts_render import (
    RenderError,
    SynthesisOutcome,
    TransientSynthesisError,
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
    raw = {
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
    assert verify_render_log(_script(tmp_path), log) is None


def test_transient_failure_is_retried_and_counted(tmp_path: Path) -> None:
    synth = FakeSynth(failures_before_success=1)
    result = render_episode(_script(tmp_path), synth, voices=VOICES, max_retries=2)
    assert result.log.attempts == 5
    assert result.log.retries == 1
    assert verify_render_log(_script(tmp_path), result.log) is None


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
        ("voice-a", 1, "voices"),
    ],
)
def test_render_rejects_bad_contract_inputs(
    tmp_path: Path, voices: Any, max_retries: Any, match: str
) -> None:
    with pytest.raises(RenderError, match=match):
        render_episode(_script(tmp_path), FakeSynth(), voices=voices, max_retries=max_retries)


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
        verify_render_log(script, forged_cost)
    forged_segment = replace(
        log, segments=(*log.segments[:-1], replace(log.segments[-1], spoken_text="forged"))
    )
    with pytest.raises(RenderError, match="segment"):
        verify_render_log(script, forged_segment)
    forged_attempts = replace(log, attempts=log.attempts + 1)
    with pytest.raises(RenderError, match="attempts|retries"):
        verify_render_log(script, forged_attempts)
    with pytest.raises(RenderError, match="lesson_id"):
        verify_render_log(script, replace(log, lesson_id="ep999-forged"))
