---
issue: 6275
summary: "Bind the concrete Gemini multi-speaker TTS provider to the podcast render seam: src/tools/podcast/gemini_tts.py sends one generateContent request per approved turn in that host's prebuilt voice, recomputes cost from the provider's own promptTokenCount times a declared USD price per million input tokens, refuses a reply that reports no usage instead of logging it as free, and refuses non-audio/mpeg audio instead of writing PCM into a .mp3 file; scripts/podcast/generate_episode.py --render now builds that provider from GEMINI_API_KEY, GEMINI_TTS_MODEL and GEMINI_TTS_USD_PER_MTOKEN, keeps refusing when the environment configures nothing, and sends the key only as a header so it appears in no URL, log or error message. Live rendering of ep001, R2 bucket provisioning and store submission remain open on #6275."
next_step: "Owner supplies a Gemini API key plus the declared token price, renders and uploads ep001, then a non-qwen review lane judges the exact head."
branch: "feat/affinedrift-6275-slice-12251148"
paths: "src/tools/podcast/gemini_tts.py,scripts/podcast/generate_episode.py,tests/unit/podcast/test_gemini_tts.py,tests/unit/podcast/test_episode_render.py,.env.example"
---
