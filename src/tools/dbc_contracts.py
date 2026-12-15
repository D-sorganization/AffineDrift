"""Design-by-Contract helpers for runtime validators (#5587).

Bare ``assert`` statements are stripped under ``python -O``. Runtime checks in
validators therefore call :func:`require` (precondition) or :func:`ensure`
(postcondition), which raise :class:`ContractError` and remain active in
optimised interpreters.
"""

from __future__ import annotations


class ContractError(ValueError):
    """A precondition or postcondition was violated by a runtime validator."""


def require(condition: bool, message: str) -> None:
    """Raise :class:`ContractError` when a precondition does not hold."""
    if not condition:
        raise ContractError(f"precondition violated: {message}")


def ensure(condition: bool, message: str) -> None:
    """Raise :class:`ContractError` when a postcondition does not hold."""
    if not condition:
        raise ContractError(f"postcondition violated: {message}")
