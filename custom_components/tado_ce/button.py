"""Tado CE button platform: resume schedules, refresh caches, timer, boost."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

import aiohttp
from homeassistant.components.button import ButtonEntity
from homeassistant.components.climate import HVACAction, HVACMode
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import slugify

from .climate_base import _find_zone_entity, cancel_zone_tap, release_zone_hold
from .climate_helpers import api_call_with_rollback
from .const import CAPABILITY_ZONE_TYPES, DOMAIN
from .coordinator import TadoDataUpdateCoordinator
from .device_manager import get_device_name_suffix, get_hub_device_info, get_zone_device_info
from .entity_registry import ENTITY_REGISTRY, get_entity_category
from .error_dispatch import dispatch_to_service_call
from .exceptions import TadoAuthError, TadoBlockedError, TadoRateLimitError
from .helpers import (
    async_trigger_immediate_refresh,
    get_zone_states,
    live_zones,
    mask_serial,
    merge_homekit_into_zone_data,
    zone_entity_id,
)
from .ratelimit import async_check_bootstrap_reserve_or_raise as _check_bootstrap_reserve_or_raise
from .schedule_helpers import async_refresh_zone_schedule, schedule_read_cost
from .services import _find_entity_by_id, handle_resume_schedule
from .water_heater_helpers import api_call_with_rollback_wh
from .zone_entity_adder import start_zone_entity_adder
from .zone_write_ledger import ordered_zone_write

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import TadoConfigEntry

_LOGGER = logging.getLogger(__name__)

_MIN_BOOST_HEATING_RATE = 0.1  # °C/h

PARALLEL_UPDATES = 1

# Translated typed refusals (sign-in, rate limit, blocked) that end a multi-zone run.
_RUN_STOPPING_KEYS = frozenset({"auth_required", "rate_limited", "cloud_blocked"})

DEFAULT_TIMER_PRESETS = [30, 60, 90]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TadoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Tado CE buttons from a config entry."""
    _LOGGER.debug("Button: setup starting")
    coordinator = entry.runtime_data
    data_loader = coordinator.data_loader
    home_id = coordinator.home_id
    zones_info = await hass.async_add_executor_job(data_loader.load_zones_info_file)

    buttons: list[ButtonEntity] = []
    identify_serials: dict[str, str] = {}
    refresh_button = {"created": False}
    refresh_rooms: set[str] = set()

    buttons.append(TadoResumeAllSchedulesButton(coordinator, home_id))

    buttons.extend(_build_zone_buttons(coordinator, zones_info, None, identify_serials, refresh_button))

    if buttons:
        async_add_entities(buttons, True)
        _LOGGER.info("Button: created %d button entity(ies)", len(buttons))
    else:
        _LOGGER.debug(
            "Button: no buttons to create, calendar / boost / "
            "AC features all disabled in config",
        )

    def build_room_buttons(zone_ids: frozenset[str]) -> list[ButtonEntity]:
        pending = dict(identify_serials)
        pending_refresh = dict(refresh_button)
        room_buttons = _build_zone_buttons(
            coordinator, data_loader.load_zones_info_file(), zone_ids, pending, pending_refresh,
        )
        identify_serials.update(pending)
        if pending_refresh["created"] and not refresh_button["created"]:
            refresh_rooms.update(zone_ids)
        refresh_button.update(pending_refresh)
        return room_buttons

    def forget_room_serials(zone_id: str) -> None:
        for serial in [s for s, z in identify_serials.items() if z == zone_id]:
            del identify_serials[serial]
        if zone_id in refresh_rooms:
            refresh_rooms.discard(zone_id)
            refresh_button["created"] = refresh_button["created"] and zone_id in adder.known

    adder = start_zone_entity_adder(
        hass, entry, coordinator, async_add_entities, build_room_buttons, "Button", buttons, on_forget=forget_room_serials,
    )


