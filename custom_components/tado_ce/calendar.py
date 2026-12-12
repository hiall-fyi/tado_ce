"""Tado CE calendar platform: read-only heating schedule view per zone."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo  # type: ignore[attr-defined]
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    DAY_TYPES,
    DOMAIN,
    MANUFACTURER,
    MAX_SCHEDULE_FETCH_CALLS,
)
from .device_manager import hub_parent_kwargs
from .entity_registry import ENTITY_REGISTRY
from .exceptions import TadoAuthError, TadoBlockedError, TadoRateLimitError
from .quota_levels import QuotaLevels
from .schedule_helpers import is_clock_time
from .zone_entity_adder import start_zone_entity_adder

if TYPE_CHECKING:
    from homeassistant.core import Event
    from homeassistant.helpers.entity import Entity
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import TadoConfigEntry, TadoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


DAY_TYPE_TO_WEEKDAYS = {
    "MONDAY_TO_SUNDAY": [0, 1, 2, 3, 4, 5, 6],
    "MONDAY_TO_FRIDAY": [0, 1, 2, 3, 4],
    "SATURDAY": [5],
    "SUNDAY": [6],
    "MONDAY": [0],
    "TUESDAY": [1],
    "WEDNESDAY": [2],
    "THURSDAY": [3],
    "FRIDAY": [4],
}


def schedule_fetch_budget(ratelimit_data: dict[str, Any]) -> int:
    """Return how many API calls this setup run may spend filling the schedule cache."""
    levels = QuotaLevels(QuotaLevels.normalise_limit(ratelimit_data.get("limit")))
    return levels.schedule_budget(ratelimit_data.get("remaining"))


def get_schedule_device_info(home_id: str) -> DeviceInfo:
    """Build the HA `DeviceInfo` for the per-home Heating Schedule device."""
    schedule_identifier = f"tado_ce_{home_id}_heating_schedule" if home_id != "unknown" else "tado_ce_heating_schedule"

    parent = hub_parent_kwargs(home_id)

    return DeviceInfo(
        configuration_url="https://app.tado.com",
        identifiers={(DOMAIN, schedule_identifier)},
        name="Heating Schedule",
        manufacturer=MANUFACTURER,
        model="Zone Schedules",
        **parent,
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TadoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Tado CE calendar entities."""
    coordinator = entry.runtime_data
    data_loader = coordinator.data_loader
    zones_info = await hass.async_add_executor_job(data_loader.load_zones_info_file)

    calendars: list[Entity] = []
    if not zones_info:
        _LOGGER.warning(
            "Calendar: no zones available, calendar entities will "
            "be created after the next successful zone fetch",
        )
    else:
        calendars = await _async_build_calendars(coordinator, zones_info, None)
        async_add_entities(calendars)

    start_zone_entity_adder(
        hass, entry, coordinator, async_add_entities,
        lambda ids: _async_build_calendars(coordinator, data_loader.load_zones_info_file() or [], ids), "Calendar", calendars,
        update_before_add=False,
    )


