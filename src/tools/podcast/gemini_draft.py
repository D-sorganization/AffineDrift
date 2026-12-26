"""Concrete Gemini script-drafter provider binding for the drafting seam (#6275, deliverable 1).

Binds :class:`ScriptDrafter` to Gemini ``generateContent`` JSON mode; keys come only from the
environment, stay out of ``repr``/URLs/errors, and response bodies are never echoed in errors.
"""

from __future__ import annotations

import json
import math
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import requests
from requests import Session

from src.tools.podcast.claim_extraction import claims_mapping
from src.tools.podcast.episode_script import HOSTS, LESSON_ID, REQUIRED_KEYS, Claim, ScriptError
from src.tools.podcast.gemini_tts import API_KEY_HEADER, GEMINI_API_ROOT

GEMINI_DRAFT_ENV_VARS = ("GEMINI_API_KEY", "GEMINI_SCRIPT_MODEL")
DRAFT_TIMEOUT_SECONDS = 90.0
DRAFT_TEMPERATURE = 0.2
_KEY_VAR, _MODEL_VAR = GEMINI_DRAFT_ENV_VARS
_SAFE_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class GeminiDraftError(ScriptError):
    """Raised when Gemini script-draft configuration, request, or reply breaks its contract."""


def _require_key(value: object) -> str:
    """Return a single-line header-safe API key, naming only the variable on failure."""
    if (
        not isinstance(value, str)
        or not value.strip()
        or any(ord(c) <= 0x20 or ord(c) == 0x7F for c in value)
    ):
        raise GeminiDraftError(f"{_KEY_VAR} must be a single-line non-empty secret")
    return value


def _require_model(value: object) -> str:
    """Return a URL-safe ASCII Gemini model identifier."""
    if not isinstance(value, str) or _SAFE_MODEL.fullmatch(value) is None:
        raise GeminiDraftError(f"{_MODEL_VAR} must be a safe ASCII model identifier")
    return value


def _require_timeout(value: object) -> float:
    """Return ``value`` as a finite positive timeout in seconds, rejecting bool/NaN/inf."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
        or float(value) <= 0
    ):
        raise GeminiDraftError(f"timeout_seconds must be a finite positive number, got {value!r}")
    return float(value)


@dataclass(frozen=True)
class GeminiDraftConfig:
    """Validated Gemini script-drafting configuration."""

    api_key: str = field(repr=False)
    model: str
    timeout_seconds: float = DRAFT_TIMEOUT_SECONDS

    def __post_init__(self) -> None:
        """Refuse an invalid key, unsafe model id, or bad timeout."""
        _require_key(self.api_key)
        _require_model(self.model)
        object.__setattr__(self, "timeout_seconds", _require_timeout(self.timeout_seconds))

    def request_url(self) -> str:
        """Return the ``generateContent`` endpoint URL for this model."""
        return f"{GEMINI_API_ROOT}/{self.model}:generateContent"


def load_config(env: Mapping[str, str] | None = None) -> GeminiDraftConfig:
    """Load Gemini script-drafter settings from ``env``, naming any missing variable."""
    source = os.environ if env is None else env
    for variable in GEMINI_DRAFT_ENV_VARS:
        if variable not in source:
            raise GeminiDraftError(f"{variable} is not set; drafting needs {GEMINI_DRAFT_ENV_VARS}")
    return GeminiDraftConfig(api_key=source[_KEY_VAR], model=source[_MODEL_VAR])


def _obj_schema(properties: dict[str, Any], required: tuple[str, ...]) -> dict[str, Any]:
    """Return one Gemini OpenAPI-subset OBJECT schema node."""
    return {"type": "OBJECT", "properties": properties, "required": list(required)}


def _response_schema() -> dict[str, Any]:
    """Return the structured-output schema matching ``episode_script``'s exact keys."""
    text: dict[str, str] = {"type": "STRING"}
    cues = _obj_schema({"written": text, "spoken": text}, ("written", "spoken"))
    claims = _obj_schema(
        {"ref": text, "text": text, "source": text, "passage": text},
        ("ref", "text", "source", "passage"),
    )
    turns = _obj_schema(
        {
            "speaker": {"type": "STRING", "enum": list(HOSTS)},
            "text": text,
            "claims": {"type": "ARRAY", "items": text},
        },
        ("speaker", "text"),
    )
    return _obj_schema(
        {
            "lesson_id": text,
            "title": text,
            "learning_objective": text,
            "recall_question": text,
            "pronunciation_cues": {"type": "ARRAY", "items": cues},
            "claims": {"type": "ARRAY", "items": claims},
            "turns": {"type": "ARRAY", "items": turns},
        },
        tuple(sorted(REQUIRED_KEYS)),
    )


