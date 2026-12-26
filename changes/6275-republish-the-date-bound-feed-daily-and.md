---
issue: 6275
summary: "Publish the daily podcast on its own clock: deploy-website.yml now also triggers on a daily schedule, because the feed withholds episodes dated after the build day and main can stay untouched for days, and a new podcast-queue job runs scripts/podcast/check_queue.py after the site deploys so a thinning pre-reviewed queue turns the run red without holding back the episode that is due today. release_queue.releases_started makes the runway obligation start at the first approval, and check_queue refuses a negative or non-integer --min-days. Live R2 provisioning, flipping ep001 to approved and store submission remain open on #6275."
dl_state: "in_review"
next_step: "Owner provisions the R2 bucket and approves ep001; the daily run then enforces the runway."
branch: "feat/affinedrift-6275-live"
paths: ".github/workflows/deploy-website.yml,src/tools/podcast/release_queue.py,scripts/podcast/check_queue.py,tests/unit/podcast/test_release_queue.py"
---
