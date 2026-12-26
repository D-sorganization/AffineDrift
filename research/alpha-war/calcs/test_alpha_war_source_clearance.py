"""Pin source clearance for Facebook and private-group material (#5366).

Tracked Alpha War text must carry no private-group URL or numeric group ID, the
clearance register must tag every social-media source, and ``corpus/`` must not
be tracked by git.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ALPHA_WAR = Path(__file__).resolve().parents[1]
REPO_ROOT = ALPHA_WAR.parents[1]
PENDING = ALPHA_WAR / "CLEARANCE_PENDING.md"
DIGEST = ALPHA_WAR / "work" / "01_corpus_digest.md"
TEXT_SUFFIXES = {".md", ".bib", ".json", ".py", ".yml", ".yaml", ".txt"}
#: The only Facebook group whose permalinks are stated to be public (CLR-07).
PUBLIC_GROUP = "golfbiomechanists"
GROUP_URL = re.compile(r"facebook\.com/groups/([A-Za-z0-9_.-]+)", re.I)
NUMERIC_GROUP_ID = re.compile(r"group[ _-]?id\D{0,12}\d{6,}", re.I)
PRIVATE_FORUM_ID = re.compile(r"Private Forum,\s*ID:\s*\d{6,}", re.I)


def _tracked_text_files() -> list[Path]:
    """Return the text files under research/alpha-war (excluding corpus/)."""
    return [
        path
        for path in ALPHA_WAR.rglob("*")
        if path.is_file()
        and path.suffix in TEXT_SUFFIXES
        and "corpus" not in path.relative_to(ALPHA_WAR).parts[:1]
        and "__pycache__" not in path.parts
    ]


class TestSourceClearance(unittest.TestCase):
    """The repository holds no private-group identifiers and a status register."""

    def test_only_the_public_group_is_linked(self) -> None:
        """Any Facebook group URL in tracked text names the public group."""
        offenders = []
        for path in _tracked_text_files():
            text = path.read_text(encoding="utf-8")
            for group in GROUP_URL.findall(text):
                if group.lower() != PUBLIC_GROUP:
                    offenders.append(f"{path.name}:{group}")
        self.assertEqual(offenders, [])

    def test_no_numeric_private_group_id(self) -> None:
        """No tracked text spells out a numeric group ID."""
        offenders = []
        for path in _tracked_text_files():
            text = path.read_text(encoding="utf-8")
            if NUMERIC_GROUP_ID.search(text) or PRIVATE_FORUM_ID.search(text):
                offenders.append(path.name)
        self.assertEqual(offenders, [])

    def test_private_group_permalinks_are_withheld_in_the_digest(self) -> None:
        """The digest carries the withheld-marker; generic group check bans any private URL."""
        text = DIGEST.read_text(encoding="utf-8")
        self.assertIn("withheld; not cleared, CLR-09", text)
        offenders = [group for group in GROUP_URL.findall(text) if group.lower() != PUBLIC_GROUP]
        self.assertEqual(offenders, [])

    def test_register_tags_every_source(self) -> None:
        """CLR-01 through CLR-09 each have a status in the register."""
        register = PENDING.read_text(encoding="utf-8").split("## Clearance status register")[1]
        for clr_id in (
            "CLR-01",
            "CLR-02",
            "CLR-03",
            "CLR-04",
            "CLR-05",
            "CLR-06",
            "CLR-07",
            "CLR-08",
            "CLR-09",
        ):
            row = next(ln for ln in register.splitlines() if ln.startswith(f"| {clr_id} "))
            self.assertTrue(("not cleared" in row) or ("unverified" in row), msg=clr_id)

    def test_corpus_directory_has_no_tracked_files(self) -> None:
        """Git tracks nothing under research/alpha-war/corpus/."""
        git = shutil.which("git")
        if git is None:
            self.fail("git is required to verify corpus/ is untracked")
        out = subprocess.run(  # noqa: S603 -- fixed argv, no shell, no user input
            [git, "ls-files", "research/alpha-war/corpus"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        self.assertEqual(out.strip(), "")


if __name__ == "__main__":
    unittest.main()
