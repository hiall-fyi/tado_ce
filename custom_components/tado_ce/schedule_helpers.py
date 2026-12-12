"""Tado CE schedule helpers: schedule block lookup and target temperature extraction."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
import logging
import math
import re
from typing import TYPE_CHECKING, Any

from homeassistant.util import dt as dt_util

from .const import ACTIVE_TIMETABLE_IDS, DAY_TYPES, DOMAIN
from .exceptions import TadoAuthError, TadoBlockedError, TadoRateLimitError

if TYPE_CHECKING:
    from .coordinator import TadoDataUpdateCoordinator
    from .data_loader import DataLoader

_LOGGER = logging.getLogger(__name__)

_CLOCK_RE = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")

SCHEDULE_BLOCK_KEYS = frozenset({"start", "end", "temperature", "geolocation_override"})
SCHEDULE_GRID_MINUTES = 15


DAY_TYPE_MAP = {
    0: "MONDAY",
    1: "TUESDAY",
    2: "WEDNESDAY",
    3: "THURSDAY",
    4: "FRIDAY",
    5: "SATURDAY",
    6: "SUNDAY",
}


def is_clock_time(value: Any) -> bool:
    """Return True only for a string of the form HH:MM, 00:00 to 23:59."""
    return isinstance(value, str) and _CLOCK_RE.fullmatch(value) is not None


def _get_day_blocks(blocks: dict[str, Any], schedule_type: str, weekday: int) -> list[Any]:
    if not isinstance(blocks, dict):
        return []
    # The Tado API may return null for a key that exists, so `or []` is needed and `.get(key, [])` is not enough.
    if schedule_type == "THREE_DAY":
        if weekday < 5:
            day_blocks = blocks.get("MONDAY_TO_FRIDAY") or []
        elif weekday == 5:
            day_blocks = blocks.get("SATURDAY") or []
        else:
            day_blocks = blocks.get("SUNDAY") or []
    elif schedule_type == "SEVEN_DAY":
        day_name = DAY_TYPE_MAP.get(weekday, "MONDAY")
        day_blocks = blocks.get(day_name) or []
    else:
        # ONE_DAY and an unknown schedule_type both read MONDAY_TO_SUNDAY, like api_client.py and calendar.py.
        day_blocks = blocks.get("MONDAY_TO_SUNDAY") or []
    if not isinstance(day_blocks, list):
        day_blocks = []
    readable = [b for b in day_blocks if isinstance(b, dict) and is_clock_time(b.get("start", "00:00"))]
    if len(readable) != len(day_blocks):
        _LOGGER.debug("Schedule: dropped %d block(s) with no readable start", len(day_blocks) - len(readable))
    # The Tado API does not guarantee ascending start order, and both scans need it.
    return sorted(readable, key=lambda b: b.get("start", "00:00"))


def _resolve_current_time(current_time: datetime | None) -> datetime:
    if current_time is not None:
        return current_time
    return dt_util.now()


def _find_current_block(
    day_blocks: list[Any],
    current_time_str: str,
) -> dict[str, Any] | None:
    current_block: dict[str, Any] | None = None
    for block in day_blocks:
        block_start: str = block.get("start", "00:00")
        if block_start <= current_time_str:
            current_block = block
        else:
            break
    return current_block


def next_schedule_change(zone_id: str, data_loader: DataLoader | None, after: datetime) -> datetime | None:
    """Return the first schedule block start after `after` within the next 8 days, or None."""
    if data_loader is None:
        return None
    schedule = data_loader.get_zone_schedule(zone_id)
    if not schedule or not isinstance(schedule, dict):
        return None
    # A naive time is read as UTC rather than raising.
    moment = dt_util.as_local(after if after.tzinfo is not None else after.replace(tzinfo=UTC))
    blocks_dict: dict[str, Any] = schedule.get("blocks") or {}
    schedule_type: str = schedule.get("type", "ONE_DAY")
    for offset in range(8):
        day = moment.date() + timedelta(days=offset)
        for block in _get_day_blocks(blocks_dict, schedule_type, day.weekday()):
            hour, minute = (int(part) for part in block.get("start", "00:00").split(":"))
            start = datetime.combine(day, time(hour, minute), tzinfo=moment.tzinfo)
            if start > moment:
                return start
    return None


def _extract_block_celsius(block: dict[str, Any]) -> float | None:
    setting = block.get("setting")
    if not isinstance(setting, dict) or setting.get("power", "OFF") != "ON":
        return None
    temp_data = setting.get("temperature")
    if not isinstance(temp_data, dict):
        return None
    return temp_data.get("celsius")


def get_current_schedule_target(
    zone_id: str,
    data_loader: DataLoader | None = None,
    current_time: datetime | None = None,
) -> float | None:
    """Return the scheduled target for the current block, None when there is no schedule or the block is off."""
    if data_loader is None:
        return None

    schedule = data_loader.get_zone_schedule(zone_id)
    if not schedule or not isinstance(schedule, dict):
        return None

    now = _resolve_current_time(current_time)
    blocks_dict: dict[str, Any] = schedule.get("blocks") or {}
    schedule_type: str = schedule.get("type", "ONE_DAY")
    day_blocks = _get_day_blocks(blocks_dict, schedule_type, now.weekday())

    if not day_blocks:
        return None

    current_block = _find_current_block(day_blocks, now.strftime("%H:%M"))
    if current_block is None:
        return None

    return _extract_block_celsius(current_block)


def get_active_timetable(zone_id: str, data_loader: DataLoader | None) -> str | None:
    """Return the zone's cached timetable type in lower case, or None."""
    if data_loader is None:
        return None
    schedule = data_loader.get_zone_schedule(zone_id)
    if not isinstance(schedule, dict):
        return None
    timetable = schedule.get("type")
    if isinstance(timetable, str) and timetable in ACTIVE_TIMETABLE_IDS:
        return timetable.lower()
    return None