def _build_zone_buttons(
    coordinator: TadoDataUpdateCoordinator,
    zones_info: list[Any] | None,
    zone_ids: frozenset[str] | None,
    identify_serials: dict[str, str],
    refresh_button: dict[str, bool],
) -> list[ButtonEntity]:
    home_id = coordinator.home_id
    buttons: list[ButtonEntity] = []

    # A heating room counts: the button is the only way to re-read every heating room's Early Start on demand.
    if not refresh_button["created"] and any(
        z.get("type") == "HEATING" or z.get("type") in CAPABILITY_ZONE_TYPES for z in (zones_info or [])
    ):
        refresh_button["created"] = True
        buttons.append(TadoRefreshZoneCapabilitiesButton(coordinator, home_id))

    for zone in zones_info or []:
        zone_id = str(zone.get("id"))
        if zone_ids is not None and zone_id not in zone_ids:
            continue
        zone_name = zone.get("name", f"Zone {zone_id}")
        zone_type = zone.get("type")

        if zone_type == "HOT_WATER":
            buttons.extend(
                TadoWaterHeaterTimerButton(coordinator, zone_id, zone_name, duration, home_id)
                for duration in DEFAULT_TIMER_PRESETS
            )

        if zone_type == "HEATING":
            buttons.append(
                TadoBoostButton(coordinator, zone_id, zone_name, home_id),
            )
            buttons.append(
                TadoSmartBoostButton(coordinator, zone_id, zone_name, home_id),
            )

        if zone_type in ("HEATING", "AIR_CONDITIONING"):
            buttons.append(
                TadoRefreshScheduleButton(coordinator, zone_id, zone_name, zone_type, home_id),
            )

        # Heating and hot water rooms resume through their own climate and water heater entities.
        if zone_type == "AIR_CONDITIONING":
            buttons.append(
                TadoResumeScheduleButton(coordinator, zone_id, zone_name, zone_type, home_id),
            )

        # One identify button per device serial: it is the unique id, so a device shared across zones gets one.
        for device in zone.get("devices") or []:
            serial = device.get("shortSerialNo")
            if serial and serial not in identify_serials:
                identify_serials[serial] = zone_id
                buttons.append(
                    TadoIdentifyButton(
                        coordinator, zone_id, zone_name, zone_type, device, zones_info,
                    ),
                )
    return buttons


