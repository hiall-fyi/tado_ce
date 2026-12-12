"""Protocols that let services read zone_id, zone_type and entity_type from entities without private attributes."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class TadoZoneEntity(Protocol):
    """Protocol for Tado entities scoped to a specific zone."""

    @property
    def zone_id(self) -> str:
        """Return the Tado zone ID as a string."""
        ...

    @property
    def zone_type(self) -> str:
        """Return the zone type: HEATING / AIR_CONDITIONING / HOT_WATER."""
        ...

    @property
    def entity_type(self) -> str:
        """Return the entity type tag, one of climate_heating, climate_ac or water_heater."""
        ...