def schedule_read_cost(data_loader: DataLoader | None, zone_id: str, timetable_type: str | None = None) -> int:
    """Return the API calls one schedule read costs, assuming SEVEN_DAY when the type is unknown."""
    resolved = timetable_type if timetable_type in DAY_TYPES else None
    if resolved is None and data_loader is not None:
        schedule = data_loader.get_zone_schedule(zone_id)
        if isinstance(schedule, dict) and schedule.get("type") in DAY_TYPES:
            resolved = schedule["type"]
    return 1 + len(DAY_TYPES[resolved or "SEVEN_DAY"])


def validate_schedule_blocks(
    day_type: str, blocks: list[dict[str, Any]], timetable_type: str, min_temp: float, max_temp: float,
) -> list[tuple[str, dict[str, str]]]:
    """Return one (translation key, placeholders) pair per rule the blocks break."""
    valid_days = DAY_TYPES.get(timetable_type, [])
    if day_type not in valid_days:
        placeholders = {"day_type": day_type, "timetable": timetable_type.lower(), "day_types": ", ".join(valid_days)}
        return [("schedule_day_type_not_in_timetable", placeholders)]
    if not blocks:
        return [("schedule_blocks_empty", {})]
    problems: list[tuple[str, dict[str, str]]] = []
    previous_end: int | None = None
    for position, block in enumerate(blocks, start=1):
        at = str(position)
        problems.extend(("schedule_block_unknown_key", {"block": at, "key": str(key)}) for key in block if key not in SCHEDULE_BLOCK_KEYS)
        problems.extend(("schedule_block_field_missing", {"block": at, "field": field}) for field in ("start", "end", "temperature") if field not in block)
        minutes: dict[str, int] = {}
        for field in ("start", "end"):
            if field not in block:
                continue
            value = block[field]
            if not is_clock_time(value):
                problems.append(("schedule_time_invalid", {"block": at, "field": field, "value": str(value)}))
                continue
            hour, minute = (int(part) for part in value.split(":"))
            if minute % SCHEDULE_GRID_MINUTES:
                problems.append(("schedule_time_off_grid", {"block": at, "field": field, "value": value}))
                continue
            minutes[field] = hour * 60 + minute
        if len(minutes) == 2:
            start, end = minutes["start"], minutes["end"]
            is_last = position == len(blocks)
            if previous_end is not None and start != previous_end:
                problems.append(("schedule_blocks_not_contiguous", {"block": at, "start": block["start"]}))
            if position == 1 and start != 0:
                problems.append(("schedule_first_block_start", {"value": block["start"]}))
            # The last block ends at midnight, which reads as the end of the day.
            if (24 * 60 if is_last and end == 0 else end) <= start:
                problems.append(("schedule_block_end_not_after_start", {"block": at, "start": block["start"], "end": block["end"]}))
            elif is_last and end != 0:
                problems.append(("schedule_last_block_end", {"value": block["end"]}))
            previous_end = end
        else:
            previous_end = None
        if "temperature" in block:
            problems.extend(_temperature_problems(at, block["temperature"], min_temp, max_temp))
        if "geolocation_override" in block and not isinstance(block["geolocation_override"], bool):
            problems.append(("schedule_geolocation_invalid", {"block": at}))
    return problems


