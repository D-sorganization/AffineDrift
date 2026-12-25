"""Strict ``draft``/``listing`` boolean spellings for Quarto metadata (#6310)."""

from __future__ import annotations

from typing import Any, Final

import yaml

__all__ = ["reject_noncanonical_bool_spellings"]

_BOOL_FLAGS: Final = ("draft", "listing")
_CANONICAL_BOOL_SPELLINGS: Final = ("true", "false")
_QUOTED_STYLES: Final = ("'", '"')
_BOOL_TAG: Final = "tag:yaml.org,2002:bool"
_STR_TAG: Final = "tag:yaml.org,2002:str"
_MERGE_TAG: Final = "tag:yaml.org,2002:merge"
_NON_SPECIFIC_TAG: Final = "!"


class _NonSpecificTagLoader(yaml.SafeLoader):
    """Compose ``! true`` as the string the YAML specification says it is.

    PyYAML resolves a plain scalar tagged ``!`` as if it were untagged, so
    the composed node cannot show the tag; only the parse event can. Just the
    bool resolution is corrected, so ``! <<`` stays visible as a merge key.
    """

    def compose_scalar_node(self, anchor: Any) -> yaml.ScalarNode:
        """Return the scalar node, tagged ``str`` for a ``!``-tagged bool."""
        events: Any = self  # PyYAML's stubs leave peek_event untyped
        event_tag = events.peek_event().tag
        node = super().compose_scalar_node(anchor)
        if event_tag == _NON_SPECIFIC_TAG and node.tag == _BOOL_TAG:
            node.tag = _STR_TAG
        return node


def _reject_noncanonical_value(flag: str, value_node: yaml.Node) -> None:
    """Raise ``ValueError`` unless ``value_node`` is a plain ``true``/``false``."""
    if not isinstance(value_node, yaml.ScalarNode):
        raise ValueError(f"{flag}: boolean must be unquoted true/false, got a list/mapping value")
    spelling = value_node.value
    if value_node.style in _QUOTED_STYLES:
        raise ValueError(
            f"{flag}: quoted boolean {spelling!r} is not accepted; " "use unquoted true/false"
        )
    if value_node.style is not None:
        raise ValueError(f"{flag}: block scalar is not accepted; use unquoted true/false")
    if spelling not in _CANONICAL_BOOL_SPELLINGS:
        raise ValueError(f"{flag}: boolean {spelling!r} is not accepted; use unquoted true/false")
    if value_node.tag != _BOOL_TAG:
        raise ValueError(f"{flag}: non-bool tag is not accepted; use unquoted true/false")


def reject_noncanonical_bool_spellings(block_text: str) -> None:
    """Reject every ``draft``/``listing`` value not spelled ``true``/``false``.

    Raises:
        ValueError: a flag is quoted, a block scalar, explicitly tagged
            as a non-bool (``!!str`` or the non-specific ``!``),
            non-canonical, null, or a list/mapping; or the mapping uses a
            ``<<`` merge key. An explicit ``!!bool`` tag is accepted.
    """
    try:
        node = yaml.compose(block_text, Loader=_NonSpecificTagLoader)
    except RecursionError as exc:
        raise ValueError(
            "frontmatter draft/listing boolean check failed: nesting too deep"
        ) from exc
    except yaml.YAMLError:
        return
    if not isinstance(node, yaml.MappingNode):
        return
    for key_node, value_node in node.value:
        if key_node.tag == _MERGE_TAG:
            raise ValueError(
                "frontmatter '<<' merge key is not accepted; write draft/listing directly"
            )
        if not isinstance(key_node, yaml.ScalarNode) or key_node.value not in _BOOL_FLAGS:
            continue
        _reject_noncanonical_value(key_node.value, value_node)
