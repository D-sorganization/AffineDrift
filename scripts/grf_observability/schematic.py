"""Schematic of the four plate layouts and the loop direct sum."""

from __future__ import annotations

from scripts.grf_observability.counts import nullspace_table
from scripts.grf_observability.models import PlateCount

_CANVAS_WIDTH = 960
_CANVAS_HEIGHT = 620
_CARD_WIDTH = 220
_CARD_HEIGHT = 348
_CARD_Y = 78
_CARDS = (
    ("no_grf", "No GRF", "Neither Foot Measured"),
    ("single_plate", "Single Plate", "Both Feet, One Plate"),
    ("dual_plate", "Dual Plate", "12 Channels in 3D"),
    ("one_foot_plate", "One-Foot Plate", "Residual on the Open Foot"),
)


def schematic_svg() -> str:
    """Return a self-contained SVG of the plate layouts and the direct sum."""
    rows = {(row.frame, row.configuration): row for row in nullspace_table()}
    cards = [_card(index, spec, rows) for index, spec in enumerate(_CARDS)]
    body = "\n".join([_backdrop(), *cards, _footer()])
    return _document(body)


def _document(body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_CANVAS_WIDTH}" '
        f'height="{_CANVAS_HEIGHT}" viewBox="0 0 {_CANVAS_WIDTH} {_CANVAS_HEIGHT}" '
        'role="img">'
        "<title>Ground-Reaction Observability</title>"
        "<desc>Four plate layouts for a 6+6 spatial wrench and a 3+3 planar wrench. "
        "N_lower and N_upper form a direct sum when their Jacobian columns are disjoint. "
        "A one-foot plate puts the whole-body residual on the open foot.</desc>"
        f"{body}</svg>"
    )


def _backdrop() -> str:
    return (
        f'<rect width="{_CANVAS_WIDTH}" height="{_CANVAS_HEIGHT}" fill="#f4f0e6"/>'
        '<text x="32" y="40" fill="#1c1917" font-family="Georgia, serif" font-size="22">'
        "Ground-Reaction Observability</text>"
        '<text x="32" y="62" fill="#57534e" font-family="Georgia, serif" font-size="13">'
        "Newton-Euler fixes the net wrench. The plate decides what remains free.</text>"
    )


def _card(index: int, spec: tuple[str, str, str], rows: dict[tuple[str, str], PlateCount]) -> str:
    key, title, subtitle = spec
    origin_x = 28 + index * 234
    spatial = rows[("3d", key)]
    planar = rows[("planar", key)]
    return (
        f'<g transform="translate({origin_x},{_CARD_Y})">'
        f'<rect width="{_CARD_WIDTH}" height="{_CARD_HEIGHT}" rx="10" fill="#fffdf8" '
        'stroke="#e7e5e4"/>'
        f"{_label(title, subtitle)}"
        f"{_stance(key)}"
        f"{_stat(188, f'3D nullity {spatial.nullity}')}"
        f"{_stat(212, f'Planar nullity {planar.nullity}')}"
        f"{_stat(236, f'Checks {spatial.redundant_checks}')}"
        f"{_stat(260, f'Channels {spatial.measured_channels}')}"
        "</g>"
    )


def _label(title: str, subtitle: str) -> str:
    return (
        f'<text x="16" y="32" fill="#1c1917" font-family="Georgia, serif" font-size="16">'
        f"{title}</text>"
        f'<text x="16" y="52" fill="#57534e" font-family="Georgia, serif" font-size="12">'
        f"{subtitle}</text>"
    )


def _stance(kind: str) -> str:
    lead = _foot(68, "#1e3a5f", "4")
    trail_stroke = "#9a3412" if kind == "one_foot_plate" else "#1e3a5f"
    trail_dash = ' stroke-dasharray="4 3"' if kind == "one_foot_plate" else ""
    trail = _foot(152, trail_stroke, "4", trail_dash)
    return (
        '<line x1="24" y1="156" x2="196" y2="156" stroke="#d6d3d1" stroke-width="2"/>'
        f"{lead}{trail}{_plates(kind)}"
    )


def _foot(center_x: int, stroke: str, width: str, dash: str = "") -> str:
    return (
        f'<ellipse cx="{center_x}" cy="132" rx="30" ry="14" fill="#fffdf8" '
        f'stroke="{stroke}" stroke-width="{width}"{dash}/>'
    )


def _plates(kind: str) -> str:
    if kind == "no_grf":
        return ""
    if kind == "single_plate":
        return _plate(40, 140)
    if kind == "dual_plate":
        return _plate(36, 64) + _plate(120, 64)
    return _plate(36, 64)


def _plate(x_px: int, width: int) -> str:
    return f'<rect x="{x_px}" y="156" width="{width}" height="12" rx="2" ' 'fill="#1e3a5f"/>'


def _stat(y_px: int, text: str) -> str:
    return (
        f'<text x="16" y="{y_px}" fill="#1c1917" font-family="Georgia, serif" '
        f'font-size="14">{text}</text>'
    )


def _footer() -> str:
    return (
        '<rect x="28" y="448" width="904" height="140" rx="10" fill="#fffdf8" '
        'stroke="#e7e5e4"/>'
        '<text x="48" y="486" fill="#1c1917" font-family="Georgia, serif" font-size="18">'
        "N_lower ⊕ N_upper</text>"
        '<text x="48" y="512" fill="#57534e" font-family="Georgia, serif" font-size="13">'
        "Disjoint Jacobian columns make the torque nullspace a direct sum.</text>"
        '<text x="48" y="534" fill="#57534e" font-family="Georgia, serif" font-size="13">'
        "Euclidean orthogonality is the wrong name: a coupled inertia inner product "
        "is not zero.</text>"
        '<rect x="48" y="552" width="160" height="20" rx="4" fill="#1e3a5f"/>'
        '<text x="56" y="566" fill="#fffdf8" font-family="Georgia, serif" font-size="12">'
        "N_lower columns 0-2</text>"
        '<rect x="228" y="552" width="160" height="20" rx="4" fill="#3f6212"/>'
        '<text x="236" y="566" fill="#fffdf8" font-family="Georgia, serif" font-size="12">'
        "N_upper columns 3-5</text>"
    )
