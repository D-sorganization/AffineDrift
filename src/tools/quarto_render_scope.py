"""Read Quarto render scope and sitemap directories without regex or string splitting.

Shared by the "stays unpublished" contract tests so each one asks the same question the
same way: would ``_quarto.yml`` render this path, and would the sitemap list its directory.
The sitemap answer is an oracle: a script whose whole body is one literal binding is
decided statically, and anything else is executed in an isolated interpreter (#6211).
The oracle holds for honest scripts; code that deliberately forges its answer shares the
interpreter and is out of scope.
"""

from __future__ import annotations

import ast
import json
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

#: Glob syntax this matcher does not implement (brace, bracket, extglob, escape). Quarto
#: expands them, so a pattern using one is refused instead of silently missing a page.
_UNSUPPORTED_GLOB_CHARS = frozenset("{}[]()\\")
#: Characters that make Quarto's auto mode treat an entry as a glob (``**/`` prefixed).
_GLOB_CHARS = frozenset("*?")
#: Entries that name the project root, so they render every page.
_ROOT_PATTERNS = frozenset({".", "./", "/"})


def render_patterns(quarto_yml: Path) -> list[str]:
    """Return the ``project.render`` entries of ``quarto_yml``, ``!`` negations included.

    Raises:
        FileNotFoundError: ``quarto_yml`` does not exist.
        TypeError: ``quarto_yml`` is not a ``Path``.
        ValueError: the file is not valid YAML or has no ``project.render`` list of strings.
    """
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


def _require_rel_path(rel_path: object) -> str:
    """Return ``rel_path`` when it is a non-empty str; raise otherwise."""
    if not isinstance(rel_path, str):
        raise TypeError(f"rel_path must be a str, got {type(rel_path).__name__}")
    if not rel_path:
        raise ValueError("rel_path must be a non-empty relative path")
    return rel_path


def _full_glob(pattern: str, *, smart: bool) -> str | None:
    """Return ``pattern`` as a root-relative glob the way Quarto's ``toFullGlob`` does.

    ``None`` means the pattern names the project root (``.``, ``./``, ``/``) and selects
    everything. A leading ``/`` anchors at the root; otherwise a smart pattern (every
    exclude, and an include containing glob characters in Quarto's ``auto`` mode) is
    prefixed with ``**/`` so it matches at any depth. A literal include stays anchored.

    Raises:
        TypeError: ``pattern`` is not a str.
        ValueError: ``pattern`` is empty, has a doubled separator or uses glob syntax this
            matcher does not implement.
    """
    if not isinstance(pattern, str):
        raise TypeError(f"render patterns must be str, got {type(pattern).__name__}")
    if pattern in _ROOT_PATTERNS:
        return None
    if not pattern or "//" in pattern or _UNSUPPORTED_GLOB_CHARS.intersection(pattern):
        raise ValueError(f"unsupported Quarto render glob {pattern!r}")
    body = pattern.removeprefix("./").rstrip("/")
    if body.startswith("/"):
        return body[1:]
    if smart or _GLOB_CHARS.intersection(body):
        return f"**/{body}"
    return body


def _matches(full_glob: str | None, rel_path: str) -> bool:
    """Return True when ``full_glob`` selects ``rel_path`` or a directory above it."""
    if full_glob is None:
        return True
    regex = _glob_to_regex(full_glob)
    parts = rel_path.split("/")
    return any(regex.match("/".join(parts[: n + 1])) for n in range(len(parts)))


def quarto_glob_matches(pattern: str, rel_path: str) -> bool:
    """Return True when the include ``pattern`` selects ``rel_path`` or a directory above it.

    Mirrors Quarto's ``auto`` mode: a glob not starting with ``/`` matches at any depth, a
    literal path is anchored at the project root, and ``.``/``./``/``/`` select every page.
    ``*`` stays inside one path segment and ``**`` crosses directories. A pattern naming an
    ancestor directory counts as a match, so the check errs toward reporting "rendered".
    Unsupported glob syntax raises ``ValueError`` rather than reporting a miss.
    """
    return _matches(_full_glob(pattern, smart=False), _require_rel_path(rel_path))


