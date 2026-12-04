"""The GRF drift figure legend uses the canonical baseline names.

The chapter text names the zero-velocity/zero-control baseline ZVBL and the
control-preserved velocity reset ZVCP. The embedded figure used to label that
baseline ZVCF, which now means the control increment λ − λ_ZTCF.
"""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

FIGURE = (
    Path(__file__).resolve().parents[1]
    / "articles/proximal_distal_energy_transfer/figures/fig_grf_drift_components.pdf"
)


def test_grf_drift_figure_legend_uses_zvbl_and_zvcp() -> None:
    text = PdfReader(FIGURE).pages[0].extract_text() or ""
    assert "ZVBL" in text
    assert "ZVCP" in text
    assert "ZVCF" not in text
    assert "Zero-Velocity Control-Preserved" not in text
