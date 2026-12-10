"""Generate the deterministic 1280x640 AffineDrift social preview PNG (#6032).

The generator reads checked-in LaTeX/mathtext strings from
``assets/branding/social-preview.tex`` and renders them (plus a double
pendulum sketch with distinct theta_1/theta_2 labels) with matplotlib.
Pixels are re-saved through PIL without PNG metadata, so repeated runs
from the same source produce byte-identical files.
"""

from __future__ import annotations

import argparse
import io
import logging
import re
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402 -- reason: Agg backend selected above
import numpy as np  # noqa: E402 -- reason: Agg backend selected above
from matplotlib.axes import Axes  # noqa: E402 -- reason: Agg backend selected above
from PIL import Image  # noqa: E402 -- reason: Agg backend selected above

logger = logging.getLogger(__name__)

WIDTH = 1280
HEIGHT = 640
MAX_BYTES = 1_000_000
DPI = 100
SOURCE_NAME = "social-preview.tex"
SOCIAL_NAME = "social-preview-affinedrift.png"
BANNER_NAME = "banner.png"

# Fixed pendulum geometry (radians from straight-down, data units).
THETA_ONE = 0.62
THETA_TWO = -0.38
LINK_ONE = 1.95
LINK_TWO = 1.65
PIVOT = (9.35, 5.35)


@dataclass(frozen=True)
class BrandingSource:
    """Text strings parsed from the checked-in branding source."""

    title: str
    subtitle: str
    equation: str
    angle_one_label: str
    angle_two_label: str
    footer: str = "affinedrift.com"


def default_source_path(repo_root: Path) -> Path:
    """Return the canonical branding source path under ``repo_root``."""
    return repo_root / "assets" / "branding" / SOURCE_NAME


def _parse_def(tex: str, macro: str) -> str:
    match = re.search(rf"\\def\\{macro}\{{", tex)
    if match is None:
        raise ValueError(f"missing \\def\\{macro}{{...}} in branding source")
    depth = 0
    start = match.end()
    for index in range(start, len(tex)):
        if tex[index] == "{":
            depth += 1
        elif tex[index] == "}":
            if depth == 0:
                return tex[start:index].strip()
            depth -= 1
    raise ValueError(f"unbalanced braces for \\{macro} in branding source")


def load_branding_source(path: Path) -> BrandingSource:
    """Load and validate branding strings from a LaTeX/mathtext source."""
    if not path.is_file():
        raise FileNotFoundError(f"branding source not found: {path}")
    tex = path.read_text(encoding="utf-8")
    source = BrandingSource(
        title=_parse_def(tex, "socialtitle"),
        subtitle=_parse_def(tex, "socialsubtitle"),
        equation=_parse_def(tex, "socialequation"),
        angle_one_label=_parse_def(tex, "socialangleone"),
        angle_two_label=_parse_def(tex, "socialangletwo"),
        footer=_parse_def(tex, "socialfooter"),
    )
    _validate_source(source)
    return source


def _validate_source(source: BrandingSource) -> None:
    for field in ("title", "subtitle", "equation", "angle_one_label", "angle_two_label"):
        if not getattr(source, field):
            raise ValueError(f"branding source field must be non-empty: {field}")
    if r"\dot{q}" not in source.equation:
        raise ValueError(r"equation must contain \dot{q} (Euler-Lagrange check)")
    if r"\theta_1" not in source.angle_one_label:
        raise ValueError(r"angle_one_label must contain \theta_1")
    if r"\theta_2" not in source.angle_two_label:
        raise ValueError(r"angle_two_label must contain \theta_2")
    if source.angle_one_label == source.angle_two_label:
        raise ValueError("pendulum angle labels must be distinct")


def _link_end(start: tuple[float, float], length: float, theta: float) -> tuple[float, float]:
    return (start[0] + length * np.sin(theta), start[1] - length * np.cos(theta))