def render_includes(patterns: list[str], rel_path: str) -> bool:
    """Return True when the render list selects ``rel_path`` and no ``!`` pattern removes it.

    Includes follow Quarto's ``auto`` mode and excludes are always smart (``**/``
    prefixed unless they start with ``/``), as in Quarto's ``resolvePathGlobs``.

    Raises:
        TypeError: ``patterns`` is not a list of str, or ``rel_path`` is not a str.
        ValueError: ``rel_path`` is empty or a pattern uses unsupported glob syntax.
    """
    if not isinstance(patterns, list):
        raise TypeError(f"patterns must be a list of str, got {type(patterns).__name__}")
    if not all(isinstance(p, str) for p in patterns):
        raise TypeError(f"patterns must be a list of str, got {patterns!r}")
    path = _require_rel_path(rel_path)
    includes = [_full_glob(p, smart=False) for p in patterns if not p.startswith("!")]
    excludes = [_full_glob(p[1:], smart=True) for p in patterns if p.startswith("!")]
    if not any(_matches(glob, path) for glob in includes):
        return False
    return not any(_matches(glob, path) for glob in excludes)


#: Name of the constant the sitemap oracle answers with.
_SITEMAP_CONSTANT = "SITEMAP_CONTENT_DIRS"
_EXEC_TIMEOUT_SECONDS = 30
#: Repository root this module ships in: the default containment root (#6283).
_REPO_ROOT = Path(__file__).resolve().parents[2]
#: Parent variables the oracle child may inherit: enough to locate the interpreter and
#: its platform libraries, never secrets such as CI tokens (#6283).
_CHILD_ENV_ALLOWLIST = ("PATH", "SYSTEMROOT", "TEMP", "TMP")

#: Runs the scanned script in an interpreter that ignores PYTHONPATH and user site, then
#: reports the constant as the import left it. Static analysis cannot decide mutation
#: escapes (#6211), so the script itself is asked instead of approximated.
_EXEC_RUNNER = """
import json, runpy, sys
from pathlib import Path

script = Path(sys.argv[1]).resolve()
sentinel = sys.argv.pop(2)
sys.path.insert(0, str(script.parent))
for ancestor in script.parents:
    if (ancestor / "pyproject.toml").is_file():
        sys.path.insert(0, str(ancestor))
        break

try:
    namespace = runpy.run_path(str(script), run_name="<sitemap_oracle>")
except BaseException as exc:
    answer = {"ok": False, "reason": f"import raised {type(exc).__name__}: {exc}"}
else:
    value = namespace.get("SITEMAP_CONTENT_DIRS")
    if value is None:
        answer = {"ok": False, "reason": "SITEMAP_CONTENT_DIRS is never bound at import time"}
    elif isinstance(value, (list, tuple)) and all(isinstance(item, str) for item in value):
        answer = {"ok": True, "dirs": list(value)}
    else:
        answer = {"ok": False, "reason": "SITEMAP_CONTENT_DIRS must be a list of strings"}
sys.stdout.write(sentinel + json.dumps(answer) + "\\n")
"""


def _sole_literal_dirs(source: str) -> list[str] | None:
    """Return the dirs when ``source`` is exactly one literal binding, else ``None``.

    Only a body whose single statement binds the constant to a literal of strings is
    decided statically: any other statement could mutate that same list at import time.
    """
    try:
        body = ast.parse(source).body
    except SyntaxError:
        return None
    if len(body) != 1:
        return None
    statement = body[0]
    if isinstance(statement, ast.Assign):
        targets, value = statement.targets, statement.value
    elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
        targets, value = [statement.target], statement.value
    else:
        return None
    if len(targets) != 1 or not isinstance(targets[0], ast.Name):
        return None
    if targets[0].id != _SITEMAP_CONSTANT or not isinstance(value, (ast.List, ast.Tuple)):
        return None
    dirs: list[str] = []
    for element in value.elts:
        if not isinstance(element, ast.Constant) or not isinstance(element.value, str):
            return None
        dirs.append(element.value)
    return dirs


