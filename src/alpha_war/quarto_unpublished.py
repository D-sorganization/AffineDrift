"""Quarto unpublished render and site-listing exclusion checks for Alpha War (#5370)."""

from __future__ import annotations

import ast
import posixpath
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import yaml

DEFAULT_V0_DRAFT_REL: Final[Path] = Path("research/alpha-war/draft/alpha-war-v0.md")
DEFAULT_V1_DRAFT_REL: Final[Path] = Path("research/alpha-war/draft/alpha-war-v1.md")

_FRONTMATTER_RE: Final[re.Pattern[str]] = re.compile(
    r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL
)
_GLOB_META_CHARS: Final[frozenset[str]] = frozenset("*?[]{}(")
_UNSUPPORTED_GLOB_CHARS: Final[frozenset[str]] = frozenset("{}[]()\\")
_DISPLAY_MATH_RE: Final[re.Pattern[str]] = re.compile(r"\$\$.+?\$\$", re.DOTALL)
_CALLOUT_RE: Final[re.Pattern[str]] = re.compile(r"^:::\s*\{\.callout-[a-z]+\}", re.MULTILINE)
_TABLE_RE: Final[re.Pattern[str]] = re.compile(r"^\|.+\|\n\|[\s:-]+\|", re.MULTILINE)
_BIB_ENTRY_RE: Final[re.Pattern[str]] = re.compile(r"^@\w+\{([^,\s]+),", re.MULTILINE)
_WINDOWS_DRIVE_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z]:")
_SITEMAP_DIRS_NAME: Final[str] = "SITEMAP_CONTENT_DIRS"
_MUTATING_LIST_METHODS: Final[frozenset[str]] = frozenset(
    {"append", "extend", "insert", "remove", "pop", "clear", "sort", "reverse"}
)


@dataclass(frozen=True)
class UnpublishedRenderReport:
    """Result of verifying unpublished Quarto render and site-listing guardrails."""

    site_render_excluded: bool
    sitemap_excluded: bool
    frontmatter_unpublished: bool
    has_display_math: bool
    has_callout: bool
    has_markdown_table: bool
    bib_entry_count: int


