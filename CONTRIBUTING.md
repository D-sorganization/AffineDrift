# Contributing to AffineDrift

Thank you for your interest in contributing to AffineDrift! This document provides guidelines for contributing to the project.

## Ways to Contribute

1. **Report Issues**: Found a typo, broken link, or bug? [Open an issue](https://github.com/D-sorganization/AffineDrift/issues)

2. **Suggest Resources**: Know a great video, paper, or tool related to affine control theory or golf biomechanics? Let us know!

3. **Improve Documentation**: Help make guides clearer for beginners

4. **Fix Bugs**: Submit pull requests for any issues you find

5. **Enhance Content**: Suggest improvements to explanations or add new sections

## Getting Started

### Prerequisites

- **Git** - Version control
- **Python 3.8+** - For build scripts and tools
- **Quarto** - Static site generator ([Install Quarto](https://quarto.org/docs/get-started/))
- **Node.js** (optional) - For JavaScript linting and testing

### Initial Setup

1. **Fork the repository** on GitHub

2. **Clone your fork**:

   ```bash
   git clone https://github.com/YOUR-USERNAME/AffineDrift.git
   cd AffineDrift
   ```

3. **Install Python dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

4. **Verify Quarto installation**:

   ```bash
   quarto check
   ```

5. **Create a branch**:
   ```bash
   git checkout -b feature/your-feature-name
   ```

### Development Workflow

1. **Make your changes** to `.qmd` files (Quarto markdown)
2. **Preview locally**:
   ```bash
   quarto preview
   ```
3. **Run quality checks**:

   ```bash
   # Python linting
   ruff check .
   ruff format .

   # Type checking
   mypy .

   # Run tests
   pytest
   ```

4. **Build the site**:
   ```bash
   quarto render
   ```
5. **Commit and push**:
   ```bash
   git add .
   git commit -m "feat: your descriptive commit message"
   git push origin feature/your-feature-name
   ```
6. **Open a pull request** on GitHub

## Code Guidelines

### Quarto Markdown (.qmd)

Quarto files are the source for all content pages.

**Structure:**

```yaml
---
title: "Your Article Title"
description: "Brief description for SEO"
subtitle: "Optional Subtitle"
author: "Your Name"
status: "available" # available, validated, experimental, planned, deprecated, opinion
audience-level: "advanced" # intro, intermediate, advanced, research
prerequisites:
  - "articles/theory-part1.html"
summary-plain: "Plain-language summary of findings (maximum 60 words)."
abstract: "Formal technical or scientific abstract of the derivation or model."
key-takeaways:
  - "First core takeaway statement."
  - "Second core takeaway statement."
  - "Third core takeaway statement."
date: "2026-01-22" # 'date: today' is prohibited; use verified date or 'Date unverified'
date-source: "initial-publication-record" # or archive-record, unverified, etc.
date-modified: "2026-09-10"
last-reviewed: "2026-09-10"
canonical: "/articles/your-title.html"
evidence-rung: "mathematical-identity" # or qualified-simulation, measured-participant-result, etc.
categories: [theory-core]
---
## Introduction

Your content here...
```

**Article Front-Matter Schema (WEB-03.1 #4506):**

All articles are governed by `schemas/article-front-matter-v1.schema.json`.

- **Core pages** must strictly define all required fields (`status`, `audience-level`, `summary-plain`, `abstract`, `key-takeaways`, `date`, `date-modified`, `last-reviewed`, `canonical`, `evidence-rung`).
- **`date: today` is strictly prohibited** across the entire repository. Dates must be explicit or marked `Date unverified` with `date-source: unverified`.
- **`summary-plain`** must not exceed 60 words.
- **`key-takeaways`** must contain between 3 and 5 items.
- **`caveats` block (WEB-03.4 #4509):** Isolates scope boundaries into the standardized "What This Shows / What It Does Not Show" component. Requires `establishes` (positive assertions with scope bounds) and `does-not-establish` (negative boundaries and limitations retained from prose), with optional `evidence-level`, `open-critiques`, and `next-gate`.
- Non-core articles undergoing migration are tracked in `config/article-front-matter-allowlist.yml` and burned down over time.

### Editorial and Writing Standards

All article prose and educational content must adhere to:

- [Editorial Style Guide](docs/development/editorial-style-guide.md) (WEB-12.1): Establishes editorial voice, mathematical confidence, the standardized "What This Shows / What It Does Not Show" caveat block (WEB-03.4), glossary linking via `{{< term drift >}}`, layer readability targets (lay blocks $\le$ Grade 10), analogy boundaries ("say where the analogy breaks"), and banned internal jargon (WEB-12.2).
- [Writing Style Guide](docs/development/writing-style-guide.md): Sentence-level standards, active voice, and anti-nominalization metrics.

**Best Practices:**

- Use YAML frontmatter for metadata conforming to the schema
- Include `description` for SEO
- Add `categories` for organization
- Use proper heading hierarchy (h2, h3, h4)
- Include alt text for images: `![Description](image.png)`
- Cite sources using bibliography references (see citation guidelines below)

**Citation Guidelines (issue #1441):**

AffineDrift uses a mixed citation approach. When writing new content:

1. **Prefer Quarto's `@key` citation system** for formal articles. Add the bibliography key to `data/bibliography.json` or the article's local `.bib` file, then use `[@khalil2002nonlinear]` inline.
2. **For website-oriented pages** (research reviews, resource pages) where formal citations are awkward, use inline references with author-year format: _(Khalil 2002, §4.1)_.
3. **Avoid mixing styles** within a single article — choose one approach and be consistent.
4. **Required frontmatter for articles with formal citations:**
   ```yaml
   bibliography: ../references.bib # or path to relevant .bib file
   ```
5. The global bibliography is in `data/bibliography.json` (JSON) and `data/bibliography.yaml` (YAML). When adding new references, add them to `data/bibliography.yaml` as the canonical source.

**Math Equations:**

- Inline: `$E = mc^2$`
- Display: `$$\frac{a}{b}$$`
- Use LaTeX syntax for equations

**Code Blocks:**

````markdown
```python
def example():
    return "Hello"
```
````

### Content Deprecation and Archive Policy (WEB-13.9)

AffineDrift maintains an immutable, evidence-bounded scientific record. Content is never silently altered or removed. When a page, derivation, or article family is superseded, the following lifecycle rules apply:

#### 1. When a Page Is Deprecated

A page or document enters the **Deprecated** publication state under any of the following conditions:

- **Consolidation & Supersession (WEB-02.4):** An exploratory series, standalone draft, or multi-part rendition is superseded by a definitive, peer-reviewed, or unified canonical edition (e.g., earlier draft series replaced by a canonical monograph or unified series hub).
- **Theoretical or Terminological Standardization:** The formulations, coordinates, or terminology used in an early article are superseded by a standardized framework (e.g., Drift-Control Ratio terminology standardization, canonical Lagrangian power accounting).
- **Archival Retirement:** A working draft or internal document is retired from the active public reading path while retained for citation continuity, provenance, and auditability.

#### 2. How Deprecated Pages Are Bannered

Deprecated documents must clearly signal their status to readers so they are never mistaken for active research or canonical models:

- **Frontmatter Declaration:** Set `status: "deprecated"` in the YAML frontmatter. Specify the authoritative replacement using the `canonical:` field (e.g., `canonical: "/pages/tangent-hyperplanes.html"`).
- **Semantic Deprecation Banner:** Include a prominent `.status-banner--deprecated` component immediately below the article title or at the top of the body:
  ```html
  <aside class="status-banner status-banner--deprecated">
    <p class="status-banner__title">
      Status:
      <a
        href="how-to-read.html#publication-states"
        class="status-badge status-badge--deprecated"
        title="Deprecated — Click to Read Publication State Definition"
        ><svg
          class="status-badge__icon"
          aria-hidden="true"
          width="13"
          height="13"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2.2"
          stroke-linecap="round"
          stroke-linejoin="round"
        >
          <path
            d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"
          ></path>
          <line x1="12" y1="9" x2="12" y2="13"></line>
          <line x1="12" y1="17" x2="12.01" y2="17"></line></svg
        ><span class="status-badge__text">Deprecated</span></a
      >
    </p>
    <p class="status-banner__body">
      This document is preserved strictly for historical context, backwards
      compatibility, and audit history. It is not recommended for current
      modeling or research.
    </p>
    <p class="status-banner__body">
      <strong>Canonical edition:</strong> Please consult the
      <a href="[canonical-url]">[Canonical Title]</a> for the authoritative
      derivation and current evidence bounds.
    </p>
  </aside>
  ```
- **Provenance Note:** If the document has a specific lineage or superseded status, attach an accompanying `<aside class="provenance-note">` recording its historical origin and relationship to current work.

#### 3. When a Page Is Removed

- **Preservation by Default:** Public pages and published URLs are **never deleted**. Breaking external inbound links, academic citations, or audit records is strictly prohibited.
- **Physical Removal Scope:** File deletion is restricted solely to temporary untracked scratch files, ephemeral test outputs, or unindexed duplicates that were never referenced in any public sitemap, manifest, or commit reachable from release tags.
- **Navigation De-indexing:** Deprecated pages are removed from primary reading paths, active navbar menus, and current series sidebars, remaining accessible via direct links, archival lists, and audit ledgers.

#### 4. URL Preservation and Redirects

- **Permanent URLs:** If a page must be relocated or reorganized, register the old route in the page's Quarto frontmatter using `aliases:` (e.g., `aliases: [/articles/old-slug.html]`). Quarto generates client-side redirect stubs preserving all existing inbound links.
- **Canonical Pointers:** Every deprecated page must declare a `canonical:` URL in its frontmatter pointing directly to its modern successor, preventing search index fragmentation.

### Python

Follow PEP 8 and project-specific standards in [AGENTS.md](AGENTS.md):

- **NO `print()` statements** - Use `logging` module
- **Type hints** for all functions
- **Docstrings** (Google or NumPy style)
- **No wildcard imports** (`from module import *`)
- **Specific exception handling** (no bare `except:`)

**Example:**

```python
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

def process_file(file_path: Path) -> dict[str, str]:
    """
    Process a file and return results.

    Args:
        file_path: Path to the file to process

    Returns:
        Dictionary containing processing results

    Raises:
        FileNotFoundError: If file doesn't exist
    """
    logger.info(f"Processing {file_path}")
    # Implementation
    return {"status": "success"}
```

### HTML

- Use semantic HTML5 elements (`<article>`, `<section>`, `<nav>`)
- Maintain consistent indentation (2 spaces)
- Add comments for complex sections
- Ensure accessibility (alt text, ARIA labels, semantic markup)
- Validate with `html-validate` (configured in `.htmlvalidate.json`)

### CSS

- Use existing design tokens (`css/tokens/colors.css`, `css/tokens/spacing.css`, …) for every color and dimension. **No hardcoded hex** outside `css/tokens/**`.
- Follow BEM naming convention for new classes
- Keep specificity low (avoid `!important`)
- Add comments for non-obvious styles
- Test responsive behavior (mobile-first approach)
- Use `stylelint` for linting

**Style discipline (EPIC #3140).** The CI hook `style-discipline-qmd` (see `.pre-commit-config.yaml`) rejects any of the following in a top-level QMD page:

| Forbidden                                   | Replace with                                     |
| ------------------------------------------- | ------------------------------------------------ |
| `style="..."` inline attribute              | A class in `css/components/` or `css/utilities/` |
| `linear-gradient(...)` on a card or section | A solid token-driven background                  |
| `#abc` / `#abcdef` hardcoded hex            | `var(--color-*)` from `css/tokens/colors.css`    |
| Emoji in `content:` rules                   | An inline `<span>` if absolutely required        |

**Canonical primitives.** Use these instead of rolling new card / button / sidebar styling per page:

- `.site-card`, `.site-card--inline`, `.site-card--feature`, `.site-card--brand`, `.site-card--callout`
- `.site-button`, `.site-button--ghost`, `.site-button--on-brand`, `.site-button--on-brand-ghost`
- `.section-stack` for vertical rhythm with a divider between children
- `.page-sidebar` for sticky structural sidebars
- `.entry-list` (with `__item`, `__title`, `__dek`) for typographic link lists
- `.provenance-note` for citation / scope-limitation asides
- `.home-hero` for the home page only
- `.status-banner` (`--info`, `--warning`, `--exploratory`) for page-status callouts
- `.status-badge` (`--available`, `--validated`, `--experimental`, `--planned`, `--deprecated`, `--opinion`) and `{{< status [state] >}}` shortcode for publication state labels (replaces legacy `.status-pill`)

**Example:**

```css
/* Component: Article Card */
.article-card {
  /* Block */
  border: 1px solid var(--color-neutral-200);
  border-radius: 6px;
}

.article-card__title {
  /* Element */
  color: var(--text-primary);
}

.article-card--featured {
  /* Modifier */
  border-color: var(--color-primary-light);
}
```

### JavaScript

- Use ES6+ features (arrow functions, `const`/`let`, template literals)
- **NO `var`** - Use `const` by default, `let` if reassignment needed
- Add JSDoc comments for functions
- Avoid global variables
- Use strict equality (`===`, `!==`)
- Test in multiple browsers
- Follow patterns in existing `js/` modules (utils.js, navigation.js, ui-components.js, etc.)

**Example:**

```javascript
/**
 * Scrolls to a specific element with offset
 * @param {string} elementId - ID of target element
 * @param {number} offset - Scroll offset in pixels
 */
const scrollToElement = (elementId, offset = 140) => {
  const element = document.getElementById(elementId);
  if (!element) {
    console.error(`Element ${elementId} not found`);
    return;
  }

  const position =
    element.getBoundingClientRect().top + window.scrollY - offset;
  window.scrollTo({ top: position, behavior: "smooth" });
};
```

### Visual-Regression Snapshots (Playwright)

Layout regressions (e.g. mobile horizontal overflow) are guarded by
`tests/e2e/visual.spec.js` (issue #3328), which has two kinds of checks:

- **Layout invariants** — no horizontal overflow at 375 / 768 / 1440px and
  single-column collapse of the responsive layouts. These need no image
  baselines and run in CI.
- **Pixel snapshots** — `expect(page).toHaveScreenshot()` for the homepage,
  article index, overview, and bibliography at the three viewports.

Pixel baselines are **platform-specific** (font hinting and antialiasing differ
across OSes), so they are committed per CI platform and regenerated whenever an
intentional visual change lands:

```bash
# Render the test pages and sync assets first:
quarto render index.qmd resources/articles.qmd pages/overview.qmd resources/bibliography.qmd --to html
python3 scripts/sync_frontend_assets.py

# Generate / update committed baselines (run on the same OS as CI, e.g. Linux):
npx playwright test tests/e2e/visual.spec.js --update-snapshots

# Verify against the committed baselines:
npx playwright test tests/e2e/visual.spec.js
```

Commit the resulting `tests/e2e/visual.spec.js-snapshots/` directory. Volatile
regions (search inputs, dates) are masked so they cannot cause false diffs.

### Reporting a technical error

If you find a mathematical error, sign error, or a missing assumption in the text, we want to know. The project requires high rigor, as described in [`content-development/RIGOR_GUIDE.md`](content-development/RIGOR_GUIDE.md).
Please report these issues using the [Content Correction](.github/ISSUE_TEMPLATE/content-correction.md) template.
You must verify the error (e.g. by derivation, script, or observation in both `.tex` and `.qmd` trees). The project has a commitment to acknowledge technical reports and provide written reasons if a report is rejected.

### Content Writing

- Use clear, accessible language
- Explain technical terms on first use
- Maintain consistent tone (professional but approachable)
- Check spelling and grammar
- Cite sources appropriately
- Include "Layman's Terms" sections for complex topics
- Add "Critics Corner" for addressing potential objections

## Review and Merge Guidelines

Pull requests and required status checks are mandatory. Reviews are optional and
risk-driven; no named maintainer is a standing release gate.

### Merge Requirements

1. **Every change reaches `main` through a pull request** and an ordinary protected merge.
2. **All required checks must pass on the exact head** before merge.
3. **Approving reviews required: zero.** Request optional review for specialized ownership, security, or unresolved design risk; do not require `@dieterolson` or another named maintainer by default.

### What Reviewers Should Check

Code reviews should assess these dimensions:

- **Code Quality**

  - Does the code follow project style guidelines (`ruff`, `mypy`)?
  - Are there any obvious bugs or logic errors?
  - Is error handling appropriate?
  - Are all functions type-hinted and documented?

- **Test Coverage**

  - Are new functions/features covered by tests?
  - Do tests follow AAA pattern (Arrange-Act-Assert)?
  - Is coverage adequate for the change scope?
  - Are edge cases tested?

- **Design & Architecture**

  - Does the change align with the project structure?
  - Are there any potential performance issues?
  - Does the change introduce technical debt?
  - Should an ADR be added for architecture-impacting changes?

- **Documentation**
  - Are docstrings present and accurate?
  - Is CONTRIBUTING.md or README updated if needed?
  - Are inline comments provided for non-obvious code?

### Review Checklist

Use this checklist when reviewing PRs:

- [ ] Code style and formatting pass all linting checks
- [ ] Type hints are present and correct (mypy passes)
- [ ] All new functions have docstrings
- [ ] Tests are added/updated and passing
- [ ] No `print()` statements (use `logging`)
- [ ] Error handling is specific (no bare `except:`)
- [ ] Performance implications considered
- [ ] Documentation updated (if applicable)
- [ ] Commit messages follow conventional format
- [ ] No merge conflicts with target branch

### Tips for Effective Reviews

1. **Be constructive** — offer suggestions, not just criticism
2. **Ask questions** — if something seems unclear, ask for clarification
3. **Acknowledge good code** — point out well-written sections
4. **Review promptly** — aim for <24 hour turnaround
5. **Respect author intent** — understand the problem being solved before critiquing
6. **Learn together** — reviews are two-way knowledge sharing opportunities

## Pull Request Process

### Review Policy

Pull requests need independent, meaningful review before merge.

- The PR author must not approve or merge their own PR.
- At least one reviewer who is not the author should approve every code, workflow,
  dependency, deployment, or content-architecture change.
- Reviews should check correctness, tests, security, maintainability, and
  ownership impact; approval means those areas were considered, not just that CI
  passed.
- New commits after approval should be treated as stale until the reviewer has
  checked the updated diff.
- Rotate reviewers across modules when possible so knowledge is not concentrated
  in one author or one subsystem owner.
- Architecture-impacting changes should include an ADR or a clear rationale in
  the PR description before review is requested.

### Required Repository Merge Enforcement

Repository administrators should keep the default-branch ruleset aligned with
these settings:

- Require a pull request before merging to `main`.
- Require zero approving reviews.
- Require configured status checks on the exact PR head.
- Resolve any review threads created by optional review before merge.
- Keep direct pushes, branch deletion, and non-fast-forward updates blocked.

A PR is not ready while required checks are pending or failing, the head is
stale, or optional review feedback remains unresolved. Named-maintainer approval
is not part of readiness.

### Architecture Decision Records (ADR)

For architecture-impacting changes, add or update an ADR in `docs/adr/`.

- Use `docs/adr/ADR_TEMPLATE.md`
- Include context, decision, alternatives, and consequences
- Link the ADR in the pull request description

Examples of changes requiring ADRs:

- New boundary/layering rules
- Major testing strategy changes
- Canonical source-of-truth changes for generated/synced assets

### Before Submitting

1. **Run all quality checks locally**:

   ```bash
   # Python linting (REQUIRED - must pass)
   ruff check .
   ruff check --fix .  # Auto-fix issues
   ruff format .       # Format code

   # Type checking
   mypy .

   # Run tests
   pytest

   # HTML validation
   html-validate "_site/**/*.html"
   ```

2. **Build and verify the site**:

   ```bash
   quarto render
   # Check for build errors
   # Verify changes in _site/ directory
   ```

3. **Check for common issues**:
   - No trailing whitespace
   - Imports are sorted
   - All functions have type hints
   - All functions have docstrings
   - No `print()` statements (use `logging`)

### Commit Message Format

Use [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <description>

[optional body]

[optional footer]
```

**Types:**

- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes (formatting, no logic change)
- `refactor`: Code refactoring
- `test`: Adding or updating tests
- `chore`: Maintenance tasks

**Examples:**

```bash
git commit -m "feat(articles): add new article on drift ratio"
git commit -m "fix(navigation): correct broken link in sidebar"
git commit -m "docs(readme): update installation instructions"
git commit -m "test(scripts): add tests for sitemap generator"
```

### Creating the Pull Request

1. **Push your branch**:

   ```bash
   git push origin feature/your-feature-name
   ```

2. **Open PR on GitHub** with:

   - **Clear title** following commit message format
   - **Description** including:
     - What changes did you make?
     - Why did you make them?
     - How did you test them?
     - Screenshots (if UI changes)
   - **Link related issues** using `Fixes #123` or `Relates to #456`

3. **Ensure CI passes**:

   - All GitHub Actions workflows must pass
   - Fix any linting or test failures
   - Address any security warnings

4. **Keep PRs focused**:

   - One feature or fix per PR
   - Avoid mixing unrelated changes
   - Keep diffs manageable (< 500 lines preferred)

5. **Respond to feedback**:
   - Address reviewer comments promptly
   - Push additional commits to the same branch
   - Mark conversations as resolved when addressed
   - Re-request review after pushing material changes

### PR Checklist

- [ ] Code follows project style guidelines
- [ ] All linting checks pass (`ruff`, `mypy`)
- [ ] Tests added/updated and passing
- [ ] Documentation updated (if needed)
- [ ] Required checks pass on the exact head
- [ ] Optional review focus areas documented when risk or ownership warrants review
- [ ] Commit messages follow conventional format
- [ ] PR description is clear and complete
- [ ] No merge conflicts with main branch
- [ ] CI/CD pipeline passes

## Merging

Pull requests merge through the GitHub merge queue. Arm auto-merge (squash) and the
queue rebuilds the PR on the latest `main`, runs the required checks once more, and
merges it. There is no need to update a PR branch by hand before merging.

## Reporting Issues

When reporting issues, please include:

- **Description**: What's the problem?
- **Steps to reproduce**: How can we see the issue?
- **Expected behavior**: What should happen?
- **Actual behavior**: What actually happens?
- **Screenshots**: If applicable
- **Browser/OS**: What environment are you using?

## Suggesting Resources

When suggesting resources for the Resources page:

1. **Verify the resource** is high-quality and relevant
2. **Provide complete information**:
   - Title
   - Author/Creator
   - URL
   - Brief description (1-2 sentences)
   - Why it's valuable
   - Publication date (if applicable)
3. **Suggest appropriate category**:
   - Video Lectures
   - Academic Papers/Books
   - Online Courses
   - Computational Tools
   - Helpful Links
4. **Format as Quarto markdown**:

   ```markdown
   ### Resource Title

   **Author:** Name
   **Link:** [URL](https://example.com)
   **Description:** Brief description of the resource.

   Why it's valuable: Explanation of relevance to affine control theory or golf biomechanics.
   ```

## Project Structure

Understanding the project layout:

```
AffineDrift/
├── articles/              # Article source files (.qmd)
├── docs/                  # Internal documentation (ADRs, dev logs, CSS plans)
├── _site/                 # Generated site (git-ignored; DO NOT edit directly)
├── scripts/               # Build and maintenance scripts
├── tools/                 # Utility tools
├── tests/                 # Test suites
├── src/                   # Source assets (CSS, JS)
│   ├── css/              # Stylesheets
│   ├── js/               # JavaScript modules
│   └── tools/            # Tool-specific assets
├── _quarto.yml           # Quarto configuration
├── custom.scss           # Custom styles

├── styles.css            # Compiled styles
└── requirements.txt      # Python dependencies
```

**Key Files:**

- `_quarto.yml` - Site configuration, navigation, metadata
- `custom.scss` - SCSS variables and custom styles
- `js/main.js` - ES6 module entry point (imports all js/ modules)
- `requirements.txt` - Python package dependencies

## Common Tasks

### Adding a New Article

1. Create `.qmd` file in `articles/` directory:

   ```bash
   touch articles/my-new-article.qmd
   ```

2. Add frontmatter. Copy the complete template under
   [Quarto Markdown (.qmd)](#quarto-markdown-qmd): every file under `articles/`
   is validated against `schemas/article-front-matter-v1.schema.json`, and a
   block with only `title`, `author`, `date`, `description` and `categories`
   fails it.

3. Write content using Markdown and LaTeX

4. Add to navigation in `_quarto.yml`:

   ```yaml
   website:
     navbar:
       left:
         - text: "Articles"
           menu:
             - text: "My New Article"
               href: articles/my-new-article.qmd
   ```

5. Build and preview:
   ```bash
   quarto preview
   ```

### Renaming or Moving a Page

External citations and search rankings depend on published URLs staying
reachable, so a rename or consolidation must never let an old URL go
dead (#4503):

1. Add a Quarto `aliases:` entry to the new page's frontmatter listing the
   old path so Quarto renders a redirect at the old URL:

   ```yaml
   ---
   title: "My New Article"
   aliases:
     - ../old-directory/old-article-name.html
   ---
   ```

2. Record the move in the redirect ledger, `config/redirects.yml`:

   ```yaml
   redirects:
     - from: /old-directory/old-article-name.html
       to: /new-directory/my-new-article.html
       issue: "#4503"
       since: "2026-09-29"
   ```

3. `src/tools/check_redirects.py` runs during the deploy workflow and
   compares the previous deploy's manifest against the new one: the
   deploy fails if a previously published route disappeared without a
   matching, rendered `redirects.yml` entry.

### Updating Styles

1. Edit `custom.scss` (NOT `styles.css` directly)
2. Quarto will compile SCSS to CSS automatically
3. Preview changes:
   ```bash
   quarto preview
   ```

### Adding JavaScript Features

1. Create or edit a module in `js/` (utils.js, navigation.js, ui-components.js, etc.)
2. Follow existing patterns and conventions
3. Test in multiple browsers
4. Add JSDoc comments

### Running Scripts

```bash
# Generate sitemap
python scripts/generate_sitemap.py

# Generate RSS feed
python scripts/generate_feed.py

# Generate search index
python scripts/generate_search_index.py

# Run quality checks
python scripts/seo_audit.py

# Check equations
python scripts/check-equations.py

# Refresh claim-audit evidence digests after editing any file a trust ledger binds
# (data/trust/*.json evidence_paths; supports path::test_function bindings, #4124)
python -m scripts.regenerate_claim_audit_evidence   # add --check to verify only
# In claim_audit_inventory.json only, a changed digest marks the route's review stale and
# --check fails until the route is reviewed again: record reviewed_on and review_commit,
# then remove review_state (#6243). site_trust_surface_audit.json digests are re-pinned
# without a stale marker, so re-review those routes yourself.
```

### Developing New Tools

When creating a new utility tool for the `src/tools/` directory:

#### Tool Template

```python
"""Brief description of what the tool does.

This tool [longer description of functionality and use cases].

Usage:
    python tool_name.py [options]

Example:
    python tool_name.py --input file.qmd --output result.html
    python tool_name.py --verbose

Note:
    Any important notes about usage or limitations.
"""

import argparse
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def process_file(path: Path, options: dict[str, str]) -> bool:
    """Process a single file.

    Args:
        path: Path to the file to process.
        options: Dictionary of processing options.

    Returns:
        True if processing succeeded, False otherwise.

    Raises:
        FileNotFoundError: If the input file doesn't exist.
        ValueError: If the file format is invalid.
    """
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    logger.info("Processing %s", path)
    # Implementation here
    return True


def main() -> None:
    """Main entry point for the tool."""
    parser = argparse.ArgumentParser(
        description="Tool description",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("input", type=Path, help="Input file path")
    parser.add_argument("--output", "-o", type=Path, help="Output file path")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    try:
        process_file(args.input, {"output": args.output})
        logger.info("Processing complete")
    except FileNotFoundError as e:
        logger.error("File error: %s", e)
        raise SystemExit(1) from e


if __name__ == "__main__":
    main()
```

#### Tool Development Checklist

1. **Structure**

   - [ ] Module-level docstring with usage examples
   - [ ] `main()` function as entry point
   - [ ] `if __name__ == "__main__":` guard
   - [ ] Argument parsing with `argparse`

2. **Documentation**

   - [ ] Google-style docstrings for all functions
   - [ ] Type hints for parameters and return values
   - [ ] Usage examples in module docstring

3. **Error Handling**

   - [ ] Specific exceptions (not bare `except:`)
   - [ ] Informative error messages
   - [ ] Proper exit codes

4. **Logging**

   - [ ] Use `logging` module (NO `print()`)
   - [ ] Configurable verbosity level
   - [ ] Meaningful log messages

5. **Testing**

   - [ ] Create `tests/test_<tool_name>.py`
   - [ ] Test happy path and error cases
   - [ ] Mock file I/O where appropriate

6. **Integration**
   - [ ] Add to `src/tools/README.md`
   - [ ] Update Quick Reference table
   - [ ] Add usage examples

### Extension Points

The AffineDrift project can be extended in several ways:

#### Custom Quarto Filters

Create custom Lua filters in `_extensions/`:

```lua
-- _extensions/my-filter/my-filter.lua
function Pandoc(doc)
  -- Process the entire document
  return doc
end
```

Register in `_quarto.yml`:

```yaml
filters:
  - _extensions/my-filter/my-filter.lua
```

#### Custom JavaScript Modules

Add interactive features in `src/js/`:

```javascript
// src/js/my-module.js
/**
 * Module description
 * @module my-module
 */

export const myFeature = {
  init() {
    // Initialization code
  },

  /**
   * Process data
   * @param {Object} data - Input data
   * @returns {Object} Processed result
   */
  process(data) {
    return data;
  },
};
```

Import in `js/main.js`:

```javascript
import { myFeature } from "./src/js/my-module.js";
myFeature.init();
```

#### Custom CSS Components

Add styles in `custom.scss`:

```scss
// Use existing variables
.my-component {
  color: var(--text-color);
  background: var(--bg-secondary);

  &__element {
    // BEM naming
  }

  &--modifier {
    // Variant styles
  }
}
```

## Example Pull Requests

### Example: New Article PR

**Title:** `feat(articles): add article on drift ratio analysis`

**Description:**

```markdown
## Summary

- Add new article explaining drift ratio concepts
- Include interactive examples with MathJax
- Add to Articles navigation

## Changes

- `articles/drift-ratio-analysis.qmd` - New article
- `_quarto.yml` - Updated navigation
- `_site/` - Generated HTML

## Testing

- [ ] `quarto preview` shows article correctly
- [ ] Math equations render properly
- [ ] Navigation links work
- [ ] Mobile responsive

Fixes #123
```

### Example: Bug Fix PR

**Title:** `fix(navigation): correct broken sidebar links`

**Description:**

```markdown
## Summary

Fix broken links in the right sidebar that were pointing to old URLs.

## Root Cause

Links were using relative paths that broke after restructuring.

## Solution

Updated to use absolute paths from site root.

## Testing

- Verified all sidebar links in Chrome, Firefox, Safari
- Checked mobile navigation

Fixes #456
```

### Example: Tool Enhancement PR

**Title:** `feat(tools): add batch processing to latex_to_qmd`

**Description:**

````markdown
## Summary

Add ability to process multiple LaTeX files in one command.

## Changes

- Add `--batch` flag for directory processing
- Add progress reporting
- Add summary statistics

## Usage

```bash
python latex_to_qmd.py --batch articles/latex/
```
````

## Testing

- Added tests in `tests/test_latex_to_qmd.py`
- Tested with 50+ files

Relates to #789

````

## Code of Conduct

### Be Respectful

- Use welcoming and inclusive language
- Respect differing viewpoints
- Accept constructive criticism gracefully
- Focus on what's best for the community

### Be Professional

- No harassment, discrimination, or inappropriate content
- Keep discussions relevant and on-topic
- Assume good intentions

### Be Helpful

- Help beginners learn
- Share knowledge generously
- Give credit where it's due

## Questions?

If you have questions about contributing, feel free to:

- Open an issue with the "question" label
- Reach out via the repository discussions
- Check [AGENTS.md](AGENTS.md) for detailed coding standards
- Review existing PRs for examples

## Testing

### Running Tests

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_deployment_integrity.py

# Run with coverage
pytest --cov=. --cov-report=html

# Run with verbose output
pytest -v
````

### Writing Tests

- Place tests in `tests/` directory
- Name test files `test_*.py`
- Name test functions `test_*`
- Use descriptive docstrings
- Follow Arrange-Act-Assert pattern

**Example:**

```python
def test_convert_latex_equation():
    """Test LaTeX to QMD equation conversion."""
    # Arrange
    latex_input = r"\frac{a}{b}"

    # Act
    result = convert_latex(latex_input)

    # Assert
    assert result == expected_output
    assert result.is_valid()
```

See [tests/README.md](tests/README.md) for detailed testing documentation.

## License

By contributing, you agree that your contributions will be licensed under the same terms as the project.

---

Thank you for helping make AffineDrift better! Your contributions, big or small, are greatly appreciated.