def _draw_pendulum(ax: Axes, source: BrandingSource) -> None:
    joint = _link_end(PIVOT, LINK_ONE, THETA_ONE)
    bob = _link_end(joint, LINK_TWO, THETA_TWO)
    ax.plot(
        *zip(PIVOT, joint, strict=True), color="#f2c14e", lw=5, solid_capstyle="round", zorder=3
    )
    ax.plot(*zip(joint, bob, strict=True), color="#7fd1e8", lw=5, solid_capstyle="round", zorder=3)
    for point, color, size in (
        (PIVOT, "#ffffff", 90),
        (joint, "#f2c14e", 130),
        (bob, "#7fd1e8", 260),
    ):
        ax.scatter([point[0]], [point[1]], s=size, c=color, edgecolors="#0b2233", lw=1.5, zorder=4)
    ax.plot(
        [PIVOT[0] - 0.7, PIVOT[0] + 0.7], [PIVOT[1] + 0.28] * 2, color="#ffffff", lw=4, zorder=4
    )
    ax.text(
        PIVOT[0] + 0.42,
        PIVOT[1] - 0.55,
        f"${source.angle_one_label}$",
        color="#ffffff",
        fontsize=25,
        zorder=5,
    )
    ax.text(
        joint[0] - 0.85,
        joint[1] - 0.45,
        f"${source.angle_two_label}$",
        color="#ffffff",
        fontsize=25,
        zorder=5,
    )


def render_social_preview(source: BrandingSource) -> Image.Image:
    """Render the branding source to a deterministic 1280x640 RGB image."""
    _validate_source(source)
    fig, ax = plt.subplots(figsize=(WIDTH / DPI, HEIGHT / DPI), dpi=DPI)
    try:
        gradient = np.linspace(0.0, 1.0, HEIGHT).reshape(-1, 1)
        gradient = np.repeat(gradient, WIDTH, axis=1)
        top = np.array([0.02, 0.10, 0.18])
        bottom = np.array([0.03, 0.30, 0.38])
        rgb = (
            top[None, None, :] * (1 - gradient[:, :, None])
            + bottom[None, None, :] * gradient[:, :, None]
        )
        ax.imshow(rgb, extent=(0, 12.8, 0, 6.4), origin="lower", aspect="auto", zorder=0)
        ax.set_xlim(0, 12.8)
        ax.set_ylim(0, 6.4)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.text(0.65, 4.95, source.title, color="#ffffff", fontsize=56, weight="bold", va="center")
        ax.text(0.68, 3.95, source.subtitle, color="#cfe8ef", fontsize=19, va="center")
        ax.text(0.68, 2.55, f"${source.equation}$", color="#ffffff", fontsize=23, va="center")
        ax.text(0.68, 0.62, source.footer, color="#9fc6d4", fontsize=16, va="center")
        _draw_pendulum(ax, source)
        fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
        fig.canvas.draw()
        buffer = io.BytesIO()
        fig.savefig(buffer, format="png", dpi=DPI)
        buffer.seek(0)
        with Image.open(buffer) as rendered:
            image: Image.Image = rendered.convert("RGB").copy()
            return image
    finally:
        plt.close(fig)


def validate_png(path: Path) -> None:
    """Raise if ``path`` is not a 1280x640 PNG under 1 MB."""
    if not path.is_file():
        raise FileNotFoundError(f"PNG not found: {path}")
    if path.stat().st_size >= MAX_BYTES:
        raise ValueError(f"PNG must be under 1 MB: {path} is {path.stat().st_size} bytes")
    with Image.open(path) as image:
        if image.format != "PNG" or image.size != (WIDTH, HEIGHT):
            raise ValueError(
                f"PNG must be exactly 1280x640, got {image.size} ({image.format}): {path}"
            )


def _save_deterministic(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=False)


def write_branding_images(
    output_dir: Path, source: BrandingSource | None = None
) -> tuple[Path, Path]:
    """Write the social preview and matching banner PNGs into ``output_dir``."""
    if source is None:
        source = load_branding_source(default_source_path(Path.cwd()))
    image = render_social_preview(source)
    social = output_dir / SOCIAL_NAME
    banner = output_dir / BANNER_NAME
    _save_deterministic(image, social)
    _save_deterministic(image, banner)
    validate_png(social)
    validate_png(banner)
    return social, banner


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: regenerate both branding PNGs from checked-in source."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    repo_root = Path(__file__).resolve().parents[1]
    source = load_branding_source(args.source or default_source_path(repo_root))
    output_dir = args.output_dir or (repo_root / "assets" / "branding")
    social, banner = write_branding_images(output_dir, source)
    logger.info("wrote %s and %s", social, banner)
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(main())
