"""Tests for deployment workflow integrity.

Verifies that critical checks and dependencies are properly configured
in the GitHub Actions deployment workflow.
"""

import re
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.content_lint

ROOT_DIR = Path(__file__).parent.parent
WORKFLOW_PATH = ROOT_DIR / ".github" / "workflows" / "deploy-website.yml"
CI_WORKFLOW_PATH = ROOT_DIR / ".github" / "workflows" / "ci-standard.yml"
REQUIREMENTS_PATH = ROOT_DIR / "requirements.txt"
LATEX_RELEASE_WORKFLOW_PATH = ROOT_DIR / ".github" / "workflows" / "latex-release-volumes.yml"
ANTI_PHANTOM_WORKFLOW_PATH = ROOT_DIR / ".github" / "workflows" / "anti-phantom-merge.yml"
LOCAL_ONLY_GUARD_WORKFLOW_PATH = ROOT_DIR / ".github" / "workflows" / "local-only-runner-guard.yml"


def test_deploy_workflow_integrity() -> None:
    """Ensure critical checks are present in the deployment workflow."""
    assert WORKFLOW_PATH.exists(), "Deployment workflow file missing"

    with open(WORKFLOW_PATH, encoding="utf-8") as f:
        content = f.read()

    # Check for Pre-build checks (accept python3 or python invocation)
    link_check_present = "src.tools.check_links" in content
    assert link_check_present, "Pre-build link check must run as module to resolve imports"

    # Check for Post-build checks (accept python3 or python invocation)
    health_check_present = "src.tools.check_site_health --fail-on broken" in content
    assert health_check_present, "Post-build site health check missing"

    # Check for Verification
    assert "Verify Deployment" in content, "Deployment verification step missing"
    assert "curl" in content, "Curl verification missing"
    assert "PYTHONPATH: ." in content, "Deploy workflow must set PYTHONPATH for script imports"
    assert "frontend asset" in content.lower(), "Deploy workflow should verify frontend asset sync"
    assert (
        "quarto-actions/render" in content
    ), "Deploy workflow must render the site before post-build checks"


def test_deploy_workflow_gates_local_and_live_every_page_evidence() -> None:
    """Pages may deploy only after the manifest matrix passes locally and live."""
    content = WORKFLOW_PATH.read_text(encoding="utf-8")

    assert "scripts/public_site_manifest.py" in content
    assert content.count("scripts/verify-public-site.js") >= 2
    assert "public-site-manifest.json" in content
    assert "source_revision" in content and "GITHUB_SHA" in content
    assert "npx playwright install" in content
    assert "public-site-verification" in content
    assert "upload-artifact" in content


def test_live_manifest_poll_retries_transient_non_json_responses() -> None:
    """Pages propagation may briefly return HTML without aborting the retry loop."""
    content = WORKFLOW_PATH.read_text(encoding="utf-8")
    live_poll = content.split("Verify Deployment Manifest and Every Public Page", maxsplit=1)[1]

    assert "for attempt in {1..60}; do" in live_poll
    assert "if SOURCE_REVISION=$(python3" in live_poll
    assert "2>/dev/null); then" in live_poll
    assert "--location" in live_poll or "-L" in live_poll


def test_only_live_every_page_verification_opts_into_bounded_document_retries() -> None:
    """Local evidence stays single-attempt while the revision-matched live gate retries 5xx."""
    content = WORKFLOW_PATH.read_text(encoding="utf-8")
    pre_live, live_step = content.split(
        "Verify Deployment Manifest and Every Public Page", maxsplit=1
    )

    assert "--document-retries" not in pre_live
    assert "--document-retry-delay-ms" not in pre_live
    assert "--document-retries 2" in live_step
    assert "--document-retry-delay-ms 500" in live_step


def test_live_verifier_targets_the_direct_canonical_pages_host() -> None:
    """Hosted verification must target the canonical site host matching CNAME and _quarto.yml (#4573)."""
    content = WORKFLOW_PATH.read_text(encoding="utf-8")

    assert 'PUBLIC_SITE_URL: "https://affinedrift.com"' in content