class TadoResumeAllSchedulesButton(CoordinatorEntity[TadoDataUpdateCoordinator], ButtonEntity):
    """Resume scheduled heating for every zone in one press (delete all overlays)."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TadoDataUpdateCoordinator, home_id: str) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["button_resume_all"]
        self._entry_id = coordinator.config_entry.entry_id

        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix}"
        self._attr_device_info = get_hub_device_info(home_id)

    async def async_press(self) -> None:
        """Delete the overlay of each room Tado still lists, then refresh (a rate limit, sign-in or blocked refusal stops the run before the refresh)."""
        _LOGGER.debug("Button: Resume All Schedules pressed")

        client = self.coordinator.api_client
        zones_info = await self.hass.async_add_executor_job(self.coordinator.data_loader.load_zones_info_file)
        zones_info = live_zones(zones_info or [], self.coordinator.data)

        if not zones_info:
            _LOGGER.warning(
                "Button: Resume All Schedules, no zones available "
                "yet, will retry on the next poll",
            )
            return

        from .write_optimizer import ResumeGuard

        # Zones already on schedule send no call; the trailing refresh keeps the cost at one at least.
        overlay_zones = sum(1 for z in zones_info if not ResumeGuard.should_skip_resume(self.coordinator, str(z.get("id"))))
        await _check_bootstrap_reserve_or_raise(
            self.hass, "Resume All Schedules", coordinator=self.coordinator, cost=max(overlay_zones, 1),
        )

        resumed_count = 0
        on_schedule_count = 0
        fail_count = 0

        for zone in zones_info:
            zone_id = str(zone.get("id"))
            zone_name = zone.get("name", f"Zone {zone_id}")

            # Read before the cancel below ends the entry: data from before the outage cannot show a change held since.
            owed_before = self.coordinator.write_ledger.owes_change(zone_id) is True

            # Before the on-schedule skip: a pending debounced write must not re-create an overlay.
            cancel_zone_tap(self.hass, self.coordinator, zone_id)

            if ResumeGuard.should_skip_resume(self.coordinator, zone_id, owed_before=owed_before):
                _LOGGER.debug(
                    "Button: %s (zone %s) already on schedule, skipping",
                    zone_name, zone_id,
                )
                on_schedule_count += 1
                continue

            zone_entity = _find_zone_entity(self.hass, self.coordinator, zone_id)
            try:
                if zone_entity is not None:
                    # The helper paints AUTO and writes behind the zone's queue with the 10 s limit.
                    if zone_entity.entity_type == "water_heater":
                        await api_call_with_rollback_wh(
                            zone_entity, client.delete_zone_overlay(zone_id),
                            operation="auto", overlay_type=None, reason="resume_all_schedules",
                        )
                    else:
                        await api_call_with_rollback(
                            zone_entity, client.delete_zone_overlay(zone_id),
                            hvac_mode=HVACMode.AUTO, hvac_action=HVACAction.IDLE, overlay_type=None,
                            reason="resume_all_schedules",
                        )
                    deleted = True
                else:
                    try:
                        # Behind any earlier write to the zone, and bounded like every other writer so a hung call cannot hold the slot.
                        async with ordered_zone_write(self.coordinator, zone_id):
                            async with asyncio.timeout(10):
                                deleted = await client.delete_zone_overlay(zone_id, raise_network_errors=True)
                    except (TimeoutError, aiohttp.ClientError):
                        _LOGGER.warning(
                            "Button: Resume All Schedules for %s got no answer from Tado, "
                            "checking with Tado whether it went through",
                            zone_name,
                        )
                        self.coordinator.write_ledger.mark_unknown(zone_id)
                        # Forced: the button is not a refresh-capable entity type, so an unforced request is dropped.
                        await async_trigger_immediate_refresh(self.hass, self.entity_id, "write_unknown", force=True)
                        fail_count += 1
                        continue
                    if deleted:
                        # Counts as a write to the zone, so a pending HomeKit write is dropped, not resent over the schedule.
                        if self.coordinator.state_reconciler is not None:
                            self.coordinator.state_reconciler.record_local_write(zone_id)
                        # The schedule decides the power now, so an earlier own OFF no longer stands.
                        self.coordinator.record_own_power_write(zone_id, powered_off=False)
                        release_zone_hold(self.hass, self.coordinator, zone_id)
                if deleted:
                    _LOGGER.debug(
                        "Button: resumed schedule for %s (zone %s)",
                        zone_name, zone_id,
                    )
                    resumed_count += 1
                else:
                    _LOGGER.warning(
                        "Button: Resume All Schedules failed for %s, "
                        "the zone will need to be resumed manually",
                        zone_name,
                    )
                    fail_count += 1
            except (TadoAuthError, TadoRateLimitError, TadoBlockedError) as err:
                _LOGGER.warning(
                    "Button: Resume All Schedules stopped at %s: %d resumed, "
                    "the remaining zones were not tried",
                    zone_name, resumed_count,
                )
                dispatch_to_service_call(err, self.coordinator.config_entry, self.hass)
            except Exception as err:
                # The helper raises a typed refusal as a translated error; it stops the run like the raw one above.
                if isinstance(err, HomeAssistantError) and err.translation_key in _RUN_STOPPING_KEYS:
                    _LOGGER.warning(
                        "Button: Resume All Schedules stopped at %s: %d resumed, "
                        "the remaining zones were not tried",
                        zone_name, resumed_count,
                    )
                    raise
                # One zone failing must not stop the others; counted and reported below.
                _LOGGER.warning(
                    "Button: Resume All Schedules failed for %s, "
                    "the zone will need to be resumed manually",
                    zone_name,
                    exc_info=True,
                )
                fail_count += 1

        if fail_count == 0:
            _LOGGER.info(
                "Button: Resume All Schedules complete: %d resumed, "
                "%d already on schedule, 0 failed",
                resumed_count, on_schedule_count,
            )
        else:
            _LOGGER.warning(
                "Button: Resume All Schedules: %d resumed, "
                "%d already on schedule, %d failed",
                resumed_count, on_schedule_count, fail_count,
            )

        # Zones already on schedule needed nothing, so they must not hide a total failure of the rest.
        if fail_count > 0 and resumed_count == 0:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="cloud_write_failed",
            )

        await async_trigger_immediate_refresh(
            self.hass,
            self.entity_id,
            "resume_all_schedules",
            force=True,
            skip_debounce=True,
        )


class TadoRefreshZoneCapabilitiesButton(CoordinatorEntity[TadoDataUpdateCoordinator], ButtonEntity):
    """Re-fetch the zone capabilities and every heating zone's Early Start setting from the cloud."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TadoDataUpdateCoordinator, home_id: str) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["button_refresh_zone_capabilities"]
        self._entry_id = coordinator.config_entry.entry_id

        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix}"
        self._attr_device_info = get_hub_device_info(home_id)
        self._attr_entity_category = get_entity_category(_meta)

    async def async_press(self) -> None:
        """Mark the `zone_capabilities` cache dirty and re-fetch it and the Early Start values from the cloud."""
        _LOGGER.debug("Button: Refresh Zone Capabilities pressed")

        zones_info = self.coordinator.data_loader.get_cached("zones_info")
        capability_zones = sum(
            1 for z in (zones_info if isinstance(zones_info, list) else []) if z.get("type") in CAPABILITY_ZONE_TYPES
        )
        heating_ids = {
            str(z.get("id")) for z in (zones_info if isinstance(zones_info, list) else []) if z.get("type") == "HEATING"
        }
        # Before the dirty mark, so a blocked press leaves the cached capabilities in place.
        await _check_bootstrap_reserve_or_raise(
            self.hass, "Refresh Zone Capabilities", coordinator=self.coordinator,
            cost=max(capability_zones + len(heating_ids), 1),
        )

        self.coordinator.data_loader.mark_cache_dirty("zone_capabilities")

        client = self.coordinator.api_client

        if not zones_info or not isinstance(zones_info, list):
            _LOGGER.warning(
                "Button: Refresh Zone Capabilities, no zones available "
                "yet, will retry after the next zone fetch",
            )
            return

        try:
            await client._sync_zone_capabilities(zones_info)
            await client._sync_early_start(zones_info, force_zone_ids=heating_ids)
            _LOGGER.info(
                "Button: zone capabilities refreshed, entities will "
                "pick up the new shape on the next coordinator update",
            )

            await self.coordinator.async_request_refresh()
            _LOGGER.debug(
                "Button: triggered coordinator refresh after zone "
                "capability re-fetch",
            )
        except (TadoAuthError, TadoRateLimitError, TadoBlockedError) as err:
            dispatch_to_service_call(err, self.coordinator.config_entry, self.hass)
        except Exception:
            # broad catch: a failed re-fetch must not break the press, the warning and the next press are the retry
            _LOGGER.warning(
                "Button: zone capabilities refresh failed, press the button again to retry",
                exc_info=True,
            )