def _answer_from_stdout(stdout: str, nonce: str, sitemap_script: Path) -> dict[str, Any]:
    """Return the JSON object on the single answer line carrying this call's ``nonce``.

    Exactly one line may carry the nonce and it must be the last non-empty line: a second
    line, or any output after it, is ambiguity and is refused rather than ranked. This
    catches stray, stale and late (``atexit``) output, not a script that forges the line
    and exits before the runner answers -- that shares the interpreter and is out of
    scope (#6211).

    Raises:
        ValueError: no nonce line, more than one, output after it, or not a JSON object.
    """
    lines = [line for line in stdout.splitlines() if line.strip()]
    matching = [line for line in lines if line.startswith(nonce)]
    if len(matching) != 1 or lines[-1] != matching[0]:
        raise ValueError(
            f"sitemap oracle got no single trailing answer from {sitemap_script} "
            f"({len(matching)} nonce line(s))"
        )
    try:
        payload = json.loads(matching[0][len(nonce) :])
    except json.JSONDecodeError as exc:
        raise ValueError(f"sitemap oracle answer is not JSON: {matching[0][:80]!r}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"sitemap oracle answer is not a JSON object: {payload!r}")
    return payload


def _child_env() -> dict[str, str]:
    """Return only the allowlisted parent variables the oracle child may inherit."""
    return {name: os.environ[name] for name in _CHILD_ENV_ALLOWLIST if name in os.environ}


def _resolve_contained(sitemap_script: Path, root: Path | None) -> tuple[Path, Path]:
    """Return ``(resolved_script, resolved_root)`` or refuse a script outside root.

    Resolution follows symlinks on both sides, so a link inside the root that points
    out of it is refused. Checked before any read or execution (#6283).

    Raises:
        TypeError: ``root`` is neither a ``Path`` nor ``None``.
        ValueError: the resolved script does not lie under the resolved root.
    """
    if root is None:
        resolved_root = _REPO_ROOT
    elif not isinstance(root, Path):
        raise TypeError(f"root must be a Path, got {type(root).__name__}")
    else:
        resolved_root = root.resolve()
    resolved_script = sitemap_script.resolve()
    try:
        resolved_script.relative_to(resolved_root)
    except ValueError:
        raise ValueError(
            f"sitemap script {sitemap_script} is outside root {resolved_root}"
        ) from None
    return resolved_script, resolved_root


def _sitemap_dirs_by_exec(sitemap_script: Path, root: Path) -> list[str]:
    """Run ``sitemap_script`` in an isolated interpreter and report the live constant.

    A per-call nonce prefixes the answer line so stray or stale output cannot be mistaken
    for it, and a non-zero exit is refused. The scanned script shares this interpreter, so
    a hostile script can still forge the line; #6211 rates that non-blocking and this guard
    promises the honest-script contract only.

    Raises:
        ValueError: the oracle cannot run or import the script, exits non-zero, answers
            without exactly one trailing nonce line, or reports a constant that is not a
            list of strings. Every gap fails closed.
    """
    nonce = f"{secrets.token_hex(32)} "
    command = [
        sys.executable,
        "-I",
        "-c",
        _EXEC_RUNNER,
        str(sitemap_script),
        nonce,
    ]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=_EXEC_TIMEOUT_SECONDS,
            check=False,
            cwd=str(root),
            env=_child_env(),
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError(
            f"sitemap oracle timed out after {_EXEC_TIMEOUT_SECONDS}s for {sitemap_script}"
        ) from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"sitemap oracle could not run {sitemap_script}: {exc}") from exc
    if result.returncode != 0:
        raise ValueError(
            f"sitemap oracle subprocess exited {result.returncode} for {sitemap_script}"
        )
    answer = _answer_from_stdout(result.stdout, nonce, sitemap_script)
    if answer.get("ok") is True:
        dirs = answer.get("dirs")
        if isinstance(dirs, list) and all(isinstance(d, str) for d in dirs):
            return list(dirs)
    raise ValueError(f"sitemap oracle refused {sitemap_script}: {answer.get('reason')}")


def sitemap_content_dirs(sitemap_script: Path, root: Path | None = None) -> list[str]:
    """Return the ``SITEMAP_CONTENT_DIRS`` the imported ``sitemap_script`` actually holds.

    A body of one literal binding is answered statically; every other script is executed
    in an isolated interpreter, so no accidental mutation, rebinding or aliasing escape can
    leave the answer stale against what the real import would produce. A deliberately
    adversarial script that forges the oracle's answer is out of scope (#6211): no
    in-process oracle can be made unforgeable against the code it runs.

    The resolved script must lie under the resolved ``root`` (default: the repository
    root), else ``ValueError`` before any read or execution (#6283). The oracle child
    gets an allowlisted environment and runs with ``cwd=root``.

    Raises:
        FileNotFoundError: ``sitemap_script`` does not exist.
        TypeError: ``sitemap_script`` or ``root`` is not a ``Path``.
        ValueError: the script is outside ``root``, the constant is missing, is not a
            list or tuple of strings, or the oracle cannot import the script.
    """
    if not isinstance(sitemap_script, Path):
        raise TypeError(f"sitemap_script must be a Path, got {type(sitemap_script).__name__}")
    resolved_script, resolved_root = _resolve_contained(sitemap_script, root)
    if not resolved_script.is_file():
        raise FileNotFoundError(f"missing sitemap script: {sitemap_script}")
    literal = _sole_literal_dirs(resolved_script.read_text(encoding="utf-8"))
    if literal is not None:
        return literal
    return _sitemap_dirs_by_exec(resolved_script, resolved_root)