def test_ci_and_deploy_use_the_locally_qualified_quarto_version() -> None:
    """CI and Pages render with the single Quarto pin in `.quarto-version` (#4126)."""
    pinned = (ROOT_DIR / ".quarto-version").read_text(encoding="utf-8").strip()
    assert pinned == "1.8.26"
    for workflow in (WORKFLOW_PATH, CI_WORKFLOW_PATH):
        content = workflow.read_text(encoding="utf-8")
        assert "tr -d '[:space:]' < .quarto-version" in content
        assert "version: ${{ steps.quarto.outputs.version }}" in content
        assert 'version: "1.8.26"' not in content
        assert 'version: "1.6.39"' not in content


def test_deploy_runner_picker_does_not_depend_on_org_api_token() -> None:
    """Deploy routing should not fail when an org runner-listing token is stale."""
    assert WORKFLOW_PATH.exists(), "Deployment workflow file missing"
    content = WORKFLOW_PATH.read_text(encoding="utf-8")

    assert "RUNNER_CHECK_TOKEN" not in content
    assert "/actions/runners" not in content
    # The picker must emit a static label rather than interrogating the org
    # runners API, so that a stale token cannot break deployment. Which label it
    # picks is a policy question that depends on repository visibility -- this
    # repo is public, so it routes to free hosted runners -- and is checked by
    # the local-only runner guard, not here.
    assert re.search(
        r"^\s*echo \"runner=[A-Za-z0-9_.-]+\"", content, re.MULTILINE
    ), "Deploy workflow must assign a static runner label"


def test_local_only_guard_does_not_run_on_main_pushes() -> None:
    """Standalone hosted-runner canary should not mark normal main pushes red."""
    assert LOCAL_ONLY_GUARD_WORKFLOW_PATH.exists(), "Local-only guard workflow file missing"
    content = LOCAL_ONLY_GUARD_WORKFLOW_PATH.read_text(encoding="utf-8")

    assert "\n  push:" not in content
    assert "\n  workflow_dispatch:" in content
    assert "\n  pull_request:" in content


def test_local_only_guard_embedded_python_has_no_actions_expression_tokens() -> None:
    """Embedded Python must not be interpolated as an Actions expression."""
    content = LOCAL_ONLY_GUARD_WORKFLOW_PATH.read_text(encoding="utf-8")
    _, embedded_python = content.split("        run: |", maxsplit=1)

    assert "${{" not in embedded_python


def test_ci_workflow_builds_site_for_e2e_and_audits_dependencies() -> None:
    """Ensure PR CI builds generated docs and audits Python dependencies."""
    assert CI_WORKFLOW_PATH.exists(), "CI workflow file missing"

    content = CI_WORKFLOW_PATH.read_text(encoding="utf-8")

    assert "pip-audit" in content, "CI workflow should audit Python dependencies"
    assert (
        "pip-audit -r requirements.txt || true" not in content
    ), "CI dependency audit must not be fail-open"
    assert "--cov=src" in content, "CI coverage should target the full src tree"
    assert "--cov=src/tools" not in content, "CI coverage scope must not exclude core packages"
    assert "Build site for E2E" in content, "E2E lane should build the site before testing"
    assert (
        "quarto render" in content or "quarto-actions/render" in content
    ), "E2E lane must render docs artifacts"
    assert (
        "scripts/sync_frontend_assets.py" in content
    ), "E2E lane should use the shared frontend sync path"
    assert (
        "Skipping e2e smoke tests" not in content
    ), "E2E lane should not silently skip smoke tests by default"


