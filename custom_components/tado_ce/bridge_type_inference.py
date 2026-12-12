"""Bridge API field type inference engine: pure functions, zero HA dependency."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .bridge_discovery import DiscoveredField


@dataclass(frozen=True, slots=True)
class InferredMetadata:
    """Represent inferred HA metadata for an unknown field."""

    device_class: str | None = None
    state_class: str | None = None
    unit_of_measurement: str | None = None
    icon: str | None = None


_SCREAMING_RE = re.compile(r"^[A-Z][A-Z0-9_]+$")

_TEMP_KEYWORDS = frozenset({"temperature", "celsius"})


def _path_contains_temp_keyword(path: str) -> bool:
    lower = path.lower()
    return any(kw in lower for kw in _TEMP_KEYWORDS)


def _path_contains_timestamp(path: str) -> bool:
    return "timestamp" in path.lower()


def _screaming_to_title(value: str) -> str:
    return value.replace("_", " ").title()


def infer_metadata(field: DiscoveredField) -> InferredMetadata:
    """Infer HA metadata from field path and value type."""
    if field.value_type == "number" and _path_contains_temp_keyword(field.path):
        return InferredMetadata(
            device_class="temperature",
            state_class="measurement",
            unit_of_measurement="°C",
            icon="mdi:thermometer",
        )

    if _path_contains_timestamp(field.path):
        return InferredMetadata(
            device_class="timestamp",
            icon="mdi:clock-outline",
        )

    if field.value_type == "boolean":
        return InferredMetadata(icon="mdi:toggle-switch-outline")

    if field.value_type == "number":
        return InferredMetadata(
            state_class="measurement",
            icon="mdi:numeric",
        )

    return InferredMetadata(icon="mdi:text-short")


def format_display_value(value: object, value_type: str, path: str) -> str:
    """Format raw value for HA state display based on inferred type."""
    if value_type == "boolean":
        return "Yes" if value else "No"

    if value_type == "number":
        return str(value)

    str_val = str(value)
    if _SCREAMING_RE.match(str_val):
        return _screaming_to_title(str_val)

    return str_val
