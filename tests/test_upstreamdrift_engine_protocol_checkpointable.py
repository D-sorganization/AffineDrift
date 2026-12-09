"""The Checkpointable contract on the pinned engine-protocol page (#5620 criterion 1)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "pages" / "upstreamdrift-engine-protocol.qmd"
PIN = "ca9d8887f2ed46de484b64615dd4a50148e07bd0"
CONTRACT_HEADING = "## The `PhysicsEngine` Contract"


def normalized(text: str) -> str:
    """Collapse all whitespace so sentence assertions survive prose reflow."""
    return re.sub(r"\s+", " ", text)


def contract_section() -> str:
    """Return the body of the PhysicsEngine contract section, up to the next H2."""
    text = PROTOCOL.read_text(encoding="utf-8")
    assert CONTRACT_HEADING in text, "PhysicsEngine contract section was removed"
    return text.split(CONTRACT_HEADING, 1)[1].split("\n## ", 1)[0]


@pytest.mark.content_lint
def test_checkpointable_row_declares_signatures_and_shapes() -> None:
    """Criterion 1 needs the checkpoint methods with their signatures and shapes."""
    body = normalized(contract_section())
    assert "`save_checkpoint`" in body
    assert "`() -> StateCheckpoint`" in body
    assert "`restore_checkpoint`" in body
    assert "`(checkpoint: StateCheckpoint) -> None`" in body
    assert "`engine_type`" in body
    assert "`-> str`" in body
    # StateCheckpoint stores q and v as flattened tuples, not the ndarrays it is built from.
    assert "flattened" in body
    assert "checksum" in body


@pytest.mark.content_lint
def test_checkpointable_row_no_longer_reports_the_file_as_unread() -> None:
    """checkpoint.py was read at the pin, so the unread caveat must not survive."""
    assert "which was not read for this page" not in normalized(contract_section())
    not_verified = normalized(
        PROTOCOL.read_text(encoding="utf-8").split("## Not Defined or Not Verified", 1)[1]
    )
    assert "`Checkpointable` signatures" not in not_verified


@pytest.mark.content_lint
def test_checkpointable_source_is_pinned_to_checkpoint_py() -> None:
    """Every checkpoint claim must resolve through a [checkpoint] ref at the pin."""
    text = PROTOCOL.read_text(encoding="utf-8")
    match = re.search(r"^\[checkpoint\]: (\S+)$", text, re.MULTILINE)
    assert match is not None, "[checkpoint] reference definition is missing"
    assert f"/blob/{PIN}/" in match.group(1)
    assert match.group(1).endswith("engine_core/checkpoint.py#L51-L217")