def test_ci_captures_revision_bound_representative_visual_evidence() -> None:
    """PR CI must preserve the governed route-family screenshot contract."""
    content = CI_WORKFLOW_PATH.read_text(encoding="utf-8")

    # #4126: the E2E lane renders the whole site once, so every representative
    # route family is present without a hand-maintained per-file render list.
    assert "run: quarto render --to html" in content
    assert "quarto render books/index.qmd" not in content
    assert "quarto render index.qmd" not in content

    assert "Capture governed representative visual evidence" in content
    assert "python3 scripts/bundle_css.py" in content
    assert content.index("python3 scripts/bundle_css.py") < content.index(
        "scripts/verify-public-site-visual.js"
    )
    assert "scripts/prune_internal_docs_from_deploy.py --docs-dir _site" in content
    assert "scripts/public_site_manifest.py" in content
    assert '--source-revision "$GITHUB_SHA"' in content
    assert "scripts/verify-public-site-visual.js" in content
    assert "pr-representative.json" in content
    assert "candidate-baseline.json" in content
    assert "public-site-visual-evidence-${{ github.sha }}" in content
    assert "python3 scripts/e2e_relevant_paths.py" in content


def test_ci_enforces_scientific_claim_audit_coverage_when_e2e_renders_site() -> None:
    """PR CI must enforce publication claim-audit coverage after full-site E2E render (#4694)."""
    content = CI_WORKFLOW_PATH.read_text(encoding="utf-8")

    assert "Enforce scientific claim-audit coverage" in content
    assert "scripts.generate_claim_audit_inventory" in content
    assert "--manifest _site/public-site-manifest.json" in content
    assert "--check" in content
    assert "--enforce-publication" in content


def test_e2e_quarto_render_is_cached_and_skipped_only_on_exact_source_hash_match() -> None:
    """WEB-13.1 (#4595): skip the ~14-minute render only on an exact cache hit.

    An inexact match (any rendered source changed) must still take the full,
    unconditional `quarto render --to html` path that #4126 relies on for
    complete route coverage -- a restore-keys fallback could restore a _site/
    tree that does not reflect the current commit, so it must not be used.
    """
    content = CI_WORKFLOW_PATH.read_text(encoding="utf-8")

    # The helper hashes Git's complete index payload, excluding only paths
    # proven not to participate in Quarto rendering.
    _, after_key_id = content.split("id: quarto_cache_key\n", maxsplit=1)
    key_step, _ = after_key_id.split("- name:", maxsplit=1)
    assert "python3 scripts/quarto_cache_key.py --repo-root ." in key_step
    assert "hashFiles(" not in key_step
    helper = (ROOT_DIR / "scripts" / "quarto_cache_key.py").read_text(encoding="utf-8")
    assert '["git", "ls-files", "-s", "-z", "--", "."]' in helper
    for excluded in ("tests/", ".github/", "docs/development/", "SPEC.md", "changes/"):
        assert excluded in helper
    e2e_job = content.split("  e2e-tests:", maxsplit=1)[1]
    assert e2e_job.index("Compute Quarto render cache key") < e2e_job.index("actions/setup-python@")

    assert "id: quarto_cache\n" in content
    _, after_cache_id = content.split("id: quarto_cache\n", maxsplit=1)
    cache_step, render_step = after_cache_id.split("Build site for E2E", maxsplit=1)

    assert "uses: actions/cache/restore@" in cache_step
    assert "key: ${{ steps.quarto_cache_key.outputs.key }}" in cache_step
    assert "restore-keys" not in cache_step
    assert "steps.quarto_cache.outputs.cache-hit != 'true'" in render_step
    assert "run: quarto render --to html" in render_step

    # Deploy always does a clean full render; criterion 3 stays untouched.
    assert "actions/cache@" not in WORKFLOW_PATH.read_text(encoding="utf-8")


CACHE_PIN = "55cc8345863c7cc4c66a329aec7e433d2d1c52a9"


def _step_block(text: str, step_name: str) -> str:
    """Return one workflow step's YAML block for a given ``- name:`` header."""
    _, _, rest = text.partition(f"- name: {step_name}\n")
    block, _, _ = rest.partition("\n      - ")
    return block


