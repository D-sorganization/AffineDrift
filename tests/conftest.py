"""Shared pytest fixtures and configuration.

Top-level conftest also enforces thread-safety env vars and disables real
network calls for unit-marked tests. See FLEET_TESTING_STANDARDS.md §5.
"""

from __future__ import annotations

import os
import shutil
import socket
from pathlib import Path

# C-extension thread safety. Many "xdist worker crashed" failures come from
# MKL/OpenBLAS forking under xdist. Pin to single-threaded for tests.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

# matplotlib headless backend, set before any matplotlib import.
os.environ.setdefault("MPLBACKEND", "Agg")

# Qt headless backend, for repos that import PyQt/PySide indirectly.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Pin pytest-qt to the binding this repo actually installs (PyQt6). Without
# this, pytest-qt's autodetection probes bindings in a fixed order and only
# catches ModuleNotFoundError, not ImportError; a broken/absent PySide6 DLL
# on the host (common on Windows, unrelated to this repo) crashes
# pytest_configure with an uncaught INTERNALERROR before any test runs.
os.environ.setdefault("PYTEST_QT_API", "pyqt6")

from collections.abc import (  # noqa: E402 -- reason: thread-safety env vars must be set before these heavy imports
    Callable,
    Generator,
)

import pytest  # noqa: E402 -- reason: thread-safety env vars must be set before these heavy imports

from src.core.contracts import (  # noqa: E402 -- reason: thread-safety env vars must be set before these heavy imports
    ContractLevel,
    get_contract_level,
    set_contract_level,
)

# A genuinely public IPv4 address, used to stub DNS in offline tests.
#
# Do NOT "improve" this to a TEST-NET documentation range (192.0.2.x,
# 198.51.100.x, 203.0.113.x): Python's ``ipaddress`` module classifies all
# three as private, so an SSRF guard that rejects private addresses would
# reject the stub too and the tests would fail exactly as they do offline.
PUBLIC_STUB_IP = "93.184.216.34"


@pytest.fixture
def trust_generation_root(tmp_path: Path) -> Path:
    """Copy real generator inputs while keeping output writes out of the checkout."""
    source_root = Path(__file__).resolve().parent.parent
    for relative in (
        "data/trust/claim_registry.json",
        "data/research_protocols/public_summary.json",
        "tests/fixtures/companion/manifest_v1_0_0_authoritative.json",
        "data/trust/proximal_distal_falsification_atlas.json",
        "schemas/evidence-presentation-v1.schema.json",
        "schemas/research-artifact-release-v1.schema.json",
    ):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_root / relative, target)
    return tmp_path


@pytest.fixture
def dns_stub(monkeypatch: pytest.MonkeyPatch) -> Callable[[str | BaseException], None]:
    """Pin ``socket.getaddrinfo`` to a fixed answer for the duration of a test.

    Call the returned installer with an IP string to make every hostname
    resolve to it, or with an exception instance (typically
    ``socket.gaierror``) to simulate resolution failure.

    SSRF guards such as ``src.tools.verify_images.is_safe_url`` resolve the
    hostname before any HTTP call, so patching ``requests`` alone does not make
    a test hermetic — the guard still hits real DNS and fails closed whenever
    the machine is offline or the network restricts lookups.
    """

    def _install(answer: str | BaseException) -> None:
        def _resolve(
            *_args: object, **_kwargs: object
        ) -> list[tuple[int, int, int, str, tuple[str, int] | tuple[str, int, int, int]]]:
            if isinstance(answer, BaseException):
                raise answer
            if ":" in answer:
                return [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", (answer, 0, 0, 0))]
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (answer, 0))]

        monkeypatch.setattr(socket, "getaddrinfo", _resolve)

    return _install


@pytest.fixture
def stub_public_dns(dns_stub: Callable[[str | BaseException], None]) -> str:
    """Resolve every hostname to a fixed public address, and return it.

    Use in tests that mock HTTP but still cross an SSRF guard, so the guard
    admits the URL regardless of whether the machine has working DNS.
    """
    dns_stub(PUBLIC_STUB_IP)
    return PUBLIC_STUB_IP


@pytest.fixture
def capture_plot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[Callable[[Callable[[Path], None]], object], None, None]:
    """Inspect exactly the figure saved by each builder; clean up only those figures.

    The builder is called with a file path and must save and close exactly one
    figure, so a test compares the artists of the committed generator rather
    than a re-drawn copy. Shared by the DCR and core-theory figure rigor suites.
    """
    import matplotlib.pyplot as plt
    from matplotlib.figure import Figure

    figures: list[Figure] = []
    original_close = plt.close

    def capture_close(figure: Figure | str | int | None = None) -> None:
        if isinstance(figure, Figure):
            figures.append(figure)
        else:
            original_close(figure)

    def build(builder: Callable[[Path], None]) -> Figure:
        before = len(figures)
        builder(tmp_path / f"{builder.__name__}.svg")
        assert len(figures) == before + 1, "Builder must save and close exactly one figure"
        return figures[-1]

    monkeypatch.setattr(plt, "close", capture_close)
    try:
        yield build
    finally:
        for figure in figures:
            original_close(figure)


@pytest.fixture(autouse=True)
def _enforce_contracts() -> Generator[None, None, None]:
    """Ensure all tests run with contracts enforced, then restore.

    This is the canonical location for this fixture. Previously it was
    duplicated in ``tests/test_properties.py`` and
    ``tests/unit/test_contracts.py`` (issue #1251).
    """
    original = get_contract_level()
    set_contract_level(ContractLevel.ENFORCE)
    yield
    set_contract_level(original)


@pytest.fixture(autouse=True)
def _no_real_network_in_unit_lane(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Block real outbound HTTP from unit-marked tests by default.

    See FLEET_TESTING_STANDARDS.md §5. Tests that legitimately need network
    must be marked ``requires_network`` (and typically ``slow``).
    """
    if "unit" not in request.keywords:
        return

    def _refuse(*_a: object, **_kw: object) -> None:
        raise RuntimeError(
            "Unit test made a real network call. Mock with `responses` or "
            "`pytest-httpx`, or mark the test `@pytest.mark.requires_network`."
        )

    for module in ("httpx", "requests", "urllib.request"):
        try:
            mod = __import__(module, fromlist=["*"])
            for attr in ("get", "post", "put", "delete", "request"):
                if hasattr(mod, attr):
                    monkeypatch.setattr(mod, attr, _refuse, raising=False)
        except ImportError:
            pass


def pytest_collection_finish(session: pytest.Session) -> None:
    """Pre-warm Hypothesis's local-constants scan once per (xdist) process.

    Hypothesis scans every imported local module for literals on the first
    draw and bills that scan to the draw's timing. On Windows the scan is
    slow (its site-packages fast path only matches ``/`` separators), so the
    first ``@given`` test in each worker failed ``HealthCheck.too_slow``
    intermittently. Paying the cost here, after collection has imported the
    test modules, keeps the health check meaningful for the tests themselves.
    See tests/test_hypothesis_warmup.py.
    """
    try:
        from hypothesis.internal.conjecture.providers import _get_local_constants
    except ImportError:  # Hypothesis absent, or a version without the scan.
        return
    _get_local_constants()
