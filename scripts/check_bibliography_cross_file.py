#!/usr/bin/env python3
"""Check that a citation key means the same paper in every bibliography that defines it.

The repository carries several `.bib` files, and the site renders against
most of them at once. When two files define the same key, citeproc resolves
to whichever is listed first -- so a key that means different things in
different files silently cites the wrong paper, and which paper depends on
render order rather than on anything an author wrote.

Four keys were in that state, all found by hand and all fixed:

* ``todorov2004optimality`` -- Todorov's 2004 review in one file, the 2002
  Todorov & Jordan paper in another. Genuinely different papers.
* ``worobets2012effects`` -- a real 2012 Sports Biomechanics paper in one file;
  in the other, a Sports Engineering paper that does not exist, with both author
  first names wrong.
* ``hogan1985impedance`` -- Part I of a three-part series in one file; in the
  other, pages 1--24, which spans all three parts as though they were one paper.
* ``Silverman2014`` -- the same chapter dated 2014 in one file and 2018 in the
  other.

Two of those were multi-part series flattened into a single entry and two were
entries for papers that do not exist as recorded, which is why "the titles
differ" is not a safe thing to reconcile by picking one. This check exists so
the state cannot return unnoticed.

A second, related failure mode is the same paper carried under *different*
keys in different files (issue #4547: 183 duplicated keys and DOIs sitting
under mismatched keys such as ``Penner2001``/``penner2003`` across the seven
files this project loads together). Two entries for the same DOI describing
different work is worse than a key collision -- it means one of them has the
wrong facts attached to a real identifier. This module also checks for that,
by DOI, with the same offline title/year signature used for keys.

Several files are exempt from the duplicate-DOI check: ``golf_physics.bib``
and ``geometry_of_motion.bib`` are each also loaded by their own independent
Quarto book project (see the ``bibliography:`` lists under
``articles/*/quarto/_quarto.yml``). The rest are each the sole ``bibliography:``
of at least one page's own front matter -- a per-page bibliography *replaces*
the project-level list for that page rather than merging with it, so that page
can only ever resolve a citation against this one file, regardless of what any
other file defines: ``proximal-distal-energy.bib``
(``articles/proximal-distal-a-journey-through-the-swing.qmd``),
``affine-drift.bib`` (``drifter-manifesto.qmd`` and the Theory Part 2-5
chapters), ``articles/tangent-hyperplane-articles/references.bib`` (its own
thesis and CRITIC pages) and ``articles/proximal_distal_energy_transfer/references.bib``
(``index.qmd``'s own ``bibliography:`` override -- a locked publication source
whose references are untouched by this file's changes). In every case the same
reference legitimately has its own local copy when both the exempt page/book
and something else cite it. That is not the citeproc first-wins hazard this
file exists to catch; removing any of those copies would leave a citation on
the page or book that depends on it unresolved.

What it does **not** do: judge whether an entry is correct. That needs CrossRef
and is what ``check_bibliography_metadata.py`` is for. This is the offline half
-- it only asks whether the files agree with each other, which is fast enough to
gate every push.

Two blind spots in that offline half were found auditing citation-key hygiene
(Expert Panel thread th_df9cc38016f4, 2026-12-04); both hid behind exact
spelling. A key defined twice *inside one file* never reached any comparison,
because ``entries`` folds the file to a dict keeping the last copy. And
``Zajac1989``/``zajac1989`` in files loaded together are *one* key to pandoc,
which folds case when resolving citations -- four such pairs turn out to
describe genuinely different papers, each a silent first-load-wins misprint
waiting for the bibliography order to change (see ``BASELINE_CASE_COLLISIONS``).

Comparison is on title and year, normalised to lowercase alphanumerics, so line
wrapping and punctuation do not matter. ``golf_physics.bib`` wraps titles across
three lines where ``geometry_of_motion.bib`` keeps them on one; an earlier
version of this comparison reported 16 false differences for exactly that
reason, and every one dissolved once fields were read by brace matching rather
than by a single-line regex.

Exits 0 when every shared key agrees, no non-exempt DOI is duplicated, no file
defines a key twice and no divergent case-collision sits outside the frozen
baseline; 1 otherwise.
"""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