def test_e2e_quarto_cache_is_restored_and_saved_explicitly() -> None:
    """#5342 follow-up: persist the render before Playwright/axe can lose it.

    The combined actions/cache step only saves in its job-end post phase and
    only when the whole job succeeded. The e2e lane spends ~20 more minutes in
    Playwright and the axe sweep after the render under a 90-minute timeout, so
    a failed or cancelled run discarded a completed render and a rerun of the
    unchanged head re-paid it in full.
    """
    content = CI_WORKFLOW_PATH.read_text(encoding="utf-8")

    restore = _step_block(content, "Restore cached Quarto render")
    assert f"uses: actions/cache/restore@{CACHE_PIN}" in restore
    assert "restore-keys:" not in restore
    assert "key: ${{ steps.quarto_cache_key.outputs.key }}" in restore
    assert "_site" in restore
    assert ".quarto" in restore

    save = _step_block(content, "Save Quarto render cache")
    assert f"uses: actions/cache/save@{CACHE_PIN}" in save
    assert "key: ${{ steps.quarto_cache_key.outputs.key }}" in save
    assert "_site" in save
    assert ".quarto" in save
    assert "steps.e2e_changes.outputs.run == 'true'" in save
    assert "steps.quarto_cache.outputs.cache-hit != 'true'" in save

    e2e_job = content.split("  e2e-tests:", maxsplit=1)[1]
    assert (
        e2e_job.index("run: quarto render --to html")
        < e2e_job.index("- name: Save Quarto render cache")
        < e2e_job.index("- name: Sync Frontend Assets")
    ), "the cache must be saved at the point of production, before downstream steps can fail"


def test_seed_workflow_saves_the_seeded_render_early() -> None:
    """The seed job must persist its render before a late step can strand it."""
    text = (ROOT_DIR / ".github" / "workflows" / "seed-quarto-e2e-cache.yml").read_text(
        encoding="utf-8"
    )
    assert f"uses: actions/cache/restore@{CACHE_PIN}" in text
    assert f"uses: actions/cache/save@{CACHE_PIN}" in text
    assert text.index("run: quarto render --to html") < text.index(
        "- name: Save seeded Quarto render cache"
    )
    # Its only consumer re-runs the sync step, so syncing in the seed job
    # delayed the save without changing what was cached.
    assert "Sync frontend assets after render" not in text


def test_cross_browser_nightly_shares_the_canonical_quarto_cache_key() -> None:
    """#5301/#4595: nightly must produce and consume the same key as the PR lane.

    Its inlined ``git ls-files | sha256sum`` v2 hash excluded different paths
    and hashed different bytes than scripts/quarto_cache_key.py's v3 key, so
    the nightly never restored a seeded render despite claiming to.
    """
    text = (ROOT_DIR / ".github" / "workflows" / "cross-browser-nightly.yml").read_text(
        encoding="utf-8"
    )
    assert "python3 scripts/quarto_cache_key.py --repo-root ." in text
    assert "uses: actions/cache/restore@" in text
    assert "uses: actions/cache/save@" in text


def test_no_workflow_recomputes_the_quarto_cache_key_inline() -> None:
    """scripts/quarto_cache_key.py is the single source of truth for the key."""
    for workflow in sorted((ROOT_DIR / ".github" / "workflows").glob("*.yml")):
        assert "quarto-render-v" not in workflow.read_text(encoding="utf-8"), workflow


def test_pr_axe_lane_retries_transient_subresource_drops() -> None:
    """A dropped local-server connection is transient noise, not an 80-minute rerun.

    Run 46688743757 lost the axe lane to net::ERR_CONNECTION_CLOSED on three
    vendored MathJax woff requests after every one of the 1,216 cells scanned
    clean. The #5544 bounded evidence reload only engages when
    ``--document-retries`` is non-zero, and the axe step never passed it.
    """
    content = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
    axe_step = _step_block(content, "Run axe-core on every route")

    assert "--document-retries 2" in axe_step
    assert "--document-retry-delay-ms 500" in axe_step
    assert "--axe fail" in axe_step, "retry hardening must not soften the axe gate"