class TadoWaterHeaterTimerButton(CoordinatorEntity[TadoDataUpdateCoordinator], ButtonEntity):
    """Set the water heater on a timer with a preset duration (30 / 60 / 90 minutes)."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str, duration: int, home_id: str,
    ) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["button_timer"]
        self._entry_id = coordinator.config_entry.entry_id
        self._zone_id = zone_id
        self._zone_name = zone_name
        self._duration = duration

        self._attr_name = f"{duration}min Timer"
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id, duration=duration)}"
        self._attr_device_info = get_zone_device_info(zone_id, zone_name, "HOT_WATER", home_id)
        self._attr_entity_category = get_entity_category(_meta)
        self._attr_icon = "mdi:timer"

    async def async_press(self) -> None:
        """Apply the preset timer to the matching water heater entity."""
        from homeassistant.exceptions import HomeAssistantError
        from homeassistant.helpers import entity_registry as er

        _LOGGER.debug(
            "Button: timer pressed: %s for %s minutes",
            self._zone_name, self._duration,
        )

        # Looked up by unique_id because HA adds _2 / _3 to colliding entity ids while the unique id is stable.
        registry = er.async_get(self.hass)
        unique_id = f"tado_ce_{self.coordinator.home_id}_zone_{self._zone_id}_water_heater"
        entry = registry.async_get_entity_id("water_heater", DOMAIN, unique_id)

        if entry:
            water_heater_entity_id = entry
        else:
            water_heater_entity_id = f"water_heater.{slugify(self._zone_name)}"

        state = self.hass.states.get(water_heater_entity_id)
        if not state:
            _LOGGER.warning(
                "Button: timer failed, water heater %s not found in "
                "the entity registry (was the integration reloaded?)",
                water_heater_entity_id,
            )
            raise HomeAssistantError(
                f"Water heater entity not found: {water_heater_entity_id}",
                translation_domain=DOMAIN,
                translation_key="water_heater_not_found",
                translation_placeholders={"entity_id": water_heater_entity_id},
            )

        if state.state == STATE_UNAVAILABLE:
            _LOGGER.warning("Button: timer failed, water heater %s is unavailable", water_heater_entity_id)
            raise HomeAssistantError(
                f"Water heater is unavailable: {water_heater_entity_id}",
                translation_domain=DOMAIN,
                translation_key="water_heater_unavailable",
                translation_placeholders={"entity_id": water_heater_entity_id},
            )

        hours = self._duration // 60
        minutes = self._duration % 60
        time_period = f"{hours:02d}:{minutes:02d}:00"

        _LOGGER.debug(
            "Button: calling set_water_heater_timer on %s with %s",
            water_heater_entity_id, time_period,
        )

        try:
            await self.hass.services.async_call(
                "tado_ce",
                "set_water_heater_timer",
                {
                    "entity_id": water_heater_entity_id,
                    "time_period": time_period,
                },
                blocking=True,
            )

            _LOGGER.debug(
                "Button: timer set: %s for %s minutes",
                self._zone_name, self._duration,
            )

        except HomeAssistantError:
            raise
        except Exception as e:
            # Broad on purpose: any unexpected failure of the timer call is logged and shown to the user as an error.
            _LOGGER.warning(
                "Button: %d-minute timer for %s failed unexpectedly "
                "(%s), wrapping as HomeAssistantError so the UI "
                "surfaces the failure",
                self._duration, self._zone_name, e,
                exc_info=True,
            )
            raise HomeAssistantError(
                f"Failed to set {self._duration}min timer for {self._zone_name}: {e}",
                translation_domain=DOMAIN,
                translation_key="timer_set_failed",
                translation_placeholders={
                    "duration": str(self._duration),
                    "zone_name": self._zone_name,
                    "error": str(e),
                },
            ) from e


class TadoRefreshScheduleButton(CoordinatorEntity[TadoDataUpdateCoordinator], ButtonEntity):
    """Re-fetch a single zone's schedule and notify its calendar entity."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TadoDataUpdateCoordinator,
        zone_id: str,
        zone_name: str,
        zone_type: str,
        home_id: str,
    ) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["button_refresh_schedule"]
        self._entry_id = coordinator.config_entry.entry_id
        self._zone_id = zone_id
        self._zone_name = zone_name

        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_device_info = get_zone_device_info(zone_id, zone_name, zone_type, home_id)
        # No entity_category = Controls section (action button, not config)

    async def async_press(self) -> None:
        """Pull the latest schedule for this zone and write it through the cache."""
        await _check_bootstrap_reserve_or_raise(
            self.hass, f"Refresh Schedule {self._zone_name}", coordinator=self.coordinator,
            cost=schedule_read_cost(self.coordinator.data_loader, self._zone_id),
        )

        _LOGGER.debug(
            "Button: Refresh Schedule pressed for %s (zone %s)",
            self._zone_name, self._zone_id,
        )

        try:
            await async_refresh_zone_schedule(self.coordinator, self._zone_id, self._zone_name)
        except (TadoAuthError, TadoRateLimitError, TadoBlockedError) as err:
            dispatch_to_service_call(err, self.coordinator.config_entry, self.hass)
        except Exception:
            # Broad on purpose: the schedule refresh is optional, a failure keeps the previous calendar and the next press retries.
            _LOGGER.warning(
                "Button: schedule refresh for %s failed, calendar "
                "will keep the previous schedule until the next press",
                self._zone_name,
                exc_info=True,
            )


