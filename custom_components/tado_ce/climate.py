"""Tado CE climate platform that creates one entity per heating or air conditioning zone."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from .climate_ac import TadoACClimate
from .climate_heating import TadoClimate
from .helpers import get_zone_states
from .zone_entity_adder import start_zone_entity_adder

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity import Entity
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import TadoConfigEntry, TadoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1


def _build_climates(coordinator: TadoDataUpdateCoordinator, zone_ids: frozenset[str] | None) -> list[Entity]:
    home_id = coordinator.home_id
    zones_info = coordinator.data.get("zones_info") or []
    zone_names = {str(z.get("id")): z.get("name", f"Zone {z.get('id')}") for z in zones_info}
    zone_types = {str(z.get("id")): z.get("type") or "" for z in zones_info}

    all_zone_caps = coordinator.data.get("zone_capabilities") or {}
    zone_caps: dict[str, dict[str, Any]] = {}
    for z in zones_info:
        zid = str(z.get("id"))
        ztype = z.get("type")
        if ztype == "AIR_CONDITIONING" and zid in all_zone_caps:
            zone_caps[zid] = {"type": ztype, "zone_capabilities": all_zone_caps[zid]}
        else:
            zone_caps[zid] = {"type": ztype, "capabilities": z.get("capabilities") or {}}

    climates: list[Entity] = []
    for zone_id in get_zone_states(coordinator.data):
        if zone_ids is not None and zone_id not in zone_ids:
            continue
        zone_type = zone_types.get(zone_id, "")
        zone_name = zone_names.get(zone_id, f"Zone {zone_id}")
        caps = zone_caps.get(zone_id, {})

        if zone_type == "HEATING":
            climates.append(TadoClimate(coordinator, zone_id, zone_name, home_id))
        elif zone_type == "AIR_CONDITIONING":
            climates.append(TadoACClimate(coordinator, zone_id, zone_name, caps, home_id))
    return climates


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TadoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Tado CE climate from a config entry."""
    coordinator = entry.runtime_data
    climates: list[Entity] = []
    first_build_failed = False
    try:
        climates = _build_climates(coordinator, None)
    except (KeyError, TypeError, AttributeError):
        first_build_failed = True
        _LOGGER.warning(
            "Climate: could not parse zone list from coordinator data, "
            "no climate entities created now, rooms are added by a later poll",
            exc_info=True,
        )

    async_add_entities(climates, True)
    _LOGGER.info("Climate: created %d climate entity(ies)", len(climates))
    start_zone_entity_adder(
        hass, entry, coordinator, async_add_entities, lambda ids: _build_climates(coordinator, ids), "Climate", climates,
        known_from_data=not first_build_failed,
    )
