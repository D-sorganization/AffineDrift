"""Claim-grounded two-host episode script drafting and verification (#6275, deliverable 1).

An injected :class:`ScriptDrafter` drafts a two-host script from allowlisted verbatim claims;
invented claims, altered passages, non-public sources, uncued tokens (``ZTCF``, ``ZVCF``,
``usga-stimp-roll/1``), or contract violations are refused. :func:`verify_drafted_script`
recomputes the full verdict from disk. No network call or paid API key lives here.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import yaml

from src.tools.podcast import episode_script as es
from src.tools.podcast import render_log_store as rls
from src.tools.podcast.allowlist import SourceAllowlist
from src.tools.podcast.claim_extraction import ExtractionLimits, claims_mapping, extract_claims
from src.tools.podcast.episode_script import Claim, EpisodeScript, ScriptError
from src.tools.podcast.source_passages import PassageBinding, bind_passages


class ScriptDrafter(Protocol):
    """Provider seam: draft one two-host episode script mapping from extracted claims."""

    def draft(self, *, lesson_id: str, claims: tuple[Claim, ...]) -> Mapping[str, Any]: ...


def _expect[T](value: object, kind: type[T], name: str) -> T:
    """Return ``value`` if it is an instance of ``kind``, else raise ``ScriptError``."""
    if not isinstance(value, kind):
        raise ScriptError(f"{name} must be a {kind.__name__}, got {value!r}")
    return value


@dataclass(frozen=True)
class DraftTargets:
    """Distinct paths for one drafted episode script YAML and review markdown."""

    script_path: Path
    review_path: Path
    overwrite: bool = False

    def __post_init__(self) -> None:
        """Refuse non-Path values, overlapping files, or non-bool overwrite flags."""
        sp = _expect(self.script_path, Path, "script_path").resolve()
        if sp == _expect(self.review_path, Path, "review_path").resolve():
            raise ScriptError("script_path and review_path must be distinct files")
        if type(self.overwrite) is not bool:
            raise ScriptError(f"overwrite must be a bool, got {self.overwrite!r}")


@dataclass(frozen=True)
class DraftContext:
    """Offline allowlist, repository root, and extraction limits."""

    allowlist: SourceAllowlist
    root: Path
    limits: ExtractionLimits = ExtractionLimits()

    def __post_init__(self) -> None:
        """Validate allowlist, existing root directory, and extraction limits."""
        _expect(self.allowlist, SourceAllowlist, "allowlist")
        if not _expect(self.root, Path, "root").is_dir():
            raise ScriptError(f"root must be an existing directory, got {self.root!r}")
        _expect(self.limits, ExtractionLimits, "limits")


@dataclass(frozen=True)
class DraftResult:
    """Validated script, verified passage bindings, and deterministic YAML/review text."""

    script: EpisodeScript
    bindings: tuple[PassageBinding, ...]
    yaml_text: str
    review_text: str


def script_to_yaml(script: EpisodeScript) -> str:
    """Serialize ``script`` as deterministic YAML matching ``episode_script.load_script``."""
    _expect(script, EpisodeScript, "script")
    doc: dict[str, Any] = {
        "lesson_id": script.lesson_id,
        "title": script.title,
        "learning_objective": script.learning_objective,
        "recall_question": script.recall_question,
        "pronunciation_cues": [{"written": w, "spoken": s} for w, s in script.cues],
        "claims": claims_mapping(script.claims),
        "turns": [
            {"speaker": t.speaker, "text": t.text, "claims": list(t.claims)} for t in script.turns
        ],
    }
    return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True)


def _script_from_mapping(raw: object, expected: str, allowlist: SourceAllowlist) -> EpisodeScript:
    """Parse and gate one raw drafter mapping through ``EpisodeScript`` and ``allowlist``."""
    if not isinstance(raw, Mapping) or set(raw) != es.REQUIRED_KEYS:
        raise ScriptError(f"{expected}: draft needs exact keys {sorted(es.REQUIRED_KEYS)}")
    d = dict(raw)
    lid = es._text(d, "lesson_id", expected)
    if lid != expected:
        raise ScriptError(f"lesson_id mismatch: expected {expected!r}, got {lid!r}")
    title, obj, q = (
        es._text(d, k, lid) for k in ("title", "learning_objective", "recall_question")
    )
    script = EpisodeScript(
        lid, title, obj, q, es._cue_list(d, lid), es._claim_list(d, lid), es._turn_list(d, lid)
    )
    for claim in script.claims:
        try:
            allowlist.require(claim.source_url)
        except ValueError as exc:
            raise ScriptError(f"{lid}: claim {claim.ref!r} non-public source: {exc}") from exc
    return script


def _require_grounded_claims(script: EpisodeScript, candidates: tuple[Claim, ...]) -> None:
    """Refuse any claim whose ref, source URL, or passage diverges from extracted candidates."""
    by_ref = {c.ref: c for c in candidates}
    for c in script.claims:
        src = by_ref.get(c.ref)
        if src is None:
            raise ScriptError(f"{script.lesson_id}: claim {c.ref!r} is not an extracted claim")
        if c.source_url != src.source_url or c.passage.strip() != src.passage.strip():
            raise ScriptError(f"{script.lesson_id}: claim {c.ref!r} source/passage mismatch")


def draft_episode_script(
    lesson_id: str, drafter: ScriptDrafter, targets: DraftTargets, context: DraftContext
) -> DraftResult:
    """Extract allowlisted claims, draft and gate a script, and write YAML + review atomically."""
    if not isinstance(lesson_id, str) or not es.LESSON_ID.fullmatch(lesson_id):
        raise ScriptError(f"lesson_id must match {es.LESSON_ID.pattern!r}, got {lesson_id!r}")
    if not callable(getattr(drafter, "draft", None)):
        raise ScriptError("drafter must provide a callable draft method")
    _expect(targets, DraftTargets, "targets")
    _expect(context, DraftContext, "context")
    if not targets.overwrite and targets.script_path.exists():
        raise ScriptError(f"{lesson_id}: script {targets.script_path} already exists")
    candidates = extract_claims(context.root, context.allowlist, context.limits)
    try:
        raw = drafter.draft(lesson_id=lesson_id, claims=candidates)
    except Exception as exc:
        if isinstance(exc, ScriptError):
            raise
        raise ScriptError(f"{lesson_id}: drafter failed with {type(exc).__name__}") from exc
    script = _script_from_mapping(raw, lesson_id, context.allowlist)
    _require_grounded_claims(script, candidates)
    bindings = bind_passages(script, context.root)
    yt, rt = script_to_yaml(script), es.render_review(script, bindings)
    rls.write_atomic_bytes(targets.script_path, yt.encode(), label="episode script")
    rls.write_atomic_bytes(targets.review_path, rt.encode(), label="episode review")
    return DraftResult(script, bindings, yt, rt)


def verify_drafted_script(targets: DraftTargets, context: DraftContext) -> DraftResult:
    """Recompute and verify a drafted script YAML, its claim grounding, and review freshness."""
    _expect(targets, DraftTargets, "targets")
    _expect(context, DraftContext, "context")
    if not targets.script_path.is_file():
        raise ScriptError(f"drafted script {targets.script_path} is missing")
    try:
        script = es.load_script(targets.script_path, context.allowlist)
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise ScriptError(f"cannot read drafted script {targets.script_path}: {exc}") from exc
    _require_grounded_claims(
        script, extract_claims(context.root, context.allowlist, context.limits)
    )
    bindings = bind_passages(script, context.root)
    rt = es.render_review(script, bindings)
    if not targets.review_path.is_file():
        raise ScriptError(f"{script.lesson_id}: review file {targets.review_path} is missing")
    if rls._run_past_file_locks(lambda: targets.review_path.read_text("utf-8")) != rt:
        raise ScriptError(f"{script.lesson_id}: review file {targets.review_path} is stale")
    return DraftResult(script, bindings, script_to_yaml(script), rt)
