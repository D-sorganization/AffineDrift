---
issue: 6275
summary: "Enforce the multi-speaker clause of deliverable 1 in tts_render._valid_voices: two hosts routed to one TTS voice is refused instead of rendering an episode that sounds like a single narrator while every record still claims two hosts. The voice map is checked at the one shared chokepoint used by render_episode, verify_render_log, episode_render.RenderOptions and render_log_store.verify_stored_render_log, so scripts/podcast/generate_episode.py --render, --verify-render and scripts/podcast/upload_episode.py all fail before any paid provider call, and case or whitespace variants of one prebuilt voice name such as Kore and kore count as the same voice. Live R2 provisioning, flipping ep001 to approved and store submission remain open on #6275."
next_step: "Owner provisions the R2 bucket, approves ep001 and submits the feed; a render must pass two distinct voice ids."
branch: "feat/affinedrift-6275-live"
paths: "src/tools/podcast/tts_render.py,tests/unit/podcast/test_tts_render.py,tests/unit/podcast/test_episode_render.py"
---
