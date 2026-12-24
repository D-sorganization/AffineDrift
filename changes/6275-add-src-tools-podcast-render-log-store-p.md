---
issue: 6275
summary: "Add src/tools/podcast/render_log_store.py so an approved episode's cost/retry RenderLog is written as deterministic JSON and read back only through boundary validation (bool is not an int, NaN/Infinity refused, indices run 1..n, no missing or extra keys); verify_stored_render_log recomputes the verdict from the script and host voices via tts_render.verify_render_log, so a forged record with a wrong voice, spoken text, identity, index or a total that disagrees with its segments fails closed. Per-segment cost and byte count remain unverified provider data. Gemini provider binding, R2 upload, store submission and flipping ep001 to approved remain open on #6275."
---
