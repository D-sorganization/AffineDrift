"""Repository anchor verifier for the #5923 evidence ledger (follow-up #6209).

Pure stdlib, offline, ``python -O`` safe (zero ``assert``, zero ``print``). Resolves:

1. ``CitationSource`` ``bib_path`` / ``line_start`` / ``line_end`` against the real BibTeX file
   (e.g. ``references/affine-drift.bib``), confirming the complete entry for ``bib_key`` sits
   inside the declared line range.
2. ``simulation_refs`` (``@sec-...`` Quarto section labels and ``sim:...`` identifiers) against
   an immutable ``AnchorRegistry``.
3. ``chapter_anchor`` (including ``+``-joined compound anchors such as ``ch08+ch12``) and
   ``page_anchor`` against the registry's caller-supplied chapter-to-page mapping (not
   derived from the repository; an empty mapping fails closed).

Every unverified, missing, out-of-range, or path-escaping anchor fails closed with
``AnchorVerificationError`` (a ``LedgerContractError`` mapping to ``EXIT_CONTRACT_ERROR``).

Section labels are read from the raw ``.qmd`` source with a masking scan, not from rendered
output: ``{#sec-...}`` ids inside fenced code blocks, inline code spans, or HTML comments are
not anchors. Rendered-anchor verification is a named follow-up under #6209. The repository
tree is trusted by source audit, not by runtime verification; the loader only rechecks that
each ``_quarto.yml`` render-glob hit resolves inside that trusted root before reading it, and
refuses, through one shared relative-path check, any render glob or ``bib_path`` that is
absolute on either path flavour, plus any render glob whose shape ``Path.glob`` cannot honour,
instead of surfacing a raw pathlib error.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath
from types import MappingProxyType
from typing import Final

from src.tools.reference_audit import BIB_ENTRY_PATTERN
from src.tools.tgm_evidence_ledger_5923 import (
    EXIT_CONTRACT_ERROR,
    CitationSource,
    ClaimLedgerEntry,
    EvidenceLedger,
    LedgerContractError,
    LedgerTypeError,
    verify_evidence_ledger,
)

BIB_SUFFIX: Final[str] = ".bib"
QMD_SUFFIX: Final[str] = ".qmd"
QUARTO_CONFIG_NAME: Final[str] = "_quarto.yml"
SIM_PREFIX: Final[str] = "sim:"
SECTION_PREFIX: Final[str] = "@sec-"
CHAPTER_SPLIT: Final[str] = "+"
QMD_SECTION_PATTERN: Final[re.Pattern[str]] = re.compile(r"\{#(sec-[A-Za-z0-9_:.-]+)(?=[\s}])")
FENCE_OPEN_PATTERN: Final[re.Pattern[str]] = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


class AnchorVerificationError(LedgerContractError):
    """Declared bib, simulation, chapter, or page anchor failed repository verification."""


def _require_non_empty_text(value: object, name: str) -> str:
    """Return a non-empty NUL-free ``str`` or raise ``LedgerTypeError``."""
    if not isinstance(value, str) or not value or "\x00" in value:
        raise LedgerTypeError(f"{name} must be a non-empty NUL-free str")
    return value


def _freeze_text_set(values: object, name: str) -> frozenset[str]:
    """Copy a non-string ``Collection`` of strings into a ``frozenset``."""
    if isinstance(values, (str, bytes)) or not isinstance(values, Collection):
        raise LedgerTypeError(f"{name} must be a Collection of str")
    return frozenset(_require_non_empty_text(item, f"{name}[]") for item in values)


def _freeze_chapter_pages(raw: object) -> Mapping[str, frozenset[str]]:
    """Copy a chapter-to-pages mapping into a deeply frozen ``MappingProxyType``."""
    if not isinstance(raw, Mapping):
        raise LedgerTypeError("chapter_pages must be a Mapping")
    frozen = {
        _require_non_empty_text(chapter, "chapter_pages key"): _freeze_text_set(
            pages, f"chapter_pages[{chapter!r}]"
        )
        for chapter, pages in raw.items()
    }
    return MappingProxyType(frozen)


@dataclass(frozen=True)
class AnchorRegistry:
    """Immutable allow-list of verified repository anchors.

    Preconditions:
        ``repo_root`` is a ``Path``; ``section_labels`` and ``sim_ids`` are collections of
        non-empty NUL-free strings; ``chapter_pages`` maps chapter ids to page collections.
    Postconditions:
        All collections are defensively copied and frozen so later caller mutation cannot
        alter verification results.
    """

    repo_root: Path
    section_labels: frozenset[str] = frozenset()
    sim_ids: frozenset[str] = frozenset()
    chapter_pages: Mapping[str, frozenset[str]] = field(
        default_factory=lambda: MappingProxyType({})
    )

    def __post_init__(self) -> None:
        """Validate types and freeze private copies of all registry collections."""
        if not isinstance(self.repo_root, Path):
            raise LedgerTypeError("repo_root must be a Path")
        object.__setattr__(self, "repo_root", self.repo_root.resolve())
        object.__setattr__(
            self, "section_labels", _freeze_text_set(self.section_labels, "section_labels")
        )
        object.__setattr__(self, "sim_ids", _freeze_text_set(self.sim_ids, "sim_ids"))
        object.__setattr__(self, "chapter_pages", _freeze_chapter_pages(self.chapter_pages))


def _parse_quarto_render_globs(quarto_text: str) -> list[str]:
    """Extract ``project.render`` glob patterns from ``_quarto.yml`` without external deps."""
    globs: list[str] = []
    in_render = False
    render_indent = -1
    for line in quarto_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if in_render:
            if indent <= render_indent:
                break
            if stripped.startswith("-"):
                item = stripped[1:].strip().strip('"').strip("'")
                if item:
                    globs.append(item)
        elif stripped == "render:":
            in_render = True
            render_indent = indent
    return globs


def _require_relative_repo_path(raw_path: str, *, label: str) -> None:
    """Require one repository-relative path, shared by the render-glob and bib-path guards.

    Preconditions:
        ``label`` names the configuration site or field the path came from, for the message.
    Postconditions:
        Returns ``None`` only for a non-empty, NUL-free path that is relative on POSIX *and*
        on Windows, including a bare leading ``\\`` that ``PureWindowsPath.is_absolute``
        accepts; anything else raises ``AnchorVerificationError``.
    """
    if not isinstance(raw_path, str) or not raw_path.strip() or "\x00" in raw_path:
        raise AnchorVerificationError(f"{label} must be a non-empty NUL-free relative path")
    if (
        raw_path.startswith(("/", "\\"))
        or PurePosixPath(raw_path).is_absolute()
        or PureWindowsPath(raw_path).is_absolute()
    ):
        raise AnchorVerificationError(
            f"{label} {raw_path!r} must be relative to the repository root"
        )


def _require_relative_glob(raw_glob: str, pattern: str) -> None:
    """Require one render glob to be relative and shaped so ``Path.glob`` can parse it.

    Preconditions:
        ``raw_glob`` is the ``!``-stripped body of ``pattern`` from ``_quarto.yml``.
    Postconditions:
        Returns ``None`` only when ``_require_relative_repo_path`` accepts ``raw_glob`` and
        ``Path.glob`` parses it into selectors: a ``**`` run inside a component (``**x``) and a
        pattern whose last component is ``.`` raise ``AnchorVerificationError`` here instead of
        pathlib's ``ValueError``/``IndexError``/``AttributeError``.
    """
    _require_relative_repo_path(raw_glob, label="render glob")
    components = [component for component in raw_glob.split("/") if component]
    star_component = next(
        (component for component in components if "**" in component and component != "**"),
        None,
    )
    if star_component is not None:
        raise AnchorVerificationError(
            f"render glob {pattern!r} must spell a recursive wildcard as a whole "
            f"path component, not {star_component!r}"
        )
    if components and components[-1] == ".":
        raise AnchorVerificationError(
            f"render glob {pattern!r} must not end with a {'.'!r} path component"
        )


def _resolve_glob_hit(path: Path, repo_root: Path, pattern: str) -> Path:
    """Resolve one render-glob hit and require it to stay inside the trusted root.

    Preconditions:
        ``repo_root`` is an existing directory and ``pattern`` produced ``path``.
    Postconditions:
        Returns ``path.resolve()`` only when it is inside ``repo_root``; a symlink or
        parent-relative hit that escapes raises ``AnchorVerificationError`` (never warns).
    """
    resolved = path.resolve()
    if not resolved.is_relative_to(repo_root):
        raise AnchorVerificationError(
            f"render glob {pattern!r} matched {path} outside trusted root {repo_root}"
        )
    return resolved


def _blank(chars: list[str], start: int, end: int) -> None:
    """Replace ``chars[start:end]`` with spaces, preserving line breaks."""
    for index in range(start, end):
        if chars[index] not in "\r\n":
            chars[index] = " "


def _closing_backticks(line: str, start: int, run: int) -> int:
    """Return the index of the next backtick run of exactly ``run`` at/after ``start``."""
    index = start
    while index < len(line):
        if line[index] != "`":
            index += 1
            continue
        length = 1
        while index + length < len(line) and line[index + length] == "`":
            length += 1
        if length == run:
            return index
        index += length
    return -1


@dataclass
class _MaskState:
    """Cross-line masking state for the raw-text ``.qmd`` scan."""

    fence: tuple[str, int] | None = None
    code_run: int | None = None
    in_comment: bool = False


def _mask_span_at(masked: list[str], body: str, offset: int, index: int, state: _MaskState) -> int:
    """Mask one comment or code span starting at ``index``; return the next scan index."""
    absolute = offset + index
    if state.in_comment:
        close = body.find("-->", index)
        end = len(body) if close == -1 else close + 3
        _blank(masked, absolute, offset + end)
        state.in_comment = close == -1
        return end
    if state.code_run is not None:
        close = _closing_backticks(body, index, state.code_run)
        end = len(body) if close == -1 else close + state.code_run
        _blank(masked, absolute, offset + end)
        if close != -1:
            state.code_run = None
        return end
    if body.startswith("<!--", index):
        close = body.find("-->", index + 4)
        end = len(body) if close == -1 else close + 3
        _blank(masked, absolute, offset + end)
        state.in_comment = close == -1
        return end
    if body[index] == "`":
        run = 1
        while index + run < len(body) and body[index + run] == "`":
            run += 1
        close = _closing_backticks(body, index + run, run)
        if close == -1:
            state.code_run = run
            _blank(masked, absolute, offset + len(body))
            return len(body)
        _blank(masked, absolute, offset + close + run)
        return close + run
    return index + 1


def _mask_line(masked: list[str], body: str, offset: int, state: _MaskState) -> None:
    """Mask fenced blocks, comments, and code spans on one line, updating ``state``."""
    if state.fence is not None:
        _blank(masked, offset, offset + len(body))
        marker = body.strip()
        if len(marker) >= state.fence[1] and marker == state.fence[0] * len(marker):
            state.fence = None
        return
    opening = None if state.in_comment else FENCE_OPEN_PATTERN.match(body)
    if opening is not None:
        marker = opening.group(1)
        state.fence = (marker[0], len(marker))
        _blank(masked, offset, offset + len(body))
        return
    index = 0
    while index < len(body):
        index = _mask_span_at(masked, body, offset, index, state)


def _mask_quarto_markup(text: str) -> str:
    """Blank fenced code blocks, inline code spans, and HTML comments.

    Length-preserving masking scan, not a Markdown parser: masked characters become spaces
    (line breaks are kept), so ``QMD_SECTION_PATTERN`` cannot read a ``{#sec-...}`` id from a
    code fence, an inline code span, or an HTML comment. Fenced blocks, comments, and
    backtick spans are tracked across lines; an unclosed fence or span consumes the
    remaining text, matching how Quarto would stop rendering markup.

    Preconditions:
        ``text`` is a ``str``.
    Postconditions:
        ``len(result) == len(text)`` and only maskable spans differ from ``text``.
        Indented (four-space) code blocks and YAML frontmatter are not distinguished;
        rendered-anchor verification is the follow-up under #6209.
    """
    masked = list(text)
    state = _MaskState()
    offset = 0
    for line in text.splitlines(keepends=True):
        _mask_line(masked, line.rstrip("\r\n"), offset, state)
        offset += len(line)
    return "".join(masked)


def _collect_quarto_section_labels(repo_root: Path) -> frozenset[str]:
    """Scan Quarto render-target ``.qmd`` files and return ``@sec-...`` labels.

    Each render-glob hit is resolved and rechecked inside ``repo_root`` before it is read, and
    every glob is required to be relative and parseable by ``Path.glob`` before it is handed
    over; the tree is trusted by source audit, not verified at runtime. Labels come from the raw
    source through ``_mask_quarto_markup`` (fences, inline code, and HTML comments are not
    anchors), not from rendered output; rendered-anchor verification is a follow-up (#6209).
    """
    config_path = repo_root / QUARTO_CONFIG_NAME
    if not config_path.is_file():
        raise AnchorVerificationError(f"missing {QUARTO_CONFIG_NAME} under {repo_root}")
    try:
        globs = _parse_quarto_render_globs(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        raise AnchorVerificationError(f"cannot read {QUARTO_CONFIG_NAME}: {exc}") from exc
    root = repo_root.resolve()
    included: set[Path] = set()
    excluded: set[Path] = set()
    for pattern in globs:
        target = excluded if pattern.startswith("!") else included
        raw_glob = pattern[1:] if pattern.startswith("!") else pattern
        _require_relative_glob(raw_glob, pattern)
        target.update(_resolve_glob_hit(path, root, pattern) for path in root.glob(raw_glob))
    labels: set[str] = set()
    for qmd_path in sorted(included - excluded):
        if not qmd_path.is_file() or qmd_path.suffix.lower() != QMD_SUFFIX:
            continue
        try:
            text = qmd_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise AnchorVerificationError(f"cannot read {qmd_path}: {exc}") from exc
        labels.update(
            f"@{match.group(1)}"
            for match in QMD_SECTION_PATTERN.finditer(_mask_quarto_markup(text))
        )
    return frozenset(labels)


def load_repo_anchor_registry(
    repo_root: Path,
    *,
    sim_ids: Collection[str] = (),
    chapter_pages: Mapping[str, Collection[str]] | None = None,
) -> AnchorRegistry:
    """Build an ``AnchorRegistry`` by loading ``@sec-...`` targets from ``_quarto.yml``.

    ``sim_ids`` and ``chapter_pages`` default to empty so un-registered ``sim:...`` and
    chapter/page anchors fail closed unless explicitly supplied by a verified registry.
    ``chapter_pages`` is caller-supplied, not derived from the repository by this loader.
    ``repo_root`` is trusted because its contents were audited in source control, not because
    this loader verifies them at runtime; every render-glob hit is still rechecked in-root.
    """
    if not isinstance(repo_root, Path):
        raise LedgerTypeError("repo_root must be a Path")
    resolved_root = repo_root.resolve()
    section_labels = _collect_quarto_section_labels(resolved_root)
    frozen_sims = _freeze_text_set(sim_ids, "sim_ids")
    frozen_pages = _freeze_chapter_pages({} if chapter_pages is None else chapter_pages)
    return AnchorRegistry(
        repo_root=resolved_root,
        section_labels=section_labels,
        sim_ids=frozen_sims,
        chapter_pages=frozen_pages,
    )


def _resolve_bib_path(raw_path: str, repo_root: Path) -> Path:
    """Resolve an in-repo relative ``.bib`` path safely, rejecting escapes and bad suffixes."""
    _require_relative_repo_path(raw_path, label="bib_path")
    resolved_root = repo_root.resolve()
    candidate = (resolved_root / raw_path).resolve()
    if not candidate.is_relative_to(resolved_root):
        raise AnchorVerificationError(f"bib_path {raw_path!r} escapes repository root")
    if candidate.suffix.lower() != BIB_SUFFIX:
        raise AnchorVerificationError(f"bib_path {raw_path!r} must end with {BIB_SUFFIX}")
    if not candidate.is_file():
        raise AnchorVerificationError(f"bib_path {raw_path!r} does not exist under repository root")
    return candidate


def _entry_closed_in_slice(slice_text: str, entry_match: re.Match[str]) -> bool:
    """Return True when the BibTeX entry starting at ``entry_match`` closes inside the slice.

    Braces inside double-quoted field values are ignored (with backslash escapes honored)
    so a quoted ``}`` cannot fake closure of a truncated entry, and a quoted ``{`` cannot
    block closure of a complete one.
    """
    open_index = slice_text.find("{", entry_match.start())
    if open_index == -1:
        return False
    depth = 0
    in_quotes = False
    index = open_index
    while index < len(slice_text):
        ch = slice_text[index]
        if ch == "\\":
            index += 2
            continue
        if ch == '"':
            in_quotes = not in_quotes
        elif not in_quotes:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return True
        index += 1
    return False


def verify_citation_anchor(source: CitationSource, repo_root: Path) -> None:
    """Verify ``source.bib_key`` is completely declared inside ``[line_start, line_end]``.

    Preconditions:
        ``source`` is a ``CitationSource`` and ``repo_root`` is a ``Path``.
    Postconditions:
        Returns ``None`` only when the safe in-repo ``.bib`` file contains exactly the single
        complete entry ``source.bib_key`` within ``[source.line_start, source.line_end]``.
    """
    if not isinstance(source, CitationSource):
        raise LedgerTypeError("source must be a CitationSource")
    if not isinstance(repo_root, Path):
        raise LedgerTypeError("repo_root must be a Path")
    for bound_name, bound in (("line_start", source.line_start), ("line_end", source.line_end)):
        if isinstance(bound, bool) or not isinstance(bound, int):
            raise LedgerTypeError(f"{bound_name} must be an int (not bool/float/str/None)")
    bib_file = _resolve_bib_path(source.bib_path, repo_root)
    try:
        lines = bib_file.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        raise AnchorVerificationError(f"cannot read bib file {source.bib_path!r}: {exc}") from exc
    if source.line_start < 1 or source.line_end < source.line_start or source.line_end > len(lines):
        raise AnchorVerificationError(
            f"{source.bib_key}: line range {source.line_start}-{source.line_end} "
            f"out of bounds for {source.bib_path!r} ({len(lines)} lines)"
        )
    snippet = "\n".join(lines[source.line_start - 1 : source.line_end])
    matches = list(BIB_ENTRY_PATTERN.finditer(snippet))
    found_keys = [match.group(1).strip() for match in matches]
    if len(matches) != 1 or found_keys[0] != source.bib_key:
        raise AnchorVerificationError(
            f"{source.bib_key}: range {source.bib_path}:{source.line_start}-{source.line_end} "
            f"declares {found_keys!r}, not exclusively {source.bib_key!r}"
        )
    if not _entry_closed_in_slice(snippet, matches[0]):
        raise AnchorVerificationError(
            f"{source.bib_key}: entry at {source.bib_path}:{source.line_start}-{source.line_end} "
            "is truncated before its closing brace"
        )


def verify_simulation_ref(ref: str, claim_id: str, registry: AnchorRegistry) -> None:
    """Verify one ``@sec-...`` or ``sim:...`` anchor exists in ``registry``."""
    if not isinstance(registry, AnchorRegistry):
        raise LedgerTypeError("registry must be an AnchorRegistry")
    if not isinstance(ref, str) or not ref or "\x00" in ref:
        raise AnchorVerificationError(f"{claim_id}: simulation_ref must be non-empty NUL-free str")
    if ref.startswith(SECTION_PREFIX):
        if ref not in registry.section_labels:
            raise AnchorVerificationError(f"{claim_id}: section anchor {ref!r} not in registry")
        return
    if ref.startswith(SIM_PREFIX):
        if ref not in registry.sim_ids:
            raise AnchorVerificationError(f"{claim_id}: sim anchor {ref!r} not in registry")
        return
    raise AnchorVerificationError(f"{claim_id}: unsupported simulation_ref scheme {ref!r}")


def verify_chapter_page_anchor(entry: ClaimLedgerEntry, registry: AnchorRegistry) -> None:
    """Verify chapter/page anchors against ``registry.chapter_pages``.

    ``chapter_pages`` is a caller-supplied allow-list (``load_repo_anchor_registry`` does
    not derive it from the repository); an empty mapping therefore fails closed.
    """
    if not isinstance(entry, ClaimLedgerEntry):
        raise LedgerTypeError("entry must be a ClaimLedgerEntry")
    if not isinstance(registry, AnchorRegistry):
        raise LedgerTypeError("registry must be an AnchorRegistry")
    chapter = entry.chapter_anchor
    page = entry.page_anchor
    if not chapter or not page:
        raise AnchorVerificationError(
            f"{entry.claim_id}: chapter_anchor and page_anchor must be non-empty"
        )
    chapter_map = registry.chapter_pages
    if chapter in chapter_map:
        allowed_pages = chapter_map[chapter]
    else:
        parts = chapter.split(CHAPTER_SPLIT)
        if any(not part or part not in chapter_map for part in parts):
            raise AnchorVerificationError(
                f"{entry.claim_id}: chapter_anchor {chapter!r} not in registry"
            )
        allowed_pages = frozenset().union(*(chapter_map[part] for part in parts))
    if page not in allowed_pages:
        raise AnchorVerificationError(
            f"{entry.claim_id}: page_anchor {page!r} not valid for chapter {chapter!r}"
        )


def verify_ledger_anchors(ledger: EvidenceLedger, registry: AnchorRegistry) -> None:
    """Verify every bib, simulation, chapter, and page anchor in ``ledger`` against ``registry``."""
    if not isinstance(ledger, EvidenceLedger):
        raise LedgerTypeError("ledger must be an EvidenceLedger")
    if not isinstance(registry, AnchorRegistry):
        raise LedgerTypeError("registry must be an AnchorRegistry")
    for source in ledger.citations_by_key.values():
        verify_citation_anchor(source, registry.repo_root)
    for entry in ledger.claims_by_id.values():
        verify_chapter_page_anchor(entry, registry)
        for ref in entry.simulation_refs:
            verify_simulation_ref(ref, entry.claim_id, registry)


def evaluate_ledger_with_anchors(ledger: EvidenceLedger, registry: AnchorRegistry) -> int:
    """Return 0 on pass, 1 on audit finding, or 2 (``EXIT_CONTRACT_ERROR``) on anchor failure."""
    try:
        verify_ledger_anchors(ledger, registry)
    except (LedgerContractError, LedgerTypeError):
        return EXIT_CONTRACT_ERROR
    return verify_evidence_ledger(ledger).exit_code