BIBS = [
    REPO / "references/affine-drift.bib",
    REPO / "references/impact-acoustics.bib",
    REPO / "references/proximal-distal-energy.bib",
    REPO / "articles/The_Physics_of_Golf/golf_physics.bib",
    REPO / "articles/The_Geometry_of_Motion/geometry_of_motion.bib",
    REPO / "articles/tangent-hyperplane-articles/references.bib",
    REPO / "articles/tangent-hyperplane-contraction/references.bib",
    REPO / "articles/proximal_distal_energy_transfer/references.bib",
]

# Loaded by their own independent Quarto book project, or as the sole
# per-page `bibliography:` of a page that therefore cannot see any other file,
# in addition to this project's root `_quarto.yml` -- see the module
# docstring. Keyed by path relative to the repo root, not by basename: three
# of the files in BIBS are all named "references.bib", so a basename would
# exempt siblings that have no standalone project or page of their own.
STANDALONE_LINKED = {
    "articles/The_Physics_of_Golf/golf_physics.bib",
    "articles/The_Geometry_of_Motion/geometry_of_motion.bib",
    "articles/tangent-hyperplane-contraction/references.bib",
    "articles/tangent-hyperplane-articles/references.bib",
    "references/proximal-distal-energy.bib",
    "references/affine-drift.bib",
    "articles/proximal_distal_energy_transfer/references.bib",
}


def label(path: Path) -> str:
    """A display/exemption key unique across BIBS, unlike ``path.name``."""
    return path.relative_to(REPO).as_posix()


# Divergent case-colliding key groups inventoried across BIBS on 2026-12-04 by
# the ad-bib-qwen lane (Expert Panel thread th_df9cc38016f4). Four of the six
# pair genuinely different works under one casefolded key: Zajac1989 ("Muscle
# and tendon..." vs "Determining muscle's force..."), Sprigings2000 (shaft
# flexibility vs wrist torque), Tinmark2010 (a review vs the kinematic-sequence
# paper) and Miura2001 (two parametric-acceleration papers). Cochran1968 is one
# book recorded with and without its reprint subtitle and LynchParkWrenches is
# one chapter whose copies disagree only on whether the year field is filled.
# Renaming a spelling means deciding which work each citing page meant, and
# several copies sit in locked publication sources -- a human call, not a
# mechanical one. This baseline freezes today's truth so the gate can run now;
# it may only shrink deliberately, never gain an entry to silence a new hit.
BASELINE_CASE_COLLISIONS: frozenset[frozenset[str]] = frozenset(
    {
        frozenset({"Cochran1968", "cochran1968"}),
        frozenset({"LynchParkWrenches", "lynchParkWrenches"}),
        frozenset({"Miura2001", "miura2001"}),
        frozenset({"Sprigings2000", "sprigings2000"}),
        frozenset({"Tinmark2010", "tinmark2010"}),
        frozenset({"Zajac1989", "zajac1989"}),
    }
)

CaseMember = tuple[Path, str, dict[str, str]]

ENTRY = re.compile(r"^\s*@(\w+)\s*\{\s*([^,\s]+)\s*,", re.M)


def braced_field(body: str, name: str) -> str:
    """Return the value of ``name = {...}`` however many lines it spans.

    Brace counting rather than a line-anchored regex: a title wrapped across
    three lines is the same title, and reading only the first line makes it look
    like a different work.
    """
    match = re.search(rf"\b{name}\s*=\s*\{{", body, re.I)
    if not match:
        match = re.search(rf'\b{name}\s*=\s*"', body, re.I)
        if not match:
            return ""
        end = body.find('"', match.end())
        return re.sub(r"\s+", " ", body[match.end() : end]).strip() if end > 0 else ""
    depth, index = 1, match.end()
    while index < len(body) and depth:
        if body[index] == "{":
            depth += 1
        elif body[index] == "}":
            depth -= 1
        index += 1
    return re.sub(r"\s+", " ", body[match.end() : index - 1]).strip()


