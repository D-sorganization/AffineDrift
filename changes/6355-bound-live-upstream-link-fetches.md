---
issue: 6355
summary: "Share one probe timeout for live UpstreamDrift link checks, mark the live probes requires_network, and run the remote checks on the weekly link-checker schedule."
branch: "e2e-AffineDrift-6355/upstream-link-fetch-budget"
paths: "scripts/pinned_https.py,src/tools/upstream_implementation_bridge.py,src/tools/upstream_article_ud_links.py,.github/workflows/link-checker.yml,tests/test_upstream_link_fetch_budget_6355.py"
---
