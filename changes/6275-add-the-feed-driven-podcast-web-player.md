---
issue: 6275
summary: "Publish the feed-driven podcast web player: pages/podcast.qmd renders the episode list from podcast/feed.xml at read time and js/podcast-player.js refuses every record the feed builder refuses (non-https audio, a non-audio/mpeg type, a byte length that is not a canonical positive integer within the safe-integer range, a repeated guid, an item with zero or two enclosures), so no episode is authored on the page; the page ships a subscribe path for readers without JavaScript. Store submission to Apple Podcasts Connect and Spotify, and the hosted R2 audio itself, remain open on #6275."
---