def parse_entries(path: Path) -> list[tuple[str, dict[str, str]]]:
    """Return ``(key, fields)`` for every entry in file order, duplicates kept.

    The list view exists because ``entries`` folds a repeated key to its last
    copy; the duplicate has to be seen before the fold, not after.
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    matches = list(ENTRY.finditer(text))
    parsed: list[tuple[str, dict[str, str]]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[match.start() : end]
        parsed.append(
            (
                match.group(2),
                {
                    "title": braced_field(body, "title"),
                    "year": braced_field(body, "year"),
                    "doi": braced_field(body, "doi").strip().lower().rstrip("."),
                },
            )
        )
    return parsed


def entries(path: Path) -> dict[str, dict[str, str]]:
    """Return ``{key: {'title': ..., 'year': ..., 'doi': ...}}`` for one .bib file."""
    return dict(parse_entries(path))


def within_file_duplicates(path: Path) -> dict[str, int]:
    """Keys defined more than once inside one file, mapped to their count."""
    counts = Counter(key for key, _ in parse_entries(path))
    return {key: count for key, count in counts.items() if count > 1}


def bib_files_in_repo() -> list[Path]:
    """Every ``.bib`` in the checkout, hidden directories excluded.

    Wider than BIBS on purpose: a file that is not loaded today can be wired
    into a page tomorrow, and a key defined twice breaks whichever build claims
    it.
    """
    return sorted(
        path
        for path in REPO.rglob("*.bib")
        if not any(part.startswith(".") for part in path.relative_to(REPO).parts)
    )


def signature(fields: dict[str, str]) -> str:
    """Reduce an entry to what identifies the work, ignoring formatting."""
    title = re.sub(r"[^a-z0-9]", "", fields.get("title", "").lower())
    return f"{title}|{fields.get('year', '')}"


def duplicate_dois(
    doi_owners: dict[str, list[tuple[str, str, dict[str, str]]]],
) -> dict[str, list[tuple[str, str, dict[str, str]]]]:
    """Return DOI groups with an avoidable duplicate, excluding standalone copies.

    A copy in a ``STANDALONE_LINKED`` file is never avoidable: that file is
    also loaded by its own independent Quarto book project, so removing its
    copy would break that book's standalone build regardless of what any other
    file does. A group is only a violation when *more than one* of its members
    sits outside that set -- i.e. there is still a copy that nothing requires
    to exist where it is.
    """
    shared = {d: v for d, v in doi_owners.items() if len(v) > 1}
    violations = {}
    for doi, members in shared.items():
        avoidable = [m for m in members if m[0] not in STANDALONE_LINKED]
        if len(avoidable) > 1:
            violations[doi] = members
    return violations


def case_collision_groups(paths: Iterable[Path]) -> dict[str, list[CaseMember]]:
    """Entries whose keys differ only by case, grouped under the casefolded key.

    Pandoc resolves citation keys case-insensitively, so ``@Foo2000`` in one
    loaded file and ``@foo2000`` in another are *one* key at render time,
    decided by load order -- the exact failure this module exists to catch,
    invisible to a comparison on the literal spelling.
    """
    groups: dict[str, list[CaseMember]] = defaultdict(list)
    for path in paths:
        if not path.is_file():
            continue
        for key, fields in parse_entries(path):
            groups[key.lower()].append((path, key, fields))
    return {
        folded: members
        for folded, members in groups.items()
        if len({key for _, key, _ in members}) > 1
    }


def divergent_case_collisions(
    groups: Mapping[str, list[CaseMember]],
    *,
    baseline: frozenset[frozenset[str]] = BASELINE_CASE_COLLISIONS,
) -> dict[str, list[CaseMember]]:
    """Collision groups whose members disagree about the work, minus the baseline."""
    return {
        folded: members
        for folded, members in groups.items()
        if len({signature(fields) for _, _, fields in members}) > 1
        and frozenset({key for _, key, _ in members}) not in baseline
    }


def report_disagreements(disagreeing: Mapping[str, list[tuple[str, dict[str, str]]]]) -> None:
    """Print keys that mean different papers in different files."""
    print("\nA key below resolves to whichever file the render lists first:")
    for key, defs in sorted(disagreeing.items()):
        print(f"\n  @{key}")
        for name, fields in defs:
            title = fields.get("title") or "<no title>"
            print(f"      [{name}] {fields.get('year', '????')}  {title[:72]}")
    print(
        "\nReconcile the entries so every file describes the same work, or give the "
        "different works different keys. Do not simply copy one over the other: two of "
        "the four historical cases were multi-part series flattened into one entry."
    )


def report_duplicate_dois(dup_dois: Mapping[str, list[tuple[str, str, dict[str, str]]]]) -> None:
    """Print DOIs carried by more than one key."""
    print("\nA DOI below is carried by more than one key -- the same paper is a")
    print("literal duplicate bibliography entry, not just a citeproc resolution hazard:")
    for doi, defs in sorted(dup_dois.items()):
        print(f"\n  {doi}")
        for name, key, fields in defs:
            title = fields.get("title") or "<no title>"
            print(f"      [{name}] @{key}  {title[:72]}")
    print(
        "\nConsolidate to one entry under whichever key the site already cites most, "
        "merge in any field the losing entries carry that the survivor lacks, and "
        "rewrite the losing keys' citations to the survivor."
    )


def report_within_file_duplicates(dup_keys: Mapping[str, Mapping[str, int]]) -> None:
    """Print keys defined twice inside one file."""
    print("\nA key below is defined twice inside one file; entries() keeps the last copy:")
    for name, keys in sorted(dup_keys.items()):
        for key, count in sorted(keys.items()):
            print(f"  [{name}] @{key} x{count}")
    print(
        "\nDelete the redundant copy, or give the two works different keys. "
        "Spellings that differ only by case do not count as different."
    )


def report_case_collisions(collisions: Mapping[str, list[CaseMember]]) -> None:
    """Print casefolded keys that resolve to different works across files."""
    print("\nA casefolded key below resolves to different works across the loaded files:")
    for folded, members in sorted(collisions.items()):
        print(f"\n  @{folded} (any casing)")
        for path, key, fields in members:
            title = fields.get("title") or "<no title>"
            print(f"      [{label(path)}] @{key}  {fields.get('year', '????')}  {title[:72]}")
    print(
        "\nReconcile like any shared key, or rename one spelling and rewrite its "
        "citations -- deciding which work each citing page meant needs a human. "
        "BASELINE_CASE_COLLISIONS may shrink when a group is fixed; a new group "
        "may not be added to it to silence this failure."
    )


@dataclass(frozen=True)
class Findings:
    """Outcome of one full pass over the bibliography set."""

    present: int
    total_keys: int
    shared: dict[str, list[tuple[str, dict[str, str]]]]
    disagreeing: dict[str, list[tuple[str, dict[str, str]]]]
    dup_dois: dict[str, list[tuple[str, str, dict[str, str]]]]
    dup_keys: dict[str, dict[str, int]]
    case_new: dict[str, list[CaseMember]]

    @property
    def clean(self) -> bool:
        """True when no check reports a violation."""
        return not (self.disagreeing or self.dup_dois or self.dup_keys or self.case_new)


def collect_findings() -> Findings:
    """Run every check and return the grouped results."""
    owners: dict[str, list[tuple[str, dict[str, str]]]] = defaultdict(list)
    doi_owners: dict[str, list[tuple[str, str, dict[str, str]]]] = defaultdict(list)
    present = 0
    for path in BIBS:
        if not path.is_file():
            continue
        present += 1
        for key, fields in entries(path).items():
            owners[key].append((path.name, fields))
            if fields.get("doi"):
                doi_owners[fields["doi"]].append((label(path), key, fields))

    shared = {k: v for k, v in owners.items() if len(v) > 1}
    disagreeing = {k: v for k, v in shared.items() if len({signature(f) for _n, f in v}) > 1}
    dup_keys = {
        label(path): found
        for path in bib_files_in_repo()
        if (found := within_file_duplicates(path))
    }
    return Findings(
        present=present,
        total_keys=len(owners),
        shared=shared,
        disagreeing=disagreeing,
        dup_dois=duplicate_dois(doi_owners),
        dup_keys=dup_keys,
        case_new=divergent_case_collisions(case_collision_groups(BIBS)),
    )


def main() -> int:
    findings = collect_findings()

    print(
        f"{findings.present} bibliograph{'y' if findings.present == 1 else 'ies'}, "
        f"{findings.total_keys} distinct keys"
    )
    print(f"  defined in more than one file: {len(findings.shared)}")
    print(f"  disagreeing about the work:    {len(findings.disagreeing)}")
    print(f"  duplicate DOIs under different keys: {len(findings.dup_dois)}")
    print(f"  keys defined twice in one file: {sum(len(v) for v in findings.dup_keys.values())}")
    print(f"  divergent case-collisions outside the baseline: {len(findings.case_new)}")

    if findings.clean:
        print(
            "\nEvery shared key means the same paper, no DOI is duplicated, "
            "no file defines a key twice, and no new case-collision diverges."
        )
        return 0

    if findings.disagreeing:
        report_disagreements(findings.disagreeing)
    if findings.dup_dois:
        report_duplicate_dois(findings.dup_dois)
    if findings.dup_keys:
        report_within_file_duplicates(findings.dup_keys)
    if findings.case_new:
        report_case_collisions(findings.case_new)
    return 1


if __name__ == "__main__":
    sys.exit(main())
