"""``articles/README.md`` names only links, commands and fields that exist."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parent.parent
README = REPO_ROOT / "articles" / "README.md"
SCHEMA = REPO_ROOT / "schemas" / "article-front-matter-v1.schema.json"
LINK = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")
MODULE_COMMAND = re.compile(r"python3 -m ([\w.]+)")
SCRIPT_COMMAND = re.compile(r"python3 (?!-m )(\S+\.py)")


@pytest.fixture(scope="module")
def text() -> str:
    """README source text."""
    return README.read_text(encoding="utf-8")


def test_relative_links_resolve(text: str) -> None:
    targets = [t for t in LINK.findall(text) if not t.startswith(("http://", "https://"))]
    assert targets, "README must link the contributor documentation"
    missing = [t for t in targets if not (README.parent / t).exists()]
    assert not missing, missing


def test_python_commands_name_existing_modules(text: str) -> None:
    modules = MODULE_COMMAND.findall(text)
    assert modules, "README must give at least one runnable command"
    missing = [m for m in modules if not (REPO_ROOT / (m.replace(".", "/") + ".py")).is_file()]
    assert not missing, missing
    assert not SCRIPT_COMMAND.findall(text), "converters import src.*; run them with -m"


def test_math_example_has_balanced_display_delimiters(text: str) -> None:
    assert text.count("$$") % 2 == 0


def test_required_front_matter_fields_are_named(text: str) -> None:
    required = json.loads(SCHEMA.read_text(encoding="utf-8"))["required"]
    missing = [field for field in required if f"`{field}`" not in text]
    assert not missing, missing
