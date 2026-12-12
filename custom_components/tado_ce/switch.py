"""Switch platform: per-zone Early Start, per-device Child Lock and the hub Quota Reserve toggle."""
from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any

import aiohttp
from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .climate_helpers import inject_child_lock, inject_early_start
from .config_manager import DEFAULT_QUOTA_RESERVE_ENABLED
from .const import DOMAIN
from .device_manager import get_hub_device_info, get_zone_device_info
from .entity_registry import ENTITY_REGISTRY, get_entity_category
from .error_dispatch import dispatch_to_service_call
from .exceptions import TadoAuthError, TadoBlockedError, TadoRateLimitError
from .helpers import PerEntityAvailabilityMixin, async_trigger_immediate_refresh, mask_serial
from .optimistic_helpers import OptimisticUpdateResult, clear_optimistic_state, resolve_optimistic_update
from .ratelimit import async_check_bootstrap_reserve_or_raise as _check_bootstrap_reserve_or_raise
from .write_optimizer import DeviceOperation
from .zone_entity_adder import start_zone_entity_adder

if TYPE_CHECKING:
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import TadoConfigEntry, TadoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1


def _dispatch_queue_error(coordinator: TadoDataUpdateCoordinator, operation: DeviceOperation) -> None:
    if operation.error is not None:
        dispatch_to_service_call(operation.error, coordinator.config_entry, coordinator.hass)