def _temperature_problems(at: str, value: Any, min_temp: float, max_temp: float) -> list[tuple[str, dict[str, str]]]:
    if value == "off":
        return []
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return [("schedule_temperature_invalid", {"block": at, "value": str(value)})]
    if value * 2 != round(value * 2):
        return [("schedule_temperature_step", {"block": at, "value": str(value)})]
    if not min_temp <= value <= max_temp:
        return [("schedule_temperature_out_of_range", {"block": at, "value": str(value), "minimum": str(min_temp), "maximum": str(max_temp)})]
    return []


def stored_blocks(day_type: str, blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert the blocks of a service call to the shape Tado stores and the cache holds."""
    return [
        {
            "dayType": day_type,
            "start": block["start"],
            "end": block["end"],
            "geolocationOverride": block.get("geolocation_override", False),
            "setting": (
                {"type": "HEATING", "power": "OFF", "temperature": None}
                if block["temperature"] == "off"
                else {"type": "HEATING", "power": "ON", "temperature": {"celsius": block["temperature"]}}
            ),
        }
        for block in blocks
    ]


async def async_store_written_day(
    coordinator: TadoDataUpdateCoordinator,
    zone_id: str,
    zone_name: str,
    day_type: str,
    blocks: list[dict[str, Any]],
) -> None:
    """Put the accepted blocks of one day into the cached schedule and tell the calendar."""
    cached = coordinator.data_loader.get_zone_schedule(zone_id)
    entry = {"name": zone_name, **(cached if isinstance(cached, dict) else {})}
    entry["blocks"] = {**(entry.get("blocks") or {}), day_type: stored_blocks(day_type, blocks)}
    entry["failed_days"] = [day for day in entry.get("failed_days") or [] if day != day_type]
    await coordinator.data_loader.async_merge_store("schedules", {zone_id: entry})
    coordinator.hass.bus.async_fire(f"{DOMAIN}_schedule_updated", {"zone_id": zone_id, "zone_name": zone_name})
    coordinator.async_update_listeners()


async def async_refresh_zone_schedule(
    coordinator: TadoDataUpdateCoordinator,
    zone_id: str,
    zone_name: str,
    *,
    fallback_type: str | None = None,
) -> bool:
    """Fetch the zone's schedule into the cache, storing the fallback type when the fetch fails."""
    schedule_data: dict[str, Any] | None = None
    failure: Exception | None = None
    try:
        schedule_data = await coordinator.api_client.get_zone_schedule(zone_id)
    except Exception as err:
        # With no fallback the caller decides; with one, the entry below must be written before any error leaves.
        if fallback_type is None:
            raise
        failure = err

    if schedule_data:
        entry = {
            "name": zone_name,
            "type": schedule_data.get("type", "ONE_DAY"),
            "blocks": schedule_data.get("blocks") or {},
            "failed_days": schedule_data.get("failed_days") or [],
        }
        await coordinator.data_loader.async_merge_store("schedules", {zone_id: entry})
        _LOGGER.debug("Schedule: refreshed %s, cache updated", zone_name)
        coordinator.hass.bus.async_fire(f"{DOMAIN}_schedule_updated", {"zone_id": zone_id, "zone_name": zone_name})
        coordinator.async_update_listeners()
        return True

    if fallback_type is None:
        _LOGGER.warning(
            "Schedule: fetch for %s returned no data, calendar will keep the previous schedule",
            zone_name,
        )
        return False

    _LOGGER.warning(
        "Schedule: switched %s to %s but could not read its blocks (%s), press Refresh Schedule to load them",
        zone_name, fallback_type, failure if failure is not None else "no data",
    )
    fallback = {"name": zone_name, "type": fallback_type, "blocks": {}, "failed_days": list(DAY_TYPES[fallback_type])}
    await coordinator.data_loader.async_merge_store("schedules", {zone_id: fallback})
    coordinator.hass.bus.async_fire(f"{DOMAIN}_schedule_updated", {"zone_id": zone_id, "zone_name": zone_name})
    coordinator.async_update_listeners()
    if isinstance(failure, TadoAuthError | TadoRateLimitError | TadoBlockedError):
        raise failure
    return False
