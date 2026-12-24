# AffineDrift Articles

This directory holds the Quarto (`.qmd`) sources of the site's articles, with
subdirectories for the multi-chapter works such as `The_Physics_of_Golf/` and
`The_Geometry_of_Motion/`. Some of the older articles were first converted from
LaTeX; all of them are now edited here as Quarto markdown.

## Files

- **`*.qmd`**: one article per file, for example `wrist-universal-joint.qmd`
  and `inverse-dynamics.qmd`
- **`_metadata.yml`**: shared configuration for all articles
- **`../_includes/`**: mechanics fragments shared between articles through
  Quarto's `include` shortcode; reuse these and do not copy prose between
  articles

## Editing Articles

Quarto uses Markdown with LaTeX equations:

```text
## Section Heading

Regular text with **bold** and _italic_.

Inline equation: $E = mc^2$

Display equation:

$$
F = ma
$$ {#eq-force}

Reference: See @eq-force
```

## Preview Changes

```bash
# Preview entire site with live reload
quarto preview

# Preview single article
quarto preview articles/wrist-universal-joint.qmd
```

## Build

```bash
# Build entire site
quarto render

# Build single article
quarto render articles/wrist-universal-joint.qmd
```

## Adding New Articles

1. Create a new `.qmd` file in this directory.
2. Add YAML front matter that satisfies
   [`article-front-matter-v1.schema.json`](../schemas/article-front-matter-v1.schema.json).
   The schema requires `title`, `status`, `audience-level`, `summary-plain`,
   `abstract`, `key-takeaways`, `date`, `date-modified`, `last-reviewed`,
   `canonical` and `evidence-rung`. Copy the complete template from
   [CONTRIBUTING.md](../CONTRIBUTING.md#quarto-markdown-qmd); a block with only
   a title, author and date fails validation.
3. Write the content in Markdown with LaTeX equations.
4. Add the article to the navigation in `_quarto.yml`, then render to preview.

## Converting From LaTeX

The converters import the `src` package, so run them as modules from the
repository root:

```bash
# Single file
python3 -m src.tools.latex_to_qmd path/to/file.tex articles/output.qmd

# Batch conversion, listing what would be converted without writing
python3 -m src.tools.convert_all_to_quarto --dry-run
```

The batch converter reads a fixed source list (`CONVERSIONS` in
`src/tools/convert_all_to_quarto.py`). That list names LaTeX files that are no
longer in the repository, so the batch run currently finds no source and exits
with an error. Use the single-file converter.

## Documentation

See [CONTRIBUTING.md](../CONTRIBUTING.md) for the full authoring walkthrough,
and the [writing style guide](../docs/development/writing-style-guide.md) and
[editorial style guide](../docs/development/editorial-style-guide.md) for the
prose standards.
