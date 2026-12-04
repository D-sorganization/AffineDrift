"""Design-by-contract helpers for the TGM review tools.

Inside AffineDrift the house implementation ``src.core.contracts.require`` is used. When this
package runs outside AffineDrift (the private working tree), a minimal stand-in with the same
signature is used instead. In both cases a violated precondition raises an exception that is a
subclass of ``ValueError``.
"""

from __future__ import annotations

from typing import Any

try:  # pragma: no cover - exercised only inside AffineDrift
    from src.core.contracts import PreconditionError, require
except ImportError:  # pragma: no cover - exercised in the private tree

    class PreconditionError(ValueError):  # type: ignore[no-redef]
        """Raised when a precondition is violated."""

    def require(condition: bool, message: str, value: Any = None) -> None:  # type: ignore[misc]
        """Raise PreconditionError with *message* when *condition* is false."""
        if not condition:
            detail = f" (got {value!r})" if value is not None else ""
            raise PreconditionError(f"pre-condition violated: {message}{detail}")


__all__ = ["PreconditionError", "require"]