class TadoResumeScheduleButton(CoordinatorEntity[TadoDataUpdateCoordinator], ButtonEntity):
    """Resume the schedule of one air conditioning room by deleting its overlay."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TadoDataUpdateCoordinator,
        zone_id: str,
        zone_name: str,
        zone_type: str,
        home_id: str,
    ) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["button_resume_schedule"]
        self._entry_id = coordinator.config_entry.entry_id
        self._zone_id = zone_id
        self._zone_name = zone_name

        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_device_info = get_zone_device_info(zone_id, zone_name, zone_type, home_id)
        # No entity_category = Controls section (action button, not config)

    async def async_press(self) -> None:
        """Run the resume schedule service handler on the zone's climate entity."""
        _LOGGER.debug("Button: Resume Schedule pressed for %s (zone %s)", self._zone_name, self._zone_id)

        ent = _find_zone_climate(
            self.hass, self.coordinator, self._zone_id, self._zone_name, "climate_ac", "resume schedule",
        )
        if ent is None:
            return
        try:
            await handle_resume_schedule(ent, None)
        except (TadoAuthError, TadoRateLimitError, TadoBlockedError) as err:
            dispatch_to_service_call(err, self.coordinator.config_entry, self.hass)


BOOST_TEMPERATURE = 25.0
BOOST_DURATION_MINUTES = 30

