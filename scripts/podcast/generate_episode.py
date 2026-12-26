"""Prepare and render the reviewable two-host script for a podcast episode (#6275, deliverable 1).

``--draft`` and ``--render`` spend provider credits, so they run only through the providers the
environment configures (``src.tools.podcast.gemini_draft`` and ``src.tools.podcast.gemini_tts``),
and ``--render`` requires an approved review file.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.tools.podcast import episode_render, gemini_draft, gemini_tts, script_draft
from src.tools.podcast.allowlist import load_allowlist
from src.tools.podcast.claim_extraction import ExtractionLimits
from src.tools.podcast.episode_script import ScriptError, load_script, render_review
from src.tools.podcast.source_passages import bind_passages
from src.tools.podcast.tts_render import RenderError, Synthesizer

ROOT = Path(__file__).resolve().parents[2]
ALLOWLIST = ROOT / "podcast" / "allowlist.yaml"
REVIEWS = ROOT / "podcast" / "reviews"
AUDIO_DIR = ROOT / "podcast" / "audio"
RENDER_LOGS = ROOT / "podcast" / "render_logs"


def _environment_synthesizer() -> Synthesizer | None:
    """Return the configured TTS provider or ``None`` when unconfigured."""
    return gemini_tts.provider_from_environment()


def _environment_drafter() -> script_draft.ScriptDrafter | None:
    """Return the configured script drafter provider or ``None`` when unconfigured."""
    return gemini_draft.provider_from_environment()


def _run_render_mode(
    bound: episode_render.BoundEpisode, args: argparse.Namespace, synthesizer: Synthesizer | None
) -> int:
    """Execute ``--render`` or ``--verify-render``, failing closed on contract errors."""
    lesson = bound.script.lesson_id
    try:
        if not args.host_a_voice or not args.host_b_voice:
            raise RenderError("--host-a-voice and --host-b-voice are required for render/verify")
        voices = {"host_a": args.host_a_voice, "host_b": args.host_b_voice}
        targets = episode_render.RenderTargets(
            review_path=args.output or REVIEWS / f"{lesson}.md",
            audio_path=args.audio_output or AUDIO_DIR / f"{lesson}.mp3",
            log_path=args.log_output or RENDER_LOGS / f"{lesson}.json",
        )
        if args.verify_render:
            episode_render.verify_rendered_episode(bound, targets, voices)
            return 0
        if synthesizer is None:
            synthesizer = _environment_synthesizer()
        if synthesizer is None:
            raise RenderError("no TTS synthesizer provider configured; refusing to render")
        opts = episode_render.RenderOptions(voices=voices, max_retries=args.max_retries)
        episode_render.render_approved_episode(bound, synthesizer, targets, opts)
    except RenderError as error:
        print(f"{args.script}: {error}", file=sys.stderr)
        return 1
    return 0


def _run_draft_mode(args: argparse.Namespace, drafter: script_draft.ScriptDrafter | None) -> int:
    """Execute ``--draft``, failing closed when no provider is configured or any check fails."""
    try:
        if not args.lesson_id:
            raise ScriptError("--lesson-id is required for --draft")
        if drafter is None:
            drafter = _environment_drafter()
        if drafter is None:
            raise ScriptError("no script drafter provider configured; refusing to draft")
        targets = script_draft.DraftTargets(
            args.script, args.output or REVIEWS / f"{args.lesson_id}.md", args.overwrite
        )
        limits = ExtractionLimits(min_words=args.min_words, max_claims=args.max_claims)
        context = script_draft.DraftContext(load_allowlist(args.allowlist), ROOT, limits)
        script_draft.draft_episode_script(args.lesson_id, drafter, targets, context)
    except (ValueError, OSError) as exc:
        print(f"{args.script}: {exc}", file=sys.stderr)
        return 1
    return 0


def main(
    argv: list[str] | None = None,
    *,
    synthesizer: Synthesizer | None = None,
    drafter: script_draft.ScriptDrafter | None = None,
) -> int:
    """Write/check the review document, or draft/render/verify an episode."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("script", type=Path, help="episode script YAML to gate, draft, or render")
    parser.add_argument("--allowlist", type=Path, default=ALLOWLIST, help="public source allowlist")
    parser.add_argument("--output", type=Path, default=None, help="review markdown path")
    parser.add_argument("--audio-output", type=Path, default=None, help="rendered MP3 path")
    parser.add_argument("--log-output", type=Path, default=None, help="render log JSON path")
    parser.add_argument("--host-a-voice", default=None, help="TTS voice id for host_a")
    parser.add_argument("--host-b-voice", default=None, help="TTS voice id for host_b")
    parser.add_argument("--max-retries", type=int, default=2, help="per-turn TTS retry budget")
    parser.add_argument("--lesson-id", default=None, help="lesson id for --draft")
    parser.add_argument("--min-words", type=int, default=8, help="shortest claim quote for --draft")
    parser.add_argument("--max-claims", type=int, default=10, help="claim budget for --draft")
    parser.add_argument("--overwrite", action="store_true", help="overwrite existing script YAML")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="verify review freshness, write nothing")
    mode.add_argument("--draft", action="store_true", help="draft script from allowlisted claims")
    mode.add_argument("--render", action="store_true", help="render approved script via TTS")
    mode.add_argument("--verify-render", action="store_true", help="re-verify review, log, audio")
    args = parser.parse_args(argv)
    if args.draft:
        return _run_draft_mode(args, drafter)
    episode = load_script(args.script, load_allowlist(args.allowlist))
    bindings = bind_passages(episode, ROOT)
    if args.render or args.verify_render:
        bound = episode_render.BoundEpisode(script=episode, bindings=bindings)
        return _run_render_mode(bound, args, synthesizer)
    text = render_review(episode, bindings)
    output = args.output or REVIEWS / f"{episode.lesson_id}.md"
    if args.check:
        if not output.is_file() or output.read_text(encoding="utf-8") != text:
            print(f"{output} is stale; run {Path(__file__).name} {args.script}", file=sys.stderr)
            return 1
        return 0
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