async def _async_build_calendars(
    coordinator: TadoDataUpdateCoordinator, zones_info: list[Any], zone_ids: frozenset[str] | None,
) -> list[Entity]:
    data_loader = coordinator.data_loader
    home_id = coordinator.home_id
    client = coordinator.api_client
    cached_schedules = data_loader.load_schedules_file() or {}

    ratelimit_data = data_loader.load_ratelimit_file() or {}
    call_budget = schedule_fetch_budget(ratelimit_data)
    starting_budget = call_budget

    schedules: dict[str, Any] = {}
    fetched_schedules: dict[str, Any] = {}
    cached_hits = 0
    fetched = 0
    skipped_low_quota = 0
    refused = False

    for zone_data in zones_info:
        zone_id = str(zone_data.get("id", ""))
        zone_name = zone_data.get("name", f"Zone {zone_id}")
        zone_type = zone_data.get("type")

        if zone_type != "HEATING" or (zone_ids is not None and zone_id not in zone_ids):
            continue

        cached = cached_schedules.get(zone_id)
        if not isinstance(cached, dict):
            cached = None
        if cached and cached.get("blocks"):
            schedules[zone_id] = cached
            cached_hits += 1
            continue
        if cached:
            schedules[zone_id] = cached
        if refused:
            continue

        # Worst case up front: the real cost is only known once the call returns the timetable type.
        if call_budget < MAX_SCHEDULE_FETCH_CALLS:
            skipped_low_quota += 1
            continue

        call_budget -= 1  # the activeTimetable call
        try:
            schedule_data = await client.get_zone_schedule(zone_id)
            if schedule_data:
                schedule_type = schedule_data.get("type", "ONE_DAY")
                schedules[zone_id] = fetched_schedules[zone_id] = {
                    "name": zone_name,
                    "type": schedule_type,
                    "blocks": schedule_data.get("blocks") or {},
                    "failed_days": schedule_data.get("failed_days") or [],
                }
                fetched += 1
                call_budget -= len(DAY_TYPES.get(schedule_type, DAY_TYPES["ONE_DAY"]))
        except (TadoAuthError, TadoRateLimitError, TadoBlockedError):
            # After a refusal no further fetch is made, the remaining zones are added only from their cached schedules.
            _LOGGER.warning(
                "Calendar: Tado refused the schedule fetch for %s, the remaining "
                "zones without a cached schedule will be fetched on the next setup",
                zone_name,
            )
            refused = True
        except Exception:
            # Broad on purpose: a calendar is an optional feature, one zone failing is skipped and the next setup retries it.
            _LOGGER.warning(
                "Calendar: schedule fetch for %s failed, zone "
                "will be retried on the next setup",
                zone_name,
                exc_info=True,
            )

    # Only the zones fetched this run are sent, so every other zone keeps whatever schedule it has.
    if fetched > 0:
        await data_loader.async_merge_store("schedules", fetched_schedules)

    _LOGGER.info(
        "Calendar: %d zone(s) loaded: %d from cache, %d fetched, "
        "%d skipped (quota low)",
        len(schedules), cached_hits, fetched, skipped_low_quota,
    )

    if skipped_low_quota:
        _LOGGER.warning(
            "Calendar: %d zone(s) have no schedule yet, this setup run's "
            "budget of %d API call(s) is spent. They fill on a later "
            "restart, or press a zone's Refresh Schedule button to fetch "
            "it now.",
            skipped_low_quota, starting_budget,
        )

    return [
        TadoZoneScheduleCalendar(coordinator, zone_id, schedule["name"], schedule, home_id)
        for zone_id, schedule in schedules.items()
    ]


