"""Git history and Quarto invocation for the e2e render-scope command."""

from __future__ import annotations

import argparse
import logging
import re
import subprocess
from collections.abc import Sequence
from pathlib import Path

from scripts.quarto_cache_key import cache_key_for_index, index_bytes_from_ls_tree
from scripts.quarto_render_scope import (
    MAX_INCREMENTAL_DOCUMENTS,
    MODE_FULL,
    FileChange,
    RenderCatalog,
    RenderScope,
    ScopeError,
    catalog_from_repo,
    plan_render_scope,
)

logger = logging.getLogger(__name__)
_GIT_TIMEOUT_SECONDS = 30
_TEXT_SUFFIXES = (".qmd", ".md")
_BINARY_SNIFF_BYTES = 8000
_LFS_POINTER_PREFIX = b"version https://git-lfs"
_REV_RE = re.compile(r"[A-Za-z0-9_./^{}~-]+\Z")
_SHA_RE = re.compile(r"[0-9a-f]{40}\Z")
_Runner = subprocess.CompletedProcess[bytes]


def execute(argv: Sequence[str] | None = None) -> int:
    """Run the plan or render subcommand."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            return _cmd_plan(args.repo_root, args.base_ref, args.documents_out, args.github_output)
        return _cmd_render(args.repo_root, args.documents)
    except ScopeError as exc:
        parser.exit(1, f"error: {exc}\n")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Scope the Quarto e2e render.")
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan")
    _add_root(plan)
    plan.add_argument("--base-ref", required=True)
    plan.add_argument("--documents-out", type=Path, required=True)
    plan.add_argument("--github-output", type=Path, required=True)
    render = commands.add_parser("render")
    _add_root(render)
    render.add_argument("--documents", type=Path, required=True)
    return parser


def _add_root(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repo-root", type=_directory, required=True)


def _cmd_plan(root: Path, base_ref: str, documents_out: Path, github_output: Path) -> int:
    catalog = catalog_from_repo(root)
    base_sha = _revision(root, base_ref)
    if base_sha is None:
        scope = RenderScope(MODE_FULL, ())
        base_key = ""
    else:
        base_key = _key_for_commit(root, base_sha)
        changes = _load_changes(root, base_sha, catalog)
        scope = plan_render_scope(changes, catalog, _sources(root, catalog.rendered))
    _write_plan(documents_out, github_output, scope, base_key)
    logger.info("Quarto render scope %s for %d documents", scope.mode, len(scope.documents))
    return 0


def _cmd_render(root: Path, documents_file: Path) -> int:
    documents = _document_list(root, documents_file)
    completed = subprocess.run(
        ["quarto", "render", *documents, "--to", "html", "--no-clean"],
        cwd=root,
        check=False,
    )
    return int(completed.returncode)


def _sources(root: Path, rendered: frozenset[str]) -> dict[str, str]:
    loaded: dict[str, str] = {}
    for relative in rendered:
        text = _read_text(root / relative)
        if text is not None:
            loaded[relative] = text
    return loaded


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise ScopeError(f"cannot read rendered source {path} as UTF-8") from exc


def _load_changes(root: Path, base_sha: str, catalog: RenderCatalog) -> tuple[FileChange, ...]:
    payload = _git_bytes(root, ["diff", "--name-status", "-z", base_sha, "HEAD"])
    records = _parse_status(payload)
    return tuple(_change_from_record(root, base_sha, record, catalog) for record in records)


def _change_from_record(
    root: Path,
    base_sha: str,
    record: tuple[str, str, str],
    catalog: RenderCatalog,
) -> FileChange:
    status, path, old_path = record
    needs_text = status == "M" and _touches_rendered(path, old_path, catalog)
    old_text = _blob_text(root, base_sha, old_path or path) if needs_text else None
    new_text = _blob_text(root, "HEAD", path) if needs_text else None
    if needs_text and old_text is not None and new_text is not None:
        binary = False
    else:
        binary = _change_is_binary(root, base_sha, status, path, old_path)
    return FileChange(path, status, old_path, old_text, new_text, binary)


def _change_is_binary(root: Path, base_sha: str, status: str, path: str, old_path: str) -> bool:
    if status == "D":
        sides: tuple[tuple[str, str], ...] = ((base_sha, old_path or path),)
    elif status == "M":
        sides = ((base_sha, path), ("HEAD", path))
    elif old_path:
        sides = ((base_sha, old_path), ("HEAD", path))
    else:
        sides = (("HEAD", path),)
    return any(_blob_is_binary(root, rev, side) for rev, side in sides if side)


def _blob_is_binary(root: Path, rev: str, path: str) -> bool:
    if ":" in path or path.startswith("-"):
        return True
    result = _git(root, ["show", f"{rev}:{path}"])
    if result.returncode != 0:
        return False
    payload = result.stdout
    if payload.startswith(_LFS_POINTER_PREFIX) or b"\0" in payload[:_BINARY_SNIFF_BYTES]:
        return True
    try:
        payload.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def _touches_rendered(path: str, old_path: str, catalog: RenderCatalog) -> bool:
    return path in catalog.rendered or bool(old_path and old_path in catalog.rendered)


def _parse_status(payload: bytes) -> tuple[tuple[str, str, str], ...]:
    records = payload.split(b"\0")
    if records and records[-1] == b"":
        records.pop()
    parsed: list[tuple[str, str, str]] = []
    index = 0
    while index < len(records):
        parsed.append(_next_status(records, index))
        status = records[index].decode("utf-8")
        index += 3 if status[:1] in {"R", "C"} else 2
    return tuple(parsed)


def _next_status(records: list[bytes], index: int) -> tuple[str, str, str]:
    status = records[index].decode("utf-8")
    if status[:1] in {"R", "C"}:
        old_path = records[index + 1].decode("utf-8").replace("\\", "/")
        path = records[index + 2].decode("utf-8").replace("\\", "/")
        return status[:1], path, old_path
    path = records[index + 1].decode("utf-8").replace("\\", "/")
    return status[:1], path, ""


def _blob_text(root: Path, rev: str, path: str) -> str | None:
    if not path.endswith(_TEXT_SUFFIXES) or ":" in path or path.startswith("-"):
        return None
    result = _git(root, ["show", f"{rev}:{path}"])
    if result.returncode != 0:
        return None
    try:
        return result.stdout.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _key_for_commit(root: Path, sha: str) -> str:
    payload = _git_bytes(root, ["ls-tree", "-r", "-z", sha])
    return cache_key_for_index(index_bytes_from_ls_tree(payload))


def _revision(root: Path, rev: str) -> str | None:
    if not rev or rev.startswith("-") or ".." in rev or not _REV_RE.fullmatch(rev):
        raise ScopeError("base revision is not a safe Git revision")
    result = _git(root, ["rev-parse", "--verify", f"{rev}^{{commit}}"])
    if result.returncode != 0:
        return None
    sha = result.stdout.decode().strip()
    if not _SHA_RE.fullmatch(sha):
        return None
    return sha


def _git_bytes(root: Path, args: Sequence[str]) -> bytes:
    result = _git(root, args)
    if result.returncode != 0:
        raise ScopeError("could not read the Git history for the render scope")
    return result.stdout


def _git(root: Path, args: Sequence[str]) -> _Runner:
    if not args or not re.fullmatch(r"[a-z-]+", args[0]):
        raise ScopeError("render scope may only invoke git")
    return subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        check=False,
        timeout=_GIT_TIMEOUT_SECONDS,
    )


def _document_list(root: Path, listing: Path) -> tuple[str, ...]:
    if not listing.is_file():
        raise ScopeError("document list is missing")
    documents = tuple(
        line.strip() for line in listing.read_text(encoding="utf-8").splitlines() if line.strip()
    )
    if not documents or len(documents) > MAX_INCREMENTAL_DOCUMENTS:
        raise ScopeError("incremental render document list is empty or too long")
    for document in documents:
        _require_inside(root, document)
    return documents


def _require_inside(root: Path, document: str) -> None:
    if document.startswith(("/", "\\")) or ".." in Path(document).parts:
        raise ScopeError("document escapes the repository")
    candidate = (root / document).resolve()
    if not candidate.is_file() or not candidate.is_relative_to(root.resolve()):
        raise ScopeError("document is not a file in the repository")


def _write_plan(
    documents_out: Path, github_output: Path, scope: RenderScope, base_key: str
) -> None:
    body = "\n".join(scope.documents)
    documents_out.parent.mkdir(parents=True, exist_ok=True)
    documents_out.write_text(body + ("\n" if body else ""), encoding="utf-8")
    github_output.parent.mkdir(parents=True, exist_ok=True)
    with github_output.open("a", encoding="utf-8") as handle:
        handle.write(f"mode={scope.mode}\n")
        handle.write(f"base_key={base_key}\n")


def _directory(value: str) -> Path:
    path = Path(value).resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError("must name an existing repository directory")
    return path