def _build_zone_switches(
    coordinator: TadoDataUpdateCoordinator,
    zones_info: list[Any] | None,
    zone_ids: frozenset[str] | None,
    child_lock_serials: dict[str, str],
) -> list[SwitchEntity]:
    home_id = coordinator.home_id
    early_start_cache = coordinator.data_loader.get_cached("early_start")
    switches: list[SwitchEntity] = []
    for zone in zones_info or []:
        zone_id = str(zone.get("id"))
        if zone_ids is not None and zone_id not in zone_ids:
            continue
        zone_name = zone.get("name", f"Zone {zone.get('id')}")
        zone_type = zone.get("type")

        if zone_type == "HEATING":
            early_start = zone.get("earlyStart") or {}
            if early_start.get("supported", True):
                stored = (early_start_cache if isinstance(early_start_cache, dict) else {}).get(zone_id)
                switches.append(
                    TadoEarlyStartSwitch(
                        coordinator,
                        zone_id,
                        zone_name,
                        zone_type,
                        bool(stored["enabled"]) if isinstance(stored, dict) and "enabled" in stored else None,
                        home_id,
                    ),
                )

        # `devices` can be null on a fresh zone.
        for device in zone.get("devices") or []:
            if "childLockEnabled" in device:
                serial = device.get("shortSerialNo")
                if serial and serial in child_lock_serials:
                    continue
                if serial:
                    child_lock_serials[serial] = zone_id
                device_type = device.get("deviceType", "unknown")
                switches.append(
                    TadoChildLockSwitch(
                        coordinator,
                        zone_id,
                        serial,
                        zone_name,
                        zone_type,
                        device_type,
                        device.get("childLockEnabled", False),
                        zones_info or [],
                        home_id,
                    ),
                )
    return switches


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TadoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Tado CE switches from a config entry."""
    _LOGGER.debug("Switch: setup starting")
    coordinator = entry.runtime_data
    data_loader = coordinator.data_loader
    home_id = coordinator.home_id
    zones_info = await hass.async_add_executor_job(data_loader.load_zones_info_file)

    child_lock_serials: dict[str, str] = {}
    switches = _build_zone_switches(coordinator, zones_info, None, child_lock_serials)

    def build_room_switches(zone_ids: frozenset[str]) -> list[SwitchEntity]:
        pending = dict(child_lock_serials)
        room_switches = _build_zone_switches(coordinator, data_loader.load_zones_info_file(), zone_ids, pending)
        child_lock_serials.update(pending)
        return room_switches

    def forget_room_serials(zone_id: str) -> None:
        for serial in [s for s, z in child_lock_serials.items() if z == zone_id]:
            del child_lock_serials[serial]

    start_zone_entity_adder(
        hass, entry, coordinator, async_add_entities, build_room_switches, "Switch", switches, on_forget=forget_room_serials,
    )

    if switches:
        async_add_entities(switches, True)
        _LOGGER.info(
            "Switch: created %d zone / device switch(es)", len(switches),
        )
    else:
        _LOGGER.debug(
            "Switch: no zone / device switches created, device "
            "controls are disabled in config",
        )

    # The hub toggle is added whether or not device controls are on, so Quota Reserve can always be flipped.
    hub_switches: list[SwitchEntity] = [
        TadoHubToggleSwitch(
            coordinator, home_id, "switch_quota_reserve", "quota_reserve_enabled",
            DEFAULT_QUOTA_RESERVE_ENABLED,
        ),
    ]
    async_add_entities(hub_switches, True)


class TadoEarlyStartSwitch(CoordinatorEntity["TadoDataUpdateCoordinator"], SwitchEntity):
    """Toggle Tado's per-zone Early Start preheat, shown from the stored value read once per room."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TadoDataUpdateCoordinator,
        zone_id: str,
        zone_name: str,
        zone_type: str,
        initial_state: bool | None,
        home_id: str,
    ) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["switch_early_start"]
        self._zone_id = zone_id
        self._zone_name = zone_name
        self._zone_type = zone_type
        self._entry_id = coordinator.config_entry.entry_id

        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_entity_category = get_entity_category(_meta)
        self._attr_is_on = initial_state
        self._attr_device_info = get_zone_device_info(zone_id, zone_name, zone_type, home_id)

        self._optimistic_set_at: float | None = None
        self._rollback_is_on: bool | None = initial_state

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes."""
        return {
            "zone_id": self._zone_id,
            "zone": self._zone_name,
            "description": "Pre-heats the room to reach target temperature on time",
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        self.update()
        self.async_write_ha_state()

    @callback
    def update(self) -> None:
        """Hold the optimistic value during its window; otherwise show the stored value."""
        result = resolve_optimistic_update(
            self,
            api_values={},
            entry_id=self._entry_id,
        )
        if result == OptimisticUpdateResult.PRESERVE_OPTIMISTIC:
            _LOGGER.debug(
                "Switch: zone %s Early Start holding optimistic "
                "state, still inside the protection window",
                self._zone_name,
            )
            return
        entry = ((self.coordinator.data or {}).get("early_start") or {}).get(self._zone_id)
        if isinstance(entry, dict) and "enabled" in entry:
            self._attr_is_on = bool(entry["enabled"])

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable Early Start for this zone."""
        await _check_bootstrap_reserve_or_raise(self.hass, f"Early Start {self._zone_name}", coordinator=self.coordinator)

        old_is_on = self._rollback_target()

        self._attr_is_on = True
        self._optimistic_set_at = time.monotonic()
        self.async_write_ha_state()

        unknown_outcome = False

        async def _execute() -> bool:
            nonlocal unknown_outcome
            try:
                return await self._async_set_early_start(True)
            except (TimeoutError, aiohttp.ClientError):
                unknown_outcome = True
                return False

        operation = DeviceOperation(
            device_serial=self._zone_id,
            operation_name="early_start_on",
            callback=_execute,
            entity_id=self.entity_id,
            user_initiated=True,
        )
        accepted, done = await self.coordinator.device_sync_queue.enqueue(operation)
        if not accepted:
            _LOGGER.warning(
                "Switch: zone %s Early Start ON rejected, device "
                "sync queue full, will retry next time",
                self._zone_name,
            )
            self._attr_is_on = old_is_on
            clear_optimistic_state(self)
            self.async_write_ha_state()
            raise HomeAssistantError(
                f"Early Start {self._zone_name}: device sync queue full",
                translation_domain=DOMAIN,
                translation_key="early_start_queue_full",
                translation_placeholders={"zone_name": self._zone_name},
            )

        await async_trigger_immediate_refresh(self.hass, self.entity_id, "early_start_on")

        # A failed queued write rolls the optimistic value back, because the next refresh may itself be rate-limited.
        if not await done:
            if unknown_outcome:
                await self._async_raise_write_unknown()
            _LOGGER.warning(
                "Switch: zone %s Early Start ON write failed, "
                "reverted UI to previous state",
                self._zone_name,
            )
            self._revert_to_accepted()
            _dispatch_queue_error(self.coordinator, operation)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable Early Start for this zone."""
        await _check_bootstrap_reserve_or_raise(self.hass, f"Early Start {self._zone_name}", coordinator=self.coordinator)

        old_is_on = self._rollback_target()

        self._attr_is_on = False
        self._optimistic_set_at = time.monotonic()
        self.async_write_ha_state()

        unknown_outcome = False

        async def _execute() -> bool:
            nonlocal unknown_outcome
            try:
                return await self._async_set_early_start(False)
            except (TimeoutError, aiohttp.ClientError):
                unknown_outcome = True
                return False

        operation = DeviceOperation(
            device_serial=self._zone_id,
            operation_name="early_start_off",
            callback=_execute,
            entity_id=self.entity_id,
            user_initiated=True,
        )
        accepted, done = await self.coordinator.device_sync_queue.enqueue(operation)
        if not accepted:
            _LOGGER.warning(
                "Switch: zone %s Early Start OFF rejected, device "
                "sync queue full, will retry next time",
                self._zone_name,
            )
            self._attr_is_on = old_is_on
            clear_optimistic_state(self)
            self.async_write_ha_state()
            raise HomeAssistantError(
                f"Early Start {self._zone_name}: device sync queue full",
                translation_domain=DOMAIN,
                translation_key="early_start_queue_full",
                translation_placeholders={"zone_name": self._zone_name},
            )

        await async_trigger_immediate_refresh(self.hass, self.entity_id, "early_start_off")

        if not await done:
            if unknown_outcome:
                await self._async_raise_write_unknown()
            _LOGGER.warning(
                "Switch: zone %s Early Start OFF write failed, "
                "reverted UI to previous state",
                self._zone_name,
            )
            self._revert_to_accepted()
            _dispatch_queue_error(self.coordinator, operation)

    def _rollback_target(self) -> bool | None:
        # While a burst of taps is in flight the state from before the burst is kept, so a failed write puts that back.
        if self._optimistic_set_at is None:
            self._rollback_is_on = self._attr_is_on
        return self._rollback_is_on

    def _revert_to_accepted(self) -> None:
        self._attr_is_on = self._rollback_is_on
        clear_optimistic_state(self)
        self.async_write_ha_state()

    async def _async_set_early_start(self, enabled: bool) -> bool:
        client = self.coordinator.api_client

        endpoint = f"zones/{self._zone_id}/earlyStart"
        result = await client.api_call(endpoint, method="PUT", data={"enabled": enabled}, raise_network_errors=True)

        if result is not None:
            await inject_early_start(self.coordinator, self._zone_id, enabled)
            state_str = "enabled" if enabled else "disabled"
            _LOGGER.debug(
                "Switch: zone %s Early Start %s", self._zone_name, state_str,
            )
            self._attr_is_on = enabled
            self._rollback_is_on = enabled
            self.async_write_ha_state()
            return True

        _LOGGER.warning(
            "Switch: zone %s Early Start write failed, keeping "
            "previous state",
            self._zone_name,
        )
        return False

    async def _async_raise_write_unknown(self) -> None:
        _LOGGER.warning(
            "Switch: zone %s Early Start write got no answer, reading the zone from Tado",
            self._zone_name,
        )
        self._revert_to_accepted()
        zones_info = (self.coordinator.data or {}).get("zones_info")
        if isinstance(zones_info, list):
            try:
                await self.coordinator.api_client._sync_early_start(zones_info, force_zone_ids={self._zone_id})
            except (TadoAuthError, TadoRateLimitError, TadoBlockedError) as err:
                dispatch_to_service_call(err, self.coordinator.config_entry, self.hass)
            held = self.coordinator.data_loader.get_cached("early_start")
            entry = held.get(self._zone_id) if isinstance(held, dict) else None
            if isinstance(entry, dict) and "enabled" in entry:
                await inject_early_start(self.coordinator, self._zone_id, bool(entry["enabled"]))
                self._attr_is_on = self._rollback_is_on = bool(entry["enabled"])
                self.async_write_ha_state()
        await async_trigger_immediate_refresh(self.hass, self.entity_id, "write_unknown")
        raise HomeAssistantError(
            f"Early Start {self._zone_name}: Tado did not answer",
            translation_domain=DOMAIN,
            translation_key="cloud_write_unknown",
        )




class TadoChildLockSwitch(PerEntityAvailabilityMixin, CoordinatorEntity["TadoDataUpdateCoordinator"], SwitchEntity):
    """Toggle child lock on a single Tado device, written through the device-sync queue."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TadoDataUpdateCoordinator,
        zone_id: str,
        serial: str,
        zone_name: str,
        zone_type: str,
        device_type: str,
        initial_state: bool,
        zones_info: list[Any],
        home_id: str,
    ) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["switch_child_lock"]
        self._zone_id = zone_id
        self._serial = serial
        self._zone_name = zone_name
        self._zone_type = zone_type
        self._device_type = device_type
        self._entry_id = coordinator.config_entry.entry_id

        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix.format(serial=serial)}"
        self._attr_entity_category = get_entity_category(_meta)
        self._attr_is_on = initial_state
        self._data_present = True
        self._attr_device_info = get_zone_device_info(zone_id, zone_name, zone_type, home_id)

        self._optimistic_set_at: float | None = None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes."""
        return {
            "serial": self._serial,
            "device_type": self._device_type,
            "zone": self._zone_name,
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        self.update()
        self.async_write_ha_state()

    @callback
    def update(self) -> None:
        """Pick up the cloud's `childLockEnabled` for this device, respecting optimistic writes."""
        result = resolve_optimistic_update(
            self,
            api_values={},
            entry_id=self._entry_id,
        )
        if result == OptimisticUpdateResult.PRESERVE_OPTIMISTIC:
            _LOGGER.debug(
                "Switch: zone %s child lock (%s) holding optimistic "
                "state, still inside the protection window",
                self._zone_name, mask_serial(self._serial),
            )
            return

        try:
            zones_info = (self.coordinator.data or {}).get("zones_info")

            if zones_info:
                for zone in zones_info:
                    for device in zone.get("devices") or []:
                        if device.get("shortSerialNo") == self._serial:
                            if "childLockEnabled" in device:
                                self._attr_is_on = device.get("childLockEnabled", False)
                                self._data_present = True
                                return

            # A device serial or childLockEnabled field that is gone makes the entity unavailable and drops the last-known state.
            self._attr_is_on = None
            self._data_present = False
        except Exception:
            # Broad on purpose: one entity failing must not make the other entities of the platform unavailable, the next update retries.
            _LOGGER.debug(
                "Switch: zone %s child lock (%s) update failed, "
                "marking unavailable until the next poll",
                self._zone_name, mask_serial(self._serial),
                exc_info=True,
            )
            self._attr_is_on = None
            self._data_present = False

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Engage child lock on this device."""
        await _check_bootstrap_reserve_or_raise(self.hass, f"Child Lock {self._zone_name}", coordinator=self.coordinator)

        old_is_on = self._attr_is_on

        self._attr_is_on = True
        set_at = self._optimistic_set_at = time.monotonic()
        self.async_write_ha_state()

        unknown_outcome = False

        async def _execute() -> bool:
            nonlocal unknown_outcome
            try:
                return await self._async_set_child_lock(True)
            except (TimeoutError, aiohttp.ClientError):
                unknown_outcome = True
                return False

        operation = DeviceOperation(
            device_serial=self._serial,
            operation_name="child_lock_on",
            callback=_execute,
            entity_id=self.entity_id,
            user_initiated=True,
        )
        accepted, done = await self.coordinator.device_sync_queue.enqueue(operation)
        if not accepted:
            _LOGGER.warning(
                "Switch: zone %s child lock (%s) ON rejected, "
                "device sync queue full, will retry next time",
                self._zone_name, mask_serial(self._serial),
            )
            self._attr_is_on = old_is_on
            clear_optimistic_state(self)
            self.async_write_ha_state()
            raise HomeAssistantError(
                f"Child Lock {self._zone_name}: device sync queue full",
                translation_domain=DOMAIN,
                translation_key="child_lock_queue_full",
                translation_placeholders={"zone_name": self._zone_name},
            )

        await async_trigger_immediate_refresh(self.hass, self.entity_id, "child_lock_on")

        if not await done:
            if unknown_outcome:
                await self._async_raise_write_unknown(set_at)
            _LOGGER.warning(
                "Switch: zone %s child lock (%s) ON write failed, "
                "reverted UI to previous state",
                self._zone_name, mask_serial(self._serial),
            )
            self._revert_unless_superseded(old_is_on, set_at)
            _dispatch_queue_error(self.coordinator, operation)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Release child lock on this device."""
        await _check_bootstrap_reserve_or_raise(self.hass, f"Child Lock {self._zone_name}", coordinator=self.coordinator)

        old_is_on = self._attr_is_on

        self._attr_is_on = False
        set_at = self._optimistic_set_at = time.monotonic()
        self.async_write_ha_state()

        unknown_outcome = False

        async def _execute() -> bool:
            nonlocal unknown_outcome
            try:
                return await self._async_set_child_lock(False)
            except (TimeoutError, aiohttp.ClientError):
                unknown_outcome = True
                return False

        operation = DeviceOperation(
            device_serial=self._serial,
            operation_name="child_lock_off",
            callback=_execute,
            entity_id=self.entity_id,
            user_initiated=True,
        )
        accepted, done = await self.coordinator.device_sync_queue.enqueue(operation)
        if not accepted:
            _LOGGER.warning(
                "Switch: zone %s child lock (%s) OFF rejected, "
                "device sync queue full, will retry next time",
                self._zone_name, mask_serial(self._serial),
            )
            self._attr_is_on = old_is_on
            clear_optimistic_state(self)
            self.async_write_ha_state()
            raise HomeAssistantError(
                f"Child Lock {self._zone_name}: device sync queue full",
                translation_domain=DOMAIN,
                translation_key="child_lock_queue_full",
                translation_placeholders={"zone_name": self._zone_name},
            )

        await async_trigger_immediate_refresh(self.hass, self.entity_id, "child_lock_off")

        if not await done:
            if unknown_outcome:
                await self._async_raise_write_unknown(set_at)
            _LOGGER.warning(
                "Switch: zone %s child lock (%s) OFF write failed, "
                "reverted UI to previous state",
                self._zone_name, mask_serial(self._serial),
            )
            self._revert_unless_superseded(old_is_on, set_at)
            _dispatch_queue_error(self.coordinator, operation)

    def _revert_unless_superseded(self, old_is_on: bool | None, set_at: float | None) -> None:
        # A poll or a newer toggle has changed the optimistic stamp, so that newer state stays.
        if self._optimistic_set_at != set_at:
            return
        self._attr_is_on = old_is_on
        clear_optimistic_state(self)
        self.async_write_ha_state()

    async def _async_set_child_lock(self, enabled: bool) -> bool:
        ok = bool(await self.coordinator.api_client.set_child_lock(self._serial, enabled, raise_network_errors=True))
        if ok:
            await inject_child_lock(self.coordinator, self._serial, enabled)
        return ok

    async def _async_raise_write_unknown(self, set_at: float | None) -> None:
        _LOGGER.warning(
            "Switch: zone %s child lock (%s) write got no answer, reading the state from Tado",
            self._zone_name, mask_serial(self._serial),
        )
        # Release only this write's hold so the read decides inside the window; a newer toggle keeps its own.
        if self._optimistic_set_at == set_at:
            clear_optimistic_state(self)
        self.coordinator.request_full_sync()
        await async_trigger_immediate_refresh(self.hass, self.entity_id, "write_unknown")
        raise HomeAssistantError(
            f"Child Lock {self._zone_name}: Tado did not answer",
            translation_domain=DOMAIN,
            translation_key="cloud_write_unknown",
        )