class TadoZoneScheduleCalendar(CoordinatorEntity["TadoDataUpdateCoordinator"], CalendarEntity):
    """Read-only calendar surfacing one heating zone's schedule blocks as events."""

    _attr_has_entity_name = True
    _attr_supported_features = 0

    def __init__(
        self,
        coordinator: TadoDataUpdateCoordinator,
        zone_id: str,
        zone_name: str,
        schedule: dict[str, Any],
        home_id: str = "",
    ) -> None:
        super().__init__(coordinator)
        self._zone_id = zone_id
        self._zone_name = zone_name
        self._schedule = schedule

        _meta = ENTITY_REGISTRY["calendar_schedule"]
        self._attr_translation_key = _meta.translation_key
        self._attr_translation_placeholders = {"zone_name": zone_name}
        self._attr_unique_id = f"tado_ce_{home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_device_info = get_schedule_device_info(home_id)

    async def async_added_to_hass(self) -> None:
        """Reload this zone's schedule when a schedule-updated bus event names it."""
        await super().async_added_to_hass()

        @callback
        def _handle_schedule_update(event: Event) -> None:
            event_zone_id = event.data.get("zone_id")
            if event_zone_id == self._zone_id:
                _LOGGER.debug(
                    "Calendar: zone %s schedule refresh requested, "
                    "reloading from cache",
                    self._zone_name,
                )
                self.hass.async_create_task(self._async_reload_schedule())

        self.async_on_remove(
            self.hass.bus.async_listen(f"{DOMAIN}_schedule_updated", _handle_schedule_update),
        )

    async def _async_reload_schedule(self) -> None:
        try:
            cached = self.coordinator.data_loader.get_cached("schedules")
            if isinstance(cached, dict) and isinstance(cached.get(self._zone_id), dict):
                self._schedule = cached[self._zone_id]
                _LOGGER.debug(
                    "Calendar: zone %s schedule reloaded from cache",
                    self._zone_name,
                )
                self.async_write_ha_state()
                return
            else:
                self._schedule = {}
                self.async_write_ha_state()

        except Exception:
            # Broad on purpose: a calendar is an optional feature, a failed reload keeps the previous schedule until the next refresh.
            _LOGGER.warning(
                "Calendar: zone %s schedule reload failed, keeping "
                "the previous schedule until the next refresh",
                self._zone_name,
                exc_info=True,
            )

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next schedule block, today's or tomorrow's, read from the cached schedule at each state write."""
        now = dt_util.now()
        today = now.date()
        try:
            events = self._events_between(today, today + timedelta(days=2))
        except (ValueError, TypeError):
            # Runs in every state write, so a malformed Tado block must not stop the entity updating.
            _LOGGER.debug(
                "Calendar: zone %s has a schedule block that cannot be read, no event shown",
                self._zone_name,
                exc_info=True,
            )
            return None

        for event in sorted(events, key=lambda e: e.start):
            if event.start <= now < event.end or event.start > now:
                return event
        return None

    def _events_between(self, start_date: date, end_date: date) -> list[CalendarEvent]:
        events = []
        timetable_type = self._schedule.get("type", "ONE_DAY")
        blocks_by_day = self._schedule.get("blocks")
        if not isinstance(blocks_by_day, dict):
            blocks_by_day = {}

        current = start_date
        while current < end_date:
            weekday = current.weekday()
            day_blocks = self._get_blocks_for_weekday(weekday, timetable_type, blocks_by_day)

            for block in day_blocks:
                event = self._block_to_event(block, current)
                if event:
                    events.append(event)

            current += timedelta(days=1)

        return events

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: date,
        end_date: date,
    ) -> list[CalendarEvent]:
        """Return all schedule events between `start_date` and `end_date`."""
        return self._events_between(start_date, end_date)

    def _get_blocks_for_weekday(
        self,
        weekday: int,
        timetable_type: str,
        blocks_by_day: dict[str, Any],
    ) -> list[dict[str, Any]]:
        day_types = DAY_TYPES.get(timetable_type, ["MONDAY_TO_SUNDAY"])

        for day_type in day_types:
            weekdays = DAY_TYPE_TO_WEEKDAYS.get(day_type, [])
            if weekday in weekdays:
                day_blocks = blocks_by_day.get(day_type)
                if not isinstance(day_blocks, list):
                    return []
                return [block for block in day_blocks if isinstance(block, dict)]

        return []

    def _block_to_event(self, block: dict[str, Any], event_date: date) -> CalendarEvent | None:
        start_time = block.get("start", "00:00")
        end_time = block.get("end", "00:00")
        setting = block.get("setting")
        setting = setting if isinstance(setting, dict) else {}

        # OFF blocks are explicit no-heating gaps, so they are not shown as events.
        power = setting.get("power", "OFF")
        if power != "ON":
            return None

        temp = setting.get("temperature")
        if not isinstance(temp, dict) or not temp:
            return None

        if not (is_clock_time(start_time) and is_clock_time(end_time)):
            _LOGGER.debug("Calendar: zone %s has a block with no readable start or end, skipped", self._zone_name)
            return None

        start_h, start_m = map(int, start_time.split(":"))
        end_h, end_m = map(int, end_time.split(":"))

        tz = dt_util.get_default_time_zone()
        start_dt = datetime(event_date.year, event_date.month, event_date.day, start_h, start_m, tzinfo=tz)

        if end_time == "00:00":
            end_dt = datetime(event_date.year, event_date.month, event_date.day, 23, 59, 59, tzinfo=tz)
        else:
            end_dt = datetime(event_date.year, event_date.month, event_date.day, end_h, end_m, tzinfo=tz)

        if start_dt >= end_dt:
            return None

        temp_c = temp.get("celsius")
        if isinstance(temp_c, bool) or not isinstance(temp_c, (int, float)):
            return None

        return CalendarEvent(
            start=start_dt,
            end=end_dt,
            summary=f"{self._zone_name} {temp_c}°C",
        )
