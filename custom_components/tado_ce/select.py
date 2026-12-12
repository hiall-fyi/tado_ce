"""Tado CE select platform: presence mode, overlay mode, timer duration and heating circuit."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

import aiohttp
from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import slugify

from .climate_helpers import inject_heating_circuit, inject_presence_state
from .const import (
    DOMAIN,
    FORCEABLE_FETCH_HOME_STATE,
    OVERLAY_MODE_DEFAULT,
    OVERLAY_MODE_KEYS,
    TIMER_DURATION_DEFAULT,
    TIMER_DURATION_OPTIONS,
)
from .device_manager import get_hub_device_info, get_zone_device_info
from .entity_registry import ENTITY_REGISTRY, get_entity_category
from .error_dispatch import dispatch_to_service_call
from .exceptions import TadoAuthError, TadoBlockedError, TadoRateLimitError
from .helpers import async_trigger_immediate_refresh, resolve_home_presence
from .optimistic_helpers import (
    OptimisticUpdateResult,
    clear_optimistic_state,
    resolve_optimistic_update,
    set_optimistic_fields,
)
from .ratelimit import async_check_bootstrap_reserve_or_raise as _check_bootstrap_reserve_or_raise
from .zone_entity_adder import start_zone_entity_adder

if TYPE_CHECKING:
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import TadoConfigEntry, TadoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1


def _build_circuit_selects(
    coordinator: TadoDataUpdateCoordinator, zones_info: list[Any] | None, zone_ids: frozenset[str] | None,
) -> list[SelectEntity]:
    selects: list[SelectEntity] = []
    for zone in zones_info or []:
        if zone.get("type") != "HEATING" or (zone_ids is not None and str(zone.get("id")) not in zone_ids):
            continue
        selects.append(
            TadoHeatingCircuitSelect(
                coordinator,
                str(zone.get("id")),
                zone.get("name", f"Zone {zone.get('id')}"),
                zone.get("type"),
                coordinator.home_id,
            ),
        )
    return selects


async def _build_room_circuit_selects(
    hass: HomeAssistant, coordinator: TadoDataUpdateCoordinator, zone_ids: frozenset[str] | None,
) -> list[SelectEntity]:
    # Opt-in, and only when the home reports at least one boiler circuit.
    config_manager = coordinator.config_manager
    if config_manager is None or not config_manager.get_heating_circuit_enabled():
        return []
    if not ((coordinator.data or {}).get("heating_circuits") or {}).get("circuits"):
        return []
    zones_info = await hass.async_add_executor_job(coordinator.data_loader.load_zones_info_file)
    return _build_circuit_selects(coordinator, zones_info, zone_ids)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TadoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Tado CE select entities from a config entry."""
    _LOGGER.debug("Select: setup starting")
    coordinator = entry.runtime_data
    home_id = coordinator.home_id

    entities: list[SelectEntity] = [
        TadoPresenceModeSelect(coordinator, home_id),
        TadoOverlayModeSelect(coordinator, home_id),
        TadoTimerDurationSelect(coordinator, home_id),
    ]

    entities.extend(await _build_room_circuit_selects(hass, coordinator, None))

    start_zone_entity_adder(
        hass, entry, coordinator, async_add_entities, lambda ids: _build_room_circuit_selects(hass, coordinator, ids), "Select", entities,
    )

    if entities:
        async_add_entities(entities, True)
        _LOGGER.info(
            "Select: created %d select entity(ies)", len(entities),
        )