SMART_BOOST_MIN_DURATION = 15
SMART_BOOST_MAX_DURATION = 180
SMART_BOOST_DEFAULT_RATE = 1.0  # °C/h


def _find_zone_climate(
    hass: HomeAssistant, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str,
    registry_key: str, action: str,
) -> Any | None:
    entity_id = zone_entity_id(hass, "climate", registry_key, coordinator.home_id, zone_id, slugify(zone_name))
    ent = _find_entity_by_id(hass, "climate", entity_id)
    if ent is None:
        _LOGGER.warning(
            "Button: %s for %s skipped, climate entity %s not found (was the integration reloaded?)",
            action, zone_name, entity_id,
        )
    return ent


def _timer_not_accepted(zone_name: str, minutes: int) -> HomeAssistantError:
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="timer_set_failed",
        translation_placeholders={
            "duration": str(minutes), "zone_name": zone_name, "error": "Tado did not accept the change",
        },
    )


class TadoBoostButton(CoordinatorEntity[TadoDataUpdateCoordinator], ButtonEntity):
    """Mirror the Tado app boost: 25°C (or the room's maximum when lower) for 30 minutes, then back to schedule."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str, home_id: str) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["button_boost"]
        self._entry_id = coordinator.config_entry.entry_id
        self._zone_id = zone_id
        self._zone_name = zone_name

        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_device_info = get_zone_device_info(zone_id, zone_name, "HEATING", home_id)

    async def async_press(self) -> None:
        """Apply the boost overlay (25°C, or the room's maximum when lower) for 30 minutes."""
        _LOGGER.debug("Button: Boost pressed for %s", self._zone_name)

        ent = _find_zone_climate(
            self.hass, self.coordinator, self._zone_id, self._zone_name, "climate_heating", "boost",
        )
        if ent is None:
            return
        temperature = min(BOOST_TEMPERATURE, ent.max_temp)
        api_success = await ent.async_set_timer(
            temperature=temperature, duration_minutes=BOOST_DURATION_MINUTES, overlay=None,
        )

        if not api_success:
            raise _timer_not_accepted(self._zone_name, BOOST_DURATION_MINUTES)
        _LOGGER.info(
            "Button: boosted %s to %s°C for %s minutes",
            self._zone_name,
            temperature,
            BOOST_DURATION_MINUTES,
        )


class TadoSmartBoostButton(CoordinatorEntity[TadoDataUpdateCoordinator], ButtonEntity):
    """Boost a zone for a duration sized from the measured heating rate and the gap to the target temperature."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str, home_id: str) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["button_smart_boost"]
        self._entry_id = coordinator.config_entry.entry_id
        self._zone_id = zone_id
        self._zone_name = zone_name

        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_device_info = get_zone_device_info(zone_id, zone_name, "HEATING", home_id)

    def _get_heating_rate(self) -> float:
        heating_cycle_coordinator = self.coordinator.heating_cycle_coordinator
        if heating_cycle_coordinator:
            zone_data = heating_cycle_coordinator.get_zone_data(self._zone_id)
            if zone_data and zone_data.get("heating_rate") is not None:
                rate = zone_data.get("heating_rate")
                if rate > _MIN_BOOST_HEATING_RATE:  # type: ignore[operator]
                    _LOGGER.debug(
                        "Button: smart boost using heating-cycle "
                        "coordinator rate %.2f°C/h",
                        rate,
                    )
                    return rate  # type: ignore[return-value]

        smart_comfort_manager = self.coordinator.smart_comfort_manager
        if smart_comfort_manager:
            rate = smart_comfort_manager.get_heating_rate(self._zone_id)
            if rate is not None and rate > _MIN_BOOST_HEATING_RATE:
                _LOGGER.debug(
                    "Button: smart boost using Smart Comfort rate "
                    "%.2f°C/h",
                    rate,
                )
                return rate

        _LOGGER.debug(
            "Button: smart boost using default rate %s°C/h "
            ", measured rate not available yet",
            SMART_BOOST_DEFAULT_RATE,
        )
        return SMART_BOOST_DEFAULT_RATE

    async def async_press(self) -> None:
        """Apply a smart boost: target temp from schedule, duration from heating rate."""
        _LOGGER.debug("Button: Smart Boost pressed for %s", self._zone_name)

        ent = _find_zone_climate(
            self.hass, self.coordinator, self._zone_id, self._zone_name, "climate_heating", "boost",
        )
        if ent is None:
            return

        coord_data = self.coordinator.data or {}
        zone_states = get_zone_states(coord_data)
        zone_data = zone_states.get(self._zone_id) or zone_states.get(str(self._zone_id))

        if not zone_data:
            _LOGGER.warning(
                "Button: smart boost for %s skipped, no zone data "
                "yet, will work after the next coordinator poll",
                self._zone_name,
            )
            return

        zone_data = merge_homekit_into_zone_data(zone_data, self._zone_id, self.coordinator)
        sensor_data = zone_data.get("sensorDataPoints") or {}
        current_temp = (sensor_data.get("insideTemperature") or {}).get("celsius")
        if current_temp is None:
            _LOGGER.warning(
                "Button: smart boost for %s skipped, current "
                "temperature not available, will work after the next "
                "sensor reading",
                self._zone_name,
            )
            return

        setting = zone_data.get("setting") or {}
        setting_temp = (setting.get("temperature") or {}).get("celsius")
        target_temp = setting_temp
        if target_temp is None or target_temp <= current_temp:
            target_temp = min(current_temp + 3.0, ent.max_temp)
            _LOGGER.debug(
                "Button: smart boost defaulting target to %s°C "
                "(current + 3°C), schedule target unavailable or "
                "already reached",
                target_temp,
            )

        heating_rate = self._get_heating_rate()

        temp_diff = target_temp - current_temp
        if temp_diff <= 0:
            _LOGGER.info(
                "Button: smart boost not needed: %s already at "
                "%s°C (target %s°C)",
                self._zone_name, current_temp, target_temp,
            )
            return

        duration_hours = temp_diff / heating_rate
        duration_minutes = int(duration_hours * 60)

        duration_minutes = max(SMART_BOOST_MIN_DURATION, min(duration_minutes, SMART_BOOST_MAX_DURATION))

        _LOGGER.debug(
            "Button: smart boost calculation: %s°C → %s°C at "
            "%s°C/h ⇒ %s minutes",
            current_temp,
            target_temp,
            heating_rate,
            duration_minutes,
        )

        api_success = await ent.async_set_timer(temperature=target_temp, duration_minutes=duration_minutes, overlay=None)

        if not api_success:
            raise _timer_not_accepted(self._zone_name, duration_minutes)
        _LOGGER.info(
            "Button: smart boosted %s to %s°C for %s minutes "
            "(rate %s°C/h)",
            self._zone_name,
            target_temp,
            duration_minutes,
            heating_rate,
        )


class TadoIdentifyButton(CoordinatorEntity[TadoDataUpdateCoordinator], ButtonEntity):
    """Flash one physical device's LED so you can tell which TRV or thermostat it is."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TadoDataUpdateCoordinator,
        zone_id: str,
        zone_name: str,
        zone_type: str,
        device: dict[str, Any],
        zones_info: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(coordinator)
        self._zone_id = zone_id
        self._zone_name = zone_name
        self._device_serial = device.get("shortSerialNo", "unknown")
        self._device_type = device.get("deviceType", "unknown")

        _meta = ENTITY_REGISTRY["button_identify"]
        self._attr_unique_id = (
            f"tado_ce_{coordinator.home_id}"
            f"_{_meta.unique_id_suffix.format(serial=self._device_serial)}"
        )
        self._attr_icon = "mdi:map-marker-radius"
        self._attr_entity_category = get_entity_category(_meta)
        self._attr_device_info = get_zone_device_info(zone_id, zone_name, zone_type, coordinator.home_id)

        # Pinned so HA 2026.6 does not double the slug when zone and area share a name; the suffix separates devices in one zone.
        suffix = get_device_name_suffix(zone_id, self._device_serial, self._device_type, zones_info or [])
        self._attr_name = f"Identify{suffix}"
        self.entity_id = f"button.{slugify(f'{zone_name} identify{suffix}')}"

    async def async_press(self) -> None:
        """Flash this device's LED over HomeKit when connected, else through the cloud identify call."""
        provider = self.coordinator.homekit_provider
        if provider is not None and provider.is_connected:
            if await provider.async_identify(self._device_serial):
                _LOGGER.debug(
                    "Button: identify flashed device %s over HomeKit (no cloud call)",
                    mask_serial(self._device_serial),
                )
                return
            _LOGGER.debug(
                "Button: local identify for %s didn't land, falling back to the cloud call",
                mask_serial(self._device_serial),
            )

        await _check_bootstrap_reserve_or_raise(
            self.hass, f"Identify {self._zone_name}", coordinator=self.coordinator,
        )

        try:
            success = await self.coordinator.api_client.identify_device(self._device_serial)
        except (TadoAuthError, TadoRateLimitError, TadoBlockedError) as err:
            dispatch_to_service_call(err, self.coordinator.config_entry, self.hass)
        if success:
            _LOGGER.debug("Button: identify sent to device %s", mask_serial(self._device_serial))
        else:
            _LOGGER.warning(
                "Button: identify for device %s could not be sent, the cloud did "
                "not acknowledge the request, please retry",
                mask_serial(self._device_serial),
            )