@pytest.mark.integration
def test_quarto_render_and_resource_declarations_avoid_metadata_exclusions() -> None:
    """Current Quarto inputs must not overlap the SPEC.md or changes exclusions."""
    config = yaml.safe_load((ROOT_DIR / "_quarto.yml").read_text(encoding="utf-8"))
    project = config["project"]
    declarations = [*project["render"], *project["resources"]]

    assert declarations
    assert all(isinstance(value, str) for value in declarations)
    assert not any(value.lstrip("!") == "SPEC.md" for value in declarations)
    assert not any(value.lstrip("!").startswith("changes/") for value in declarations)


def test_requirements_integrity() -> None:
    """Ensure build dependencies are present."""
    assert REQUIREMENTS_PATH.exists()

    with open(REQUIREMENTS_PATH, encoding="utf-8") as f:
        reqs = f.read()

    bs4_present = "beautifulsoup4" in reqs
    assert bs4_present, "beautifulsoup4 missing from requirements (needed for health check)"
    assert "pytest==9." in reqs, "pytest should be pinned to a modern 9.x release"
    assert "9.1.1" in reqs, "pytest must stay below 9.2.0 until upstream fixes benchmark/approx"


def test_check_scripts_exist() -> None:
    """Ensure the check scripts actually exist."""
    assert (ROOT_DIR / "src" / "tools" / "check_links.py").exists()
    assert (ROOT_DIR / "src" / "tools" / "check_site_health.py").exists()
    assert (ROOT_DIR / "src" / "tools" / "check_redirects.py").exists()


def test_deploy_workflow_enforces_url_stability_and_redirect_policy() -> None:
    """Deploy must fail if a previously published route disappears without a redirect (#4503)."""
    content = WORKFLOW_PATH.read_text(encoding="utf-8")

    assert "src.tools.check_redirects" in content
    assert "--previous-manifest" in content
    assert "--current-manifest _site/public-site-manifest.json" in content
    assert "--redirects config/redirects.yml" in content
    assert content.index("Fetch previously deployed manifest") < content.index(
        "Verify URL Stability and Redirect Policy"
    )
    assert (ROOT_DIR / "config" / "redirects.yml").exists()


def test_ci_workflow_runs_content_lint_tests() -> None:
    """CI should run content-lint checks explicitly after the default test pass."""
    assert CI_WORKFLOW_PATH.exists(), "CI workflow file missing"
    content = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "Run Content Lint Tests" in content
    assert "pytest --override-ini addopts=" in content
    assert "-m content_lint" in content


def test_anti_phantom_guard_uses_gh_jq_not_runner_jq() -> None:
    """The anti-phantom guard must not depend on jq being installed on local runners."""
    assert ANTI_PHANTOM_WORKFLOW_PATH.exists(), "Anti-phantom workflow file missing"
    content = ANTI_PHANTOM_WORKFLOW_PATH.read_text(encoding="utf-8")

    assert " | jq " not in content
    assert "--jq .changedFiles" in content


def test_seed_quarto_e2e_cache_workflow_seeds_default_branch_cache() -> None:
    """#5342: main push job seeds the exact quarto cache key without restore-keys."""
    seed = ROOT_DIR / ".github/workflows/seed-quarto-e2e-cache.yml"
    assert seed.is_file()
    text = seed.read_text(encoding="utf-8")
    assert "python3 scripts/quarto_cache_key.py --repo-root ." in text
    assert "- main" in text or "main" in text.split("branches:", maxsplit=1)[1][:80]
    assert "restore-keys" not in text
    e2e = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
    cache_step = e2e.split("id: quarto_cache\n", maxsplit=1)[1].split(
        "Build site for E2E", maxsplit=1
    )[0]
    assert "restore-keys" not in cache_step


@pytest.mark.skipif(
    not LATEX_RELEASE_WORKFLOW_PATH.exists(),
    reason="latex-release-volumes.yml not yet created",
)
def test_latex_release_workflow_integrity() -> None:
    """Ensure textbook release workflow compiles and uploads Vol I/II PDFs."""
    content = LATEX_RELEASE_WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "Volume_I" in content
    assert "Volume_II" in content
    assert "gh release upload" in content