def build_request(lesson_id: str, claims: tuple[Claim, ...]) -> dict[str, Any]:
    """Build a JSON-mode ``generateContent`` request body grounded strictly in ``claims``."""
    if not isinstance(lesson_id, str) or LESSON_ID.fullmatch(lesson_id) is None:
        raise GeminiDraftError(f"lesson_id must match {LESSON_ID.pattern!r}, got {lesson_id!r}")
    if not isinstance(claims, tuple) or not claims or not all(isinstance(c, Claim) for c in claims):
        raise GeminiDraftError("claims must be a non-empty tuple of Claim")
    claims_json = json.dumps(claims_mapping(claims), ensure_ascii=False)
    prompt = (
        f"Draft a two-host podcast episode JSON object for lesson_id={lesson_id!r}.\n"
        f"Top-level exact keys: {sorted(REQUIRED_KEYS)}. All string fields must be single-line; "
        "recall_question must end with '?'.\n"
        "pronunciation_cues: non-empty list of {written, spoken} objects (distinct spoken form, "
        "unique written) for every equation, unit, acronym, or identifier in turns "
        "(e.g. ZTCF, ZVCF, usga-stimp-roll/1); every listed cue must appear in at least one turn.\n"
        "claims: non-empty list of {ref, text, source, passage} objects copying ref, source, and "
        "passage verbatim from the candidates below with a concise single-line text; include only "
        "claims cited by at least one turn.\n"
        f"turns: non-empty list of {{speaker, text, claims}} objects (claims is an optional list "
        f"of cited ref strings from claims); strictly alternate speaker between {HOSTS[0]!r} and "
        f"{HOSTS[1]!r} so both speak, and cite every listed claim.\n"
        f"Candidate claims:\n{claims_json}"
    )
    gen_cfg = {
        "responseMimeType": "application/json",
        "responseSchema": _response_schema(),
        "temperature": DRAFT_TEMPERATURE,
    }
    return {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_cfg}


def _parse_reply(payload: object) -> dict[str, Any]:
    """Extract and parse the single JSON object drafted in a Gemini ``generateContent`` reply."""
    if not isinstance(payload, dict):
        raise GeminiDraftError(f"Gemini draft replied with {type(payload).__name__}, not an object")
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise GeminiDraftError("Gemini draft reply returned no candidate")
    if len(candidates) > 1:
        raise GeminiDraftError("Gemini draft reply returned more than one candidate")
    first = candidates[0] if isinstance(candidates[0], dict) else {}
    reason = first.get("finishReason")
    if reason != "STOP":
        raise GeminiDraftError(f"Gemini draft did not finish cleanly (finishReason {reason!r})")
    content = first.get("content")
    parts = content.get("parts") if isinstance(content, dict) else None
    texts = (
        [p["text"] for p in parts if isinstance(p, dict) and isinstance(p.get("text"), str)]
        if isinstance(parts, list)
        else []
    )
    if not texts:
        raise GeminiDraftError("Gemini draft reply contained no text parts")
    joined = "".join(texts).strip()
    if not joined:
        raise GeminiDraftError("Gemini draft reply text is empty")
    try:
        parsed = json.loads(joined)
    except json.JSONDecodeError:
        raise GeminiDraftError("Gemini draft reply text is not valid JSON") from None
    if not isinstance(parsed, dict):
        raise GeminiDraftError("Gemini draft reply text must decode to a JSON object")
    return parsed


def _new_session() -> Session:
    """Return the HTTP session used for one environment-configured drafter."""
    return Session()


@dataclass(frozen=True)
class GeminiScriptDrafter:
    """Binds :class:`ScriptDrafter` to one Gemini ``generateContent`` JSON request."""

    config: GeminiDraftConfig
    session: Session

    def __post_init__(self) -> None:
        """Refuse an invalid config or non-Session HTTP client."""
        if not isinstance(self.config, GeminiDraftConfig):
            raise GeminiDraftError(f"config must be a GeminiDraftConfig, got {self.config!r}")
        if not isinstance(self.session, Session):
            raise GeminiDraftError(f"session must be a requests.Session, got {self.session!r}")

    def draft(self, *, lesson_id: str, claims: tuple[Claim, ...]) -> Mapping[str, Any]:
        """Request one grounded episode script mapping from Gemini without leaking secrets."""
        body = build_request(lesson_id, claims)
        try:
            with self.session.post(
                self.config.request_url(),
                json=body,
                headers={API_KEY_HEADER: self.config.api_key},
                timeout=self.config.timeout_seconds,
                allow_redirects=False,
            ) as answer:
                status, text = answer.status_code, answer.text
        except requests.Timeout as error:
            raise GeminiDraftError(f"Gemini draft timed out ({type(error).__name__})") from None
        except requests.exceptions.RequestException as error:
            raise GeminiDraftError(
                f"Gemini draft transport error ({type(error).__name__})"
            ) from None
        if status != 200:
            raise GeminiDraftError(f"Gemini draft refused the request with HTTP {status}")
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            raise GeminiDraftError("Gemini draft reply is not JSON") from None
        return _parse_reply(payload)


def provider_from_environment(
    env: Mapping[str, str] | None = None, *, session: Session | None = None
) -> GeminiScriptDrafter | None:
    """Return a Gemini script drafter when configured in ``env``, else ``None``."""
    source = os.environ if env is None else env
    if not any(variable in source for variable in GEMINI_DRAFT_ENV_VARS):
        return None
    return GeminiScriptDrafter(load_config(source), _new_session() if session is None else session)
