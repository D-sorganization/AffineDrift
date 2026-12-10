"""Tests for the deterministic 1280x640 social preview generator (#6032)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from PIL import Image

from scripts.generate_social_preview import (
    HEIGHT,
    MAX_BYTES,
    WIDTH,
    default_source_path,
    load_branding_source,
    render_social_preview,
    validate_png,
    write_branding_images,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SOCIAL_PNG = REPO_ROOT / "assets" / "branding" / "social-preview-affinedrift.png"
BANNER_PNG = REPO_ROOT / "assets" / "branding" / "banner.png"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_checked_in_pngs_are_exact_size_and_under_limit() -> None:
    assert (WIDTH, HEIGHT) == (1280, 640)
    for png in (SOCIAL_PNG, BANNER_PNG):
        assert png.is_file(), png
        assert png.stat().st_size < MAX_BYTES
        with Image.open(png) as image:
            assert image.size == (1280, 640)
        validate_png(png)


def test_social_preview_and_banner_are_identical() -> None:
    assert _sha256(SOCIAL_PNG) == _sha256(BANNER_PNG)


def test_generator_output_is_deterministic(tmp_path: Path) -> None:
    first, second = tmp_path / "a", tmp_path / "b"
    write_branding_images(first)
    write_branding_images(second)
    assert _sha256(first / SOCIAL_PNG.name) == _sha256(second / SOCIAL_PNG.name)
    assert _sha256(first / BANNER_PNG.name) == _sha256(second / BANNER_PNG.name)


def test_render_is_deterministic_in_memory() -> None:
    first = render_social_preview(load_branding_source(default_source_path(REPO_ROOT)))
    second = render_social_preview(load_branding_source(default_source_path(REPO_ROOT)))
    assert first.tobytes() == second.tobytes()


def test_source_has_dotted_q_and_distinct_pendulum_angles() -> None:
    source = load_branding_source(default_source_path(REPO_ROOT))
    assert r"\dot{q}" in source.equation
    assert r"\theta_1" in source.angle_one_label
    assert r"\theta_2" in source.angle_two_label
    assert source.angle_one_label != source.angle_two_label
    tex = default_source_path(REPO_ROOT).read_text(encoding="utf-8")
    assert source.title in tex
    assert source.subtitle in tex


def test_source_rejects_missing_dot_q(tmp_path: Path) -> None:
    bad = tmp_path / "bad.tex"
    bad.write_text(
        "\\def\\socialtitle{AffineDrift}\n"
        "\\def\\socialsubtitle{Sub}\n"
        "\\def\\socialequation{dL/dt = 0}\n"
        "\\def\\socialangleone{\\theta_1}\n"
        "\\def\\socialangletwo{\\theta_2}\n"
        "\\def\\socialfooter{affinedrift.com}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=r"dot\{q\}"):
        load_branding_source(bad)


def test_validate_png_rejects_wrong_size(tmp_path: Path) -> None:
    wrong = tmp_path / "wrong.png"
    Image.new("RGB", (10, 10), "white").save(wrong)
    with pytest.raises(ValueError, match="1280x640"):
        validate_png(wrong)


def test_validate_png_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        validate_png(tmp_path / "missing.png")


def test_readme_references_banner() -> None:
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "assets/branding/banner.png" in readme
