"""Deterministic #5122 figure: ZTCF+ZVCF decomposition and null space."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.affine_control.ztcf_zvcf_nullspace import (  # noqa: E402 -- sys.path bootstrap above for script execution
    DynamicsStateInputs,
    verify_additive_decomposition,
    ztcf,
)

GRAVITY_M_S2 = 9.81


def _fixture() -> DynamicsStateInputs:
    q = np.array([0.45, -0.85], dtype=np.float64)
    c2 = np.cos(q[1])
    f = lambda xs: np.array(xs, dtype=np.float64)  # noqa: E731 -- concise fixture array alias
    return DynamicsStateInputs(
        q=q,
        v=f([1.80, -1.10]),
        u=f([12.5, -4.2]),
        M=np.array([[2.40 + 0.60 * c2, 0.75 + 0.30 * c2], [0.75 + 0.30 * c2, 0.95]]),
        B=np.eye(2, dtype=np.float64),
        J=f([[1.20 * np.cos(q[0]), 0.65 * np.cos(q[0] + q[1])]]),
        J_dot_v=f([-0.42]),
        C_v=f([-0.55, 0.38]),
        g=f([GRAVITY_M_S2 * 1.4, GRAVITY_M_S2 * 0.45]),
        k=f([1.25, -0.60]),
        D_v=f([0.32, -0.18]),
        p=f([2.10, 0.85]),
        eps=0.0,
    )


def render_decomposition_figure(inputs: DynamicsStateInputs, output_path: Path) -> Path:
    """Render decomposition + null-space panels to a deterministic PNG."""
    report = verify_additive_decomposition(inputs)
    series = {
        "ztcf": ztcf(np.concatenate([inputs.q, inputs.v]), inputs),
        "a_ctrl": report.a_ctrl,
        "total": report.a_total,
    }
    P_N = inputs.projector
    j_row = inputs.J[0] if inputs.J.shape[0] else np.zeros(inputs.v.shape[0])
    coords = np.concatenate([*series.values(), P_N.ravel(), j_row])
    if not np.all(np.isfinite(coords)):
        raise RuntimeError("non-finite visual coordinates")
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.5))
    panels = [(axes[0], series), (axes[1], {"J row": j_row, "a_ctrl": series["a_ctrl"]})]
    for ax, vecs in panels:
        for label, vec in vecs.items():
            ax.quiver(0, 0, vec[0], vec[1], angles="xy", scale_units="xy", scale=1, label=label)
        ax.set_aspect("equal")
        ax.grid(True)
        ax.legend()
    axes[0].set_title("ZTCF + Control-Only ZVCF = Total")
    axes[1].set_title("Null Space Orthogonal to im(J^T)")
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=100)
    plt.close(fig)
    if not output_path.is_file() or output_path.stat().st_size <= 1024:
        raise RuntimeError("figure output is empty or too small")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("ztcf_zvcf_nullspace_5122.png"))
    args = parser.parse_args()
    render_decomposition_figure(_fixture(), output_path=args.output)


if __name__ == "__main__":
    main()