class TadoPresenceModeSelect(CoordinatorEntity["TadoDataUpdateCoordinator"], SelectEntity):
    """Select auto, home or away presence, where auto clears the lock so geofencing decides."""

    _attr_has_entity_name = True
    _attr_options: list[str] = ["auto", "home", "away"]
    _attr_translation_key = "presence_mode"

    def __init__(self, coordinator: TadoDataUpdateCoordinator, home_id: str) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["select_presence_mode"]
        self._entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix}"
        if _meta.translation_key is not None:
            self._attr_translation_key = _meta.translation_key
        self._attr_current_option = "auto"
        self._attr_device_info = get_hub_device_info(home_id)

        self._presence = "HOME"
        self._presence_locked = False

        self._optimistic_set_at: float | None = None
        self._optimistic_sequence: int | None = None
        self._expected_mode: str | None = None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes."""
        return {
            "presence": self._presence,
            "presence_locked": self._presence_locked,
            "automatic_geofencing": not self._presence_locked,
            "api_calls_per_change": 1,
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        self.update()
        self.async_write_ha_state()

    @callback
    def update(self) -> None:
        """Reconcile the resolved home presence with any in-flight optimistic write."""
        try:
            coord_data = self.coordinator.data or {}
            resolved = resolve_home_presence(coord_data, self.coordinator.last_zone_fetch_ts())
            if resolved is None:
                return

            api_presence, api_locked, _ = resolved

            if not api_locked:
                api_mode = "auto"
            elif api_presence == "HOME":
                api_mode = "home"
            else:
                api_mode = "away"

            result = resolve_optimistic_update(
                self,
                api_values={"mode": api_mode},
                entry_id=self._entry_id,
            )

            if result == OptimisticUpdateResult.PRESERVE_OPTIMISTIC:
                _LOGGER.debug(
                    "Select: presence mode holding optimistic %s, "
                    "cloud still reports %s",
                    self._expected_mode,
                    api_mode,
                )
                return

            self._presence = api_presence
            self._presence_locked = api_locked
            self._attr_current_option = api_mode

        except (AttributeError, TypeError, KeyError) as e:
            _LOGGER.warning(
                "Select: presence mode update failed (%s), keeping "
                "last known mode until the next poll",
                e,
            )

    async def async_select_option(self, option: str) -> None:
        """Apply a new presence mode (`auto` / `home` / `away`)."""
        await _check_bootstrap_reserve_or_raise(self.hass, "Presence Mode", coordinator=self.coordinator)

        old_mode = self._attr_current_option
        old_presence = self._presence
        old_locked = self._presence_locked

        self._attr_current_option = option

        if option == "auto":
            self._presence_locked = False
        else:
            self._presence_locked = True
            self._presence = option.upper()

        await set_optimistic_fields(
            self, self.coordinator,
            source="cloud",
            expected={"mode": option},
        )

        sequence = self._optimistic_sequence
        self.async_write_ha_state()

        option_lower = option.lower()
        from .api_client import raising_network_errors

        client = self.coordinator.api_client
        success = False
        reverted = False
        unknown_outcome = False
        try:
            with raising_network_errors():
                async with asyncio.timeout(10):
                    if option_lower == "auto":
                        success = bool(await client.delete_presence_lock())
                    else:
                        success = bool(await client.set_presence_lock(option.upper()))
        except (TimeoutError, aiohttp.ClientError):
            unknown_outcome = True
        except (TadoAuthError, TadoRateLimitError, TadoBlockedError) as err:
            # The finally below still restores the option before this error reaches the caller.
            dispatch_to_service_call(err, self.coordinator.config_entry, self.hass)
        finally:
            # A lost answer keeps the choice shown, the home state read below says what Tado holds.
            if not success and not unknown_outcome:
                reverted = self._revert_presence(sequence, old_mode, old_presence, old_locked)

        if success:
            _LOGGER.debug(
                "Select: set presence mode to %s", option,
            )
            # Inject home_state locally so the climate preset flips even when Home State Sync is off; auto passes no presence because HOME or AWAY is not known yet.
            if option == "auto":
                await inject_presence_state(self.coordinator, None, locked=False)
            else:
                await inject_presence_state(self.coordinator, option.upper(), locked=True)
            await async_trigger_immediate_refresh(
                self.hass, self.entity_id, f"presence_mode_{option}",
            )
        else:
            if unknown_outcome:
                _LOGGER.warning("Select: presence mode %s write got no answer from Tado, reading the home state from Tado", option)
                # Release the hold so the forced read decides even inside the optimistic window; the shown choice stays until it lands.
                if self._optimistic_sequence == sequence:
                    clear_optimistic_state(self)
                self.coordinator.request_forced_fetch(FORCEABLE_FETCH_HOME_STATE)
                await async_trigger_immediate_refresh(self.hass, self.entity_id, "write_unknown")
                raise HomeAssistantError(
                    "Tado did not answer the presence mode change",
                    translation_domain=DOMAIN,
                    translation_key="cloud_write_unknown",
                )
            _LOGGER.warning(
                "Select: presence mode %s write failed, %s",
                option,
                "reverted to previous mode" if reverted else "left to the latest poll",
            )
            raise HomeAssistantError(
                f"Set presence mode to {option} failed",
                translation_domain=DOMAIN,
                translation_key="presence_mode_set_failed",
                translation_placeholders={"option": option},
            )

    def _revert_presence(self, sequence: int | None, old_mode: str | None, old_presence: str, old_locked: bool) -> bool:
        if self._optimistic_sequence != sequence:
            return False
        self._attr_current_option = old_mode
        self._presence = old_presence
        self._presence_locked = old_locked
        clear_optimistic_state(self)
        self.async_write_ha_state()
        return True


class TadoOverlayModeSelect(CoordinatorEntity["TadoDataUpdateCoordinator"], SelectEntity):
    """Choose how long manual temperature changes stay in effect, stored locally with no API call."""

    _attr_has_entity_name = True
    _attr_options = list(OVERLAY_MODE_KEYS)
    _attr_translation_key = "overlay_mode"

    def __init__(self, coordinator: TadoDataUpdateCoordinator, home_id: str) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["select_overlay_mode"]
        self._entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix}"
        if _meta.translation_key is not None:
            self._attr_translation_key = _meta.translation_key
        self._attr_entity_category = get_entity_category(_meta)
        self._attr_current_option = OVERLAY_MODE_DEFAULT.lower()
        self._attr_device_info = get_hub_device_info(home_id)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes."""
        return {
            "description": "Controls how long a temperature change made from Home Assistant lasts",
            "manual_info": "Until you resume the schedule",
            "tado_mode_info": "Until the next automatic change in your Tado schedule",
            "timer_info": "For a set duration (see Timer Duration)",
            "api_calls_per_change": 0,
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        self.update()
        self.async_write_ha_state()

    @callback
    def update(self) -> None:
        """Read the cached overlay mode (set by previous user selections)."""
        try:
            overlay_mode = self.coordinator.overlay_mode or OVERLAY_MODE_DEFAULT
            key = overlay_mode.lower()
            self._attr_current_option = key if key in OVERLAY_MODE_KEYS else OVERLAY_MODE_DEFAULT.lower()
        except (AttributeError, TypeError) as e:
            _LOGGER.warning(
                "Select: overlay mode update failed (%s), keeping "
                "last known option until the next poll",
                e,
            )

    async def async_select_option(self, option: str) -> None:
        """Persist a new overlay mode locally."""
        api_mode = option.upper()
        self._attr_current_option = api_mode.lower()
        self.async_write_ha_state()

        success = self.coordinator.data_loader.save_overlay_mode(api_mode)

        if success:
            self.coordinator.overlay_mode = api_mode
            _LOGGER.debug(
                "Select: overlay mode set to %s (%s)", option, api_mode,
            )
        else:
            _LOGGER.warning(
                "Select: overlay mode persistence failed for %s, "
                "value applied in memory but won't survive a HA "
                "restart",
                option,
            )


class TadoTimerDurationSelect(CoordinatorEntity["TadoDataUpdateCoordinator"], SelectEntity):
    """Set the Timer overlay duration in minutes, used only when Overlay Mode is Timer."""

    _attr_has_entity_name = True
    _attr_options = TIMER_DURATION_OPTIONS
    _attr_translation_key = "timer_duration"

    def __init__(self, coordinator: TadoDataUpdateCoordinator, home_id: str) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["select_timer_duration"]
        self._entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix}"
        if _meta.translation_key is not None:
            self._attr_translation_key = _meta.translation_key
        self._attr_entity_category = get_entity_category(_meta)
        self._attr_current_option = str(TIMER_DURATION_DEFAULT)
        self._attr_device_info = get_hub_device_info(home_id)
        self._attr_unit_of_measurement = "min"

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes."""
        return {
            "description": "Duration for Timer overlay mode",
            "unit": "minutes",
            "api_calls_per_change": 0,
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        self.update()
        self.async_write_ha_state()

    @callback
    def update(self) -> None:
        """Read the cached timer duration (set by previous user selections)."""
        try:
            duration = self.coordinator.timer_duration or TIMER_DURATION_DEFAULT
            self._attr_current_option = str(duration)
        except (AttributeError, TypeError) as e:
            _LOGGER.warning(
                "Select: timer duration update failed (%s), keeping "
                "last known value until the next poll",
                e,
            )

    async def async_select_option(self, option: str) -> None:
        """Persist a new timer duration locally (no cloud call)."""
        self._attr_current_option = option
        self.async_write_ha_state()

        duration = int(option)
        success = self.coordinator.data_loader.save_timer_duration(duration)

        if success:
            self.coordinator.timer_duration = duration
            _LOGGER.debug(
                "Select: timer duration set to %s minutes", duration,
            )
        else:
            _LOGGER.warning(
                "Select: timer duration persistence failed for %s, "
                "value applied in memory but won't survive a HA "
                "restart",
                option,
            )


NO_HEATING_CIRCUIT_OPTION = "no_heating_circuit"


class TadoHeatingCircuitSelect(CoordinatorEntity["TadoDataUpdateCoordinator"], SelectEntity):
    """Assign a heating zone to a boiler circuit, keyed on the circuit number because the serial changes on a re-pair."""

    _attr_has_entity_name = True
    _attr_translation_key = "heating_circuit"

    def __init__(
        self,
        coordinator: TadoDataUpdateCoordinator,
        zone_id: str,
        zone_name: str,
        zone_type: str,
        home_id: str,
    ) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["select_heating_circuit"]
        self._zone_id = zone_id
        self._attr_unique_id = f"tado_ce_{home_id}_{zone_id}_{_meta.unique_id_suffix}"
        self._attr_entity_category = get_entity_category(_meta)
        self._attr_device_info = get_zone_device_info(zone_id, zone_name, zone_type, home_id)
        self._attr_options = [NO_HEATING_CIRCUIT_OPTION]
        self._attr_current_option = NO_HEATING_CIRCUIT_OPTION
        # Pin entity_id so HA 2026.6 does not double the slug on a zone and area with the same name.
        self.entity_id = f"select.{slugify(f'{zone_name} heating circuit')}"

    def _circuits(self) -> list[dict[str, Any]]:
        return ((self.coordinator.data or {}).get("heating_circuits") or {}).get("circuits") or []

    def _current_number(self) -> int | None:
        control = ((self.coordinator.data or {}).get("heating_circuit_control") or {}).get(
            self._zone_id,
        ) or {}
        return control.get("heatingCircuit")

    @callback
    def _handle_coordinator_update(self) -> None:
        self.update()
        self.async_write_ha_state()

    @callback
    def update(self) -> None:
        """Rebuild the options and current option, adding circuit_<n> for a live circuit number with no serial in the list."""
        circuits = self._circuits()
        by_number = {c.get("number"): c.get("driverShortSerialNo") for c in circuits}
        options = [NO_HEATING_CIRCUIT_OPTION]
        options.extend(str(c.get("driverShortSerialNo")) for c in circuits)

        number = self._current_number()
        if number is None:
            current = NO_HEATING_CIRCUIT_OPTION
        elif number in by_number:
            current = str(by_number[number])
        else:
            current = f"circuit_{number}"
            if current not in options:
                options.append(current)

        self._attr_options = options
        self._attr_current_option = current

    async def async_select_option(self, option: str) -> None:
        """Reassign this zone's circuit, keying the write on the stable number."""
        await _check_bootstrap_reserve_or_raise(
            self.hass, "Heating Circuit", coordinator=self.coordinator,
        )
        if option == NO_HEATING_CIRCUIT_OPTION:
            number: int | None = None
        elif option.startswith("circuit_"):
            number = int(option.split("_", 1)[1])
        else:
            by_serial = {
                str(c.get("driverShortSerialNo")): c.get("number") for c in self._circuits()
            }
            number = by_serial.get(option)

        self._attr_current_option = option
        self.async_write_ha_state()

        committed = False
        unknown_outcome = False
        try:
            committed = await self.coordinator.api_client.set_zone_heating_circuit(
                self._zone_id, number, raise_network_errors=True,
            )
        except (TimeoutError, aiohttp.ClientError):
            unknown_outcome = True
        except (TadoAuthError, TadoRateLimitError, TadoBlockedError) as err:
            # The finally below still restores the option before this error reaches the caller.
            dispatch_to_service_call(err, self.coordinator.config_entry, self.hass)
        finally:
            if not committed and not unknown_outcome:
                # Re-derive from the stored map, which a poll during the call may have refreshed.
                self.update()
                self.async_write_ha_state()
        if unknown_outcome:
            _LOGGER.warning("Select: heating circuit write for zone %s got no answer, reading the circuit from Tado", self._zone_id)
            self.coordinator.request_full_sync()
            await async_trigger_immediate_refresh(self.hass, self.entity_id, "write_unknown")
            raise HomeAssistantError(
                "Tado did not answer the heating circuit change",
                translation_domain=DOMAIN,
                translation_key="cloud_write_unknown",
            )
        if not committed:
            raise HomeAssistantError(
                "Tado cloud write failed",
                translation_domain=DOMAIN,
                translation_key="cloud_write_failed",
            )

        await inject_heating_circuit(self.coordinator, self._zone_id, number)
        self.update()
        self.async_write_ha_state()
        await async_trigger_immediate_refresh(self.hass, self.entity_id, "heating_circuit_change")
