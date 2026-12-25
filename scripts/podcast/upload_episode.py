"""Upload a verified podcast episode MP3 to Cloudflare R2 and confirm public serving (#6275).

Refuses to upload until the review document, render log, and local MP3 all re-verify against
the episode script, then signs an immutable R2 ``PUT`` and re-verifies the public URL via the
shared byte-range enclosure probe. Credentials are read strictly from the environment.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import requests
import yaml

from src.tools.check_podcast_enclosures import retrying_session
from src.tools.podcast import episode_render
from src.tools.podcast.allowlist import AllowlistError, load_allowlist
from src.tools.podcast.episode_script import ScriptError, load_script
from src.tools.podcast.r2_store import R2StoreError, load_config
from src.tools.podcast.r2_upload import UploadRequest, upload_episode_audio
from src.tools.podcast.source_passages import PassageError, bind_passages
from src.tools.podcast.tts_render import RenderError

ROOT = Path(__file__).resolve().parents[2]
ALLOWLIST = ROOT / "podcast" / "allowlist.yaml"
REVIEWS = ROOT / "podcast" / "reviews"
AUDIO_DIR = ROOT / "podcast" / "audio"
RENDER_LOGS = ROOT / "podcast" / "render_logs"


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI arguments for verified episode upload."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("script", type=Path, help="approved episode script YAML")
    parser.add_argument("--allowlist", type=Path, default=ALLOWLIST, help="public source allowlist")
    parser.add_argument("--review", type=Path, default=None, help="approved review markdown path")
    parser.add_argument("--audio", type=Path, default=None, help="rendered MP3 path")
    parser.add_argument("--log", type=Path, default=None, help="render log JSON path")
    parser.add_argument("--host-a-voice", required=True, help="TTS voice id for host_a")
    parser.add_argument("--host-b-voice", required=True, help="TTS voice id for host_b")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="allow overwriting an existing object at the lesson's immutable key",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None, *, session: requests.Session | None = None) -> int:
    """Verify local artifacts, upload the MP3 to R2, and print the verified JSON receipt."""
    args = _parse_args(argv)
    try:
        config = load_config()
        episode = load_script(args.script, load_allowlist(args.allowlist))
        bindings = bind_passages(episode, ROOT)
        bound = episode_render.BoundEpisode(script=episode, bindings=bindings)
        lesson = episode.lesson_id
        targets = episode_render.RenderTargets(
            review_path=args.review or REVIEWS / f"{lesson}.md",
            audio_path=args.audio or AUDIO_DIR / f"{lesson}.mp3",
            log_path=args.log or RENDER_LOGS / f"{lesson}.json",
        )
        voices = {"host_a": args.host_a_voice, "host_b": args.host_b_voice}
        log = episode_render.verify_rendered_episode(bound, targets, voices)
        request = UploadRequest(
            lesson_id=lesson,
            audio_path=targets.audio_path,
            expected_bytes=log.total_audio_bytes,
            overwrite=args.overwrite,
        )
        live = session if session is not None else retrying_session()
        receipt = upload_episode_audio(request, config, live)
    except (
        R2StoreError,
        RenderError,
        ScriptError,
        PassageError,
        AllowlistError,
        OSError,
        yaml.YAMLError,
    ) as error:
        print(f"{args.script}: {error}", file=sys.stderr)
        return 1
    print(json.dumps(receipt.to_dict(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
