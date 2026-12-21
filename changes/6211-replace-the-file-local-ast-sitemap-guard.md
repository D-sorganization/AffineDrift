---
issue: 6211
summary: "Replace the file-local AST sitemap guard in src/tools/quarto_render_scope.sitemap_content_dirs with an exec oracle: single-literal bodies stay static, everything else runs in an isolated interpreter so all six mutation escapes (map-of-append, lambda arg, functools.reduce, instance attr, setattr, imported mutator) plus augassign/append/rebind/alias now report the import-time dirs and undecidable scripts fail closed; the oracle tags its answer line with a per-call random nonce (secrets.token_hex, popped from sys.argv before importing the script) and requires subprocess returncode == 0 so a forged sentinel or non-zero exit fails closed; 20 new tests."
---
