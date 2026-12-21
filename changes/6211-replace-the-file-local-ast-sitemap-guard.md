---
issue: 6211
summary: "Replace the file-local AST sitemap guard in src/tools/quarto_render_scope.sitemap_content_dirs with an exec oracle: single-literal bodies stay static, everything else runs in an isolated interpreter so all six mutation escapes (map-of-append, lambda arg, functools.reduce, instance attr, setattr, imported mutator) plus augassign/append/rebind/alias now report the import-time dirs and undecidable scripts fail closed; 18 new tests red at base, green at head."
---