class TadoHubToggleSwitch(CoordinatorEntity["TadoDataUpdateCoordinator"], SwitchEntity):
    """Persist a hub-level toggle such as Quota Reserve in the config entry options, with no cloud call."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TadoDataUpdateCoordinator,
        home_id: str,
        registry_key: str,
        option_key: str,
        default: bool,
    ) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY[registry_key]
        self._option_key = option_key
        self._default = default

        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix}"
        self._attr_device_info = get_hub_device_info(home_id)
        self._attr_entity_category = get_entity_category(_meta)
        self._attr_is_on = self._read_option()

    def _read_option(self) -> bool:
        entry = self.coordinator.config_entry
        result = entry.options.get(self._option_key, self._default)
        return bool(result)

    @callback
    def _handle_coordinator_update(self) -> None:
        self._attr_is_on = self._read_option()
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the toggle."""
        await self._async_set_option(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the toggle."""
        await self._async_set_option(False)

    async def _async_set_option(self, value: bool) -> None:
        entry = self.coordinator.config_entry
        new_options = {**entry.options, self._option_key: value}
        self.hass.config_entries.async_update_entry(entry, options=new_options)
        self._attr_is_on = value
        self.async_write_ha_state()
        _LOGGER.info(
            "Switch: %s set to %s", self._option_key, value,
        )
