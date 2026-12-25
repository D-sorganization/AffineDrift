---
issue: 6275
summary: "Route podcast R2 audio verification through one shared probe and refuse duplicate lesson ids"
branch: "feat/affinedrift-6275-slice-12230319"
---

Slice B of AD#6275 Phase 2: src/tools/podcast/r2_store.py verifies a hosted MP3 against the manifest triple by reusing check_podcast_enclosures.hosted_audio_error; scripts/podcast/check_hosted_audio.py is the pre-approval gate; feed.load_episodes now refuses a repeated lesson_id. The concrete R2 client and the deploy-workflow step stay open until the owner provisions the bucket and its credentials.
