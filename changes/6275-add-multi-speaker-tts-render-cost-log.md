---
issue: 6275
summary: "Render approved two-host podcast scripts to MP3-ready audio chunks with a per-episode cost/retry log: src/tools/podcast/tts_render.py applies pronunciation cues longest-first, routes each turn to its host voice through an injected synthesizer, retries transient provider failures a bounded number of times, and verify_render_log rejects a wrong voice, index or spoken text and totals that disagree with their segments (per-segment cost and byte count are provider data and are not independently verified). A concrete Gemini provider binding, pages/podcast.qmd player, R2 publishing and store submission remain open on #6275."
---