def extract_quarto_render_patterns(quarto_yml: Path) -> list[str]:
    """Return the ``project.render`` entries of ``_quarto.yml``, ``!`` negations included."""
    if not isinstance(quarto_yml, Path):
        raise TypeError(f"quarto_yml must be a Path, got {type(quarto_yml).__name__}")
    if not quarto_yml.is_file():
        raise FileNotFoundError(f"missing _quarto.yml: {quarto_yml}")
    try:
        data = yaml.safe_load(quarto_yml.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"_quarto.yml is not valid YAML: {exc}") from exc
    project = data.get("project") if isinstance(data, dict) else None
    render = project.get("render") if isinstance(project, dict) else None
    if not isinstance(render, list) or not all(isinstance(item, str) for item in render):
        raise ValueError("_quarto.yml missing project.render list of strings")
    return list(render)


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Translate a Quarto render glob to a regex anchored at the project root."""
    if any(ch in _UNSUPPORTED_GLOB_CHARS for ch in pattern):
        raise ValueError(f"unsupported glob syntax in pattern: {pattern!r}")
    out: list[str] = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def _normalize_quarto_glob(pattern: str, *, is_exclude: bool) -> str:
    """Normalize a Quarto render glob using ``resolveGlobs`` auto-mode semantics."""
    if not isinstance(pattern, str):
        raise TypeError(f"pattern must be a str, got {type(pattern).__name__}")
    if "//" in pattern:
        raise ValueError(f"repeated path separator in pattern: {pattern!r}")
    cleaned = re.sub(r"^\./+", "", pattern)
    anchored = cleaned.startswith("/")
    if anchored:
        cleaned = cleaned[1:]
    cleaned = cleaned.rstrip("/")
    if any(ch in _UNSUPPORTED_GLOB_CHARS for ch in cleaned):
        raise ValueError(f"unsupported glob syntax in pattern: {pattern!r}")
    if not is_exclude and cleaned in ("", "."):
        # The project root is an ancestor of every file, so an include naming it
        # renders everything, drafts included.
        return "**"
    is_glob = any(ch in _GLOB_META_CHARS for ch in cleaned)
    if not anchored and (is_exclude or is_glob) and not cleaned.startswith("**/"):
        cleaned = f"**/{cleaned}" if cleaned else "**"
    return cleaned


def quarto_glob_matches(pattern: str, rel_path: str, *, is_exclude: bool = False) -> bool:
    """Return True when ``pattern`` would select ``rel_path`` (or a directory above it).

    Mirrors Quarto's ``resolveGlobs(..., { mode: "auto" })``: includes with glob
    metacharacters and all excludes are smart-globbed (prefixed with ``**/`` unless
    anchored with a leading ``/``); literal includes remain root-anchored. A pattern
    naming an ancestor directory counts as a match.
    """
    if not isinstance(rel_path, str):
        raise TypeError(f"rel_path must be a str, got {type(rel_path).__name__}")
    normalized = _normalize_quarto_glob(pattern, is_exclude=is_exclude)
    regex = _glob_to_regex(normalized)
    parts = rel_path.split("/")
    candidates = ["/".join(parts[: n + 1]) for n in range(len(parts))]
    return any(regex.match(candidate) for candidate in candidates)


def render_includes(patterns: list[str], rel_path: str) -> bool:
    """Return True when the render list selects ``rel_path`` and no ``!`` pattern removes it."""
    if not isinstance(patterns, list) or not all(isinstance(p, str) for p in patterns):
        raise TypeError(
            f"patterns must be a list of str, got {type(patterns).__name__} ({patterns!r})"
        )
    includes = [p for p in patterns if not p.startswith("!")]
    excludes = [p[1:] for p in patterns if p.startswith("!")]
    if not any(quarto_glob_matches(p, rel_path, is_exclude=False) for p in includes):
        return False
    return not any(quarto_glob_matches(p, rel_path, is_exclude=True) for p in excludes)


def _is_sitemap_dirs_name(node: ast.expr) -> bool:
    """Return True when ``node`` is a reference to ``SITEMAP_CONTENT_DIRS``."""
    return isinstance(node, ast.Name) and node.id == _SITEMAP_DIRS_NAME


def _is_mutating_method(attr: str) -> bool:
    """Return True for list-mutating method names, including any dunder such as ``__iadd__``."""
    return attr in _MUTATING_LIST_METHODS or (attr.startswith("__") and attr.endswith("__"))


def _rebinds_sitemap_dirs(node: ast.AST, names: frozenset[str]) -> bool:
    """Return True when ``node`` binds, deletes, or mutates a name in ``names``.

    ``names`` holds ``SITEMAP_CONTENT_DIRS`` plus every alias bound to the same
    list object, so a mutation through an alias fails closed exactly like a
    direct one. Covers every way Python can bind a name: ``Store``/``Del`` names
    (assignment, tuple, walrus, ``for``, ``with``, comprehension targets,
    ``del``), subscript and attribute stores, ``global``/``nonlocal``, import
    aliases, ``def``/``class`` names, ``except ... as`` and ``match`` captures,
    plus mutating method calls.
    """
    if isinstance(node, ast.Name):
        return node.id in names and not isinstance(node.ctx, ast.Load)
    if isinstance(node, (ast.Subscript, ast.Attribute)):
        return (
            not isinstance(node.ctx, ast.Load)
            and isinstance(node.value, ast.Name)
            and node.value.id in names
        )
    if isinstance(node, (ast.Global, ast.Nonlocal)):
        return any(name in node.names for name in names)
    if isinstance(node, ast.alias):
        return (node.asname or node.name.partition(".")[0]) in names
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return node.name in names
    if isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
        return node.name in names
    if isinstance(node, ast.MatchMapping):
        return node.rest in names
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        return (
            isinstance(node.func.value, ast.Name)
            and node.func.value.id in names
            and _is_mutating_method(node.func.attr)
        )
    return False


def _destructured_bindings(target: ast.expr, value: ast.expr) -> list[tuple[ast.AST, ast.expr]]:
    """Pair each name in ``target`` with the display element assigned to it.

    ``_d, = (SITEMAP_CONTENT_DIRS,)`` and ``_a, _d = 0, SITEMAP_CONTENT_DIRS`` bind the
    constant's list object to ``_d``; pairing catches both. A tuple target filled
    from the bare constant unpacks its entries instead, so it yields nothing.
    """
    if isinstance(target, ast.Starred):
        return []
    if isinstance(target, (ast.Tuple, ast.List)):
        if not isinstance(value, (ast.Tuple, ast.List)):
            return []
        return [
            pair
            for item, element in zip(target.elts, value.elts, strict=False)
            for pair in _destructured_bindings(item, element)
        ]
    return [(target, value)]


def _iterated_element_bindings(
    target: ast.AST, iterable: ast.expr
) -> list[tuple[ast.AST, ast.expr]]:
    """Pair a loop or comprehension target with each element of a display it walks.

    ``for _d in [SITEMAP_CONTENT_DIRS]:`` binds the list object to ``_d``, while
    ``for entry in SITEMAP_CONTENT_DIRS:`` only yields its strings, so the latter
    contributes no alias.
    """
    if not isinstance(iterable, (ast.Tuple, ast.List, ast.Set)):
        return []
    return [(target, element) for element in iterable.elts if not isinstance(element, ast.Starred)]


def _alias_candidate_bindings(tree: ast.Module) -> list[tuple[ast.AST, ast.expr]]:
    """Return ``(target, value)`` for each binding that could alias the constant.

    Plain-name assignment targets (including chained ``a = b = value``), annotated
    assignments, walrus targets, and default arguments of functions and lambdas can
    each bind another name to the very same list object. Destructuring targets and
    loop or comprehension targets over a display are paired elementwise, because
    unpacking a display hands over the element object itself rather than a copy.
    """
    bindings: list[tuple[ast.AST, ast.expr]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            bindings.extend(
                pair
                for target in node.targets
                for pair in _destructured_bindings(target, node.value)
            )
        elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value is not None:
            bindings.extend(_destructured_bindings(node.target, node.value))
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            bindings.extend(_iterated_element_bindings(node.target, node.iter))
        elif isinstance(node, ast.comprehension):
            bindings.extend(_iterated_element_bindings(node.target, node.iter))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            args = node.args
            positional = args.posonlyargs + args.args
            first_defaulted = len(positional) - len(args.defaults)
            bindings.extend(zip(positional[first_defaulted:], args.defaults, strict=False))
            bindings.extend(
                (arg, default)
                for arg, default in zip(args.kwonlyargs, args.kw_defaults, strict=True)
                if default is not None
            )
    return bindings


def _sitemap_dirs_aliases(tree: ast.Module) -> tuple[frozenset[str], frozenset[ast.AST]]:
    """Return the names bound to the constant's list object and their binding targets.

    Contract: an alias shares the list object, so any later rebind or mutation
    through it changes what the script scans; the binding itself mutates nothing
    and stays permitted, while the alias then fails closed like the constant.
    Aliases of aliases are followed to a fixpoint. The constant's own name is never
    whitelisted as an alias target, so a destructured rebinding still fails.
    """
    known: set[str] = {_SITEMAP_DIRS_NAME}
    creation_targets: set[ast.AST] = set()
    bindings = _alias_candidate_bindings(tree)
    changed = True
    while changed:
        changed = False
        for target, value in bindings:
            if not (isinstance(value, ast.Name) and value.id in known):
                continue
            if isinstance(target, ast.arg):
                if target.arg not in known:
                    known.add(target.arg)
                    changed = True
            elif isinstance(target, ast.Name):
                if target.id == _SITEMAP_DIRS_NAME:
                    continue
                if target.id not in known:
                    known.add(target.id)
                    changed = True
                creation_targets.add(target)
    return frozenset(known), frozenset(creation_targets)


def _top_level_binding(node: ast.stmt) -> tuple[ast.Name, ast.expr] | None:
    """Return ``(target, value)`` for a plain top-level ``SITEMAP_CONTENT_DIRS = value``."""
    if isinstance(node, ast.Assign) and len(node.targets) == 1:
        target: ast.expr = node.targets[0]
        value: ast.expr | None = node.value
    elif isinstance(node, ast.AnnAssign):
        target, value = node.target, node.value
    else:
        return None
    if value is not None and isinstance(target, ast.Name) and _is_sitemap_dirs_name(target):
        return target, value
    return None


def _reject_container_escapes(tree: ast.Module, names: frozenset[str]) -> None:
    """Reject a container literal that holds the list object itself.

    ``[_d for _d in [SITEMAP_CONTENT_DIRS]][0].append("research")`` mutates the
    constant without ever naming it in a store, so no binding check sees it. A
    spread copy (``[*SITEMAP_CONTENT_DIRS]``) is fine because it builds a new list.
    """
    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Name) and node.id in names and isinstance(node.ctx, ast.Load)):
            continue
        owner = parents.get(node)
        escapes = isinstance(owner, (ast.List, ast.Tuple, ast.Set)) or (
            isinstance(owner, ast.Dict) and node in owner.values
        )
        if escapes:
            line = getattr(node, "lineno", "?")
            raise ValueError(
                f"{_SITEMAP_DIRS_NAME} must not be placed in a container literal; spread or "
                f"copy it instead (generate_sitemap.py line {line})"
            )


def _sitemap_dirs_binding_value(tree: ast.Module) -> ast.expr:
    """Return the value of the single binding of ``SITEMAP_CONTENT_DIRS``.

    The whole tree is walked, so a rebinding nested in ``if``/``try``/a function, a
    subscript or slice store, a tuple, walrus, ``for`` or ``with`` target, a
    ``global`` assignment, an import alias, ``del``, a mutating call (``append``,
    ``__iadd__``, ...), or a rebind or mutation through any alias of the list is an
    error. The permitted bindings are the one top-level
    ``SITEMAP_CONTENT_DIRS = value`` with a bare-name target and the plain-name
    aliases that merely reference that same object without touching it.
    """
    bindings = [b for b in map(_top_level_binding, tree.body) if b is not None]
    if len(bindings) != 1:
        raise ValueError(
            f"generate_sitemap.py must bind {_SITEMAP_DIRS_NAME} exactly once at top level, "
            f"found {len(bindings)}"
        )
    allowed_target, value = bindings[0]
    names, alias_targets = _sitemap_dirs_aliases(tree)
    permitted = {allowed_target, *alias_targets}
    for node in ast.walk(tree):
        if node not in permitted and _rebinds_sitemap_dirs(node, names):
            line = getattr(node, "lineno", "?")
            raise ValueError(
                f"{_SITEMAP_DIRS_NAME} must not be rebound, deleted, or mutated "
                f"(generate_sitemap.py line {line})"
            )
    _reject_container_escapes(tree, names)
    return value


def extract_sitemap_content_dirs(sitemap_script: Path) -> list[str]:
    """Return the single ``SITEMAP_CONTENT_DIRS`` literal assigned in ``generate_sitemap.py``.

    Fails closed: a second binding, an augmented assignment, or a mutating method
    call could change the directories the script actually scans.
    """
    if not isinstance(sitemap_script, Path):
        raise TypeError(f"sitemap_script must be a Path, got {type(sitemap_script).__name__}")
    if not sitemap_script.is_file():
        raise FileNotFoundError(f"missing sitemap script: {sitemap_script}")
    try:
        tree = ast.parse(sitemap_script.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        raise ValueError(f"generate_sitemap.py is not valid Python: {exc}") from exc

    dirs = ast.literal_eval(_sitemap_dirs_binding_value(tree))
    if isinstance(dirs, (list, tuple)) and all(isinstance(d, str) for d in dirs):
        return list(dirs)
    raise ValueError(f"{_SITEMAP_DIRS_NAME} must be a list of strings")


def parse_frontmatter_flags(text: str) -> dict[str, Any]:
    """Parse the YAML frontmatter block at the top of ``text`` into a mapping."""
    match = _FRONTMATTER_RE.match(text)
    if match is None:
        raise ValueError("missing YAML frontmatter block")
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        raise ValueError(f"frontmatter is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("frontmatter must be a YAML mapping")
    return data


def _flag_is(actual: object, wanted: bool) -> bool:
    """Accept a YAML boolean or its quoted ``"true"``/``"false"`` spelling."""
    return actual is wanted or actual == str(wanted).lower()


def validate_unpublished_frontmatter(text: str) -> dict[str, Any]:
    """Verify ``draft: true``, ``listing: false``, and ``status: do-not-publish``."""
    flags = parse_frontmatter_flags(text)
    for key, wanted in (("draft", True), ("listing", False)):
        if not _flag_is(flags.get(key), wanted):
            raise ValueError(
                f"frontmatter {key!r} must be {str(wanted).lower()!r}, got {flags.get(key)!r}"
            )
    if flags.get("status") != "do-not-publish":
        raise ValueError(
            f"frontmatter 'status' must be 'do-not-publish', got {flags.get('status')!r}"
        )
    return flags


def _sitemap_dir_exposes_research(entry: str) -> bool:
    """Return True when a ``SITEMAP_CONTENT_DIRS`` entry reaches ``research/``.

    ``collect_qmd_files`` scans the literal ``"."`` non-recursively and every other
    entry with ``Path(entry).rglob("*.qmd")``, so an absolute path, a parent
    directory, or anything that normalises to the root while not being that literal
    scans beyond the repository. Backslashes separate paths on the fleet's Windows
    runners, so they are normalised before the check.
    """
    path = entry.replace("\\", "/")
    if posixpath.isabs(path) or _WINDOWS_DRIVE_RE.match(path):
        return True
    normalized = posixpath.normpath(path)
    if entry != "." and normalized == ".":
        return True
    if normalized == ".." or normalized.startswith("../"):
        return True
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    first = parts[0].casefold() if parts else ""
    return first == "research" or "alpha-war" in normalized.casefold()


def check_unpublished_render_contract(
    *,
    repo_root: Path,
    sample_markdown: str | None = None,
) -> UnpublishedRenderReport:
    """Verify site exclusion, sitemap exclusion, bibliography, and draft render tokens."""
    if not isinstance(repo_root, Path):
        raise TypeError(f"repo_root must be a Path, got {type(repo_root).__name__}")
    if sample_markdown is not None and not isinstance(sample_markdown, str):
        raise TypeError(
            f"sample_markdown must be a str or None, got {type(sample_markdown).__name__}"
        )

    quarto_yml = repo_root / "_quarto.yml"
    patterns = extract_quarto_render_patterns(quarto_yml)
    site_render_excluded = not any(
        render_includes(patterns, rel.as_posix())
        for rel in (DEFAULT_V0_DRAFT_REL, DEFAULT_V1_DRAFT_REL)
    )

    sitemap_py = repo_root / "scripts" / "generate_sitemap.py"
    dirs = extract_sitemap_content_dirs(sitemap_py)
    sitemap_excluded = not any(_sitemap_dir_exposes_research(d) for d in dirs)

    bib_path = repo_root / "research" / "alpha-war" / "references.bib"
    if not bib_path.is_file():
        raise FileNotFoundError(f"missing bibliography: {bib_path}")
    bib_keys = _BIB_ENTRY_RE.findall(bib_path.read_text(encoding="utf-8"))

    target_text = sample_markdown
    if target_text is None:
        for rel in (DEFAULT_V1_DRAFT_REL, DEFAULT_V0_DRAFT_REL):
            candidate = repo_root / rel
            if candidate.is_file():
                target_text = candidate.read_text(encoding="utf-8")
                break
    if target_text is None:
        raise ValueError("no draft markdown provided or found on disk")

    validate_unpublished_frontmatter(target_text)
    return UnpublishedRenderReport(
        site_render_excluded=site_render_excluded,
        sitemap_excluded=sitemap_excluded,
        frontmatter_unpublished=True,
        has_display_math=_DISPLAY_MATH_RE.search(target_text) is not None,
        has_callout=_CALLOUT_RE.search(target_text) is not None,
        has_markdown_table=_TABLE_RE.search(target_text) is not None,
        bib_entry_count=len(bib_keys),
    )
