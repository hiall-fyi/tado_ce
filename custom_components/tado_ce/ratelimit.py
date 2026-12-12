"""Tado CE rate-limit management: bootstrap reserve, manual-action gating and reset detection."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.util import dt as dt_util

from .const import (
    _RATE_LIMIT_DEFAULT_S,
    _RATE_LIMIT_MAX_S,
    _RATE_LIMIT_MIN_S,
    DOMAIN,
)
from .helpers import mask_unique_id, parse_iso_datetime, predicted_next_reset
from .quota_levels import QuotaLevels

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .config_manager import ConfigurationManager
    from .coordinator import TadoDataUpdateCoordinator
    from .data_loader import DataLoader

_LOGGER = logging.getLogger(__name__)


def _sanitize_retry_after(value: float | None) -> int:
    if value is None or value <= 0:
        return _RATE_LIMIT_DEFAULT_S
    return int(min(max(value, _RATE_LIMIT_MIN_S), _RATE_LIMIT_MAX_S))


def calculate_seconds_until_reset(last_reset_utc: str | None) -> int | None:
    """Return seconds until the next daily API reset, rolling a stale last_reset_utc forward; None when it is missing or unparseable."""
    if not last_reset_utc:
        return None
    try:
        last_reset = parse_iso_datetime(last_reset_utc)
        now_utc = dt_util.utcnow()
        # Whole days since the snapshot plus one, so a reset exactly at now counts as passed.
        periods = max((now_utc - last_reset) // timedelta(hours=24) + 1, 1)
        next_reset = last_reset + timedelta(hours=24) * periods
        result = int((next_reset - now_utc).total_seconds())
        return result if result > 0 else None
    except (ValueError, TypeError, OverflowError):
        return None


def should_block_manual_action(
    ratelimit_data: dict[str, Any], config_manager: ConfigurationManager, cost: int = 1,
) -> tuple[bool, str]:
    """Return (should_block, user_facing_reason), blocking a manual action of `cost` calls once quota reaches the bootstrap floor so the recovery sync can still run."""
    levels = QuotaLevels.build(ratelimit_data, config_manager)
    if not levels.reserve_enabled:
        _LOGGER.debug(
            "Rate Limit: quota reserve protection disabled, letting "
            "manual actions through",
        )
        return False, ""

    last_reset_utc = ratelimit_data.get("last_reset_utc")
    if not last_reset_utc:
        _LOGGER.debug(
            "Rate Limit: no reset time known yet, letting manual "
            "actions through to bootstrap rate-limit data",
        )
        return False, ""
    if predicted_next_reset(last_reset_utc) is None:
        _LOGGER.debug(
            "Rate Limit: could not parse last_reset_utc (%r), "
            "treating reset time as unknown",
            last_reset_utc,
        )

    remaining = ratelimit_data.get("remaining")

    _LOGGER.debug(
        "Rate Limit: bootstrap check, remaining=%s, threshold=%s",
        remaining, levels.manual_floor,
    )

    if levels.manual_holds(ratelimit_data, cost, dt_util.utcnow()):
        _rs = ratelimit_data.get("reset_seconds")
        reset_seconds = _rs if _rs is not None else 0

        if not reset_seconds and last_reset_utc:
            reset_seconds = calculate_seconds_until_reset(last_reset_utc) or 0

        if reset_seconds > 0:
            hours = reset_seconds // 3600
            minutes = (reset_seconds % 3600) // 60
            reset_info = f"reset in {hours}h {minutes}m"
        else:
            reset_info = "reset time unknown, will auto-recover after the next successful API response"

        reason = (
            f"API limit reached ({remaining} calls remaining). "
            f"All actions blocked to preserve auto-recovery capability. "
            f"Use the Tado app for emergency changes. "
            f"Integration will auto-recover at {reset_info}."
        )
        return True, reason

    return False, ""


async def async_check_bootstrap_reserve(
    hass: HomeAssistant,
    coordinator: TadoDataUpdateCoordinator | None = None,
    cost: int = 1,
) -> tuple[bool, str]:
    """Return (should_block, reason) for a manual action of `cost` calls; see `async_check_reserve_with_snapshot`."""
    blocked, reason, _snapshot = await async_check_reserve_with_snapshot(hass, coordinator, cost)
    return blocked, reason


async def async_check_reserve_with_snapshot(
    hass: HomeAssistant,
    coordinator: TadoDataUpdateCoordinator | None = None,
    cost: int = 1,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Load the rate-limit snapshot off the loop and gate on it; no coordinator or no snapshot lets the action through."""
    ratelimit_data: dict[str, Any] | None = None
    try:
        if coordinator is not None:
            config_manager = coordinator.config_manager
            ratelimit_data = await hass.async_add_executor_job(
                coordinator.data_loader.load_ratelimit_file,
            )
        else:
            _LOGGER.debug(
                "Rate Limit: bootstrap check called without coordinator, "
                "skipping",
            )
            return False, "", None

        if not ratelimit_data:
            return False, "", ratelimit_data

        blocked, reason = should_block_manual_action(ratelimit_data, config_manager, cost)
        return blocked, reason, ratelimit_data
    except (OSError, ValueError, KeyError, TypeError) as e:
        _LOGGER.debug(
            "Rate Limit: bootstrap check raised an exception (%s), "
            "letting the action through to be safe",
            e,
        )
        return False, "", None


async def async_show_api_limit_notification(hass: HomeAssistant, message: str) -> None:
    """Surface a persistent notification when manual actions are blocked by quota."""
    await hass.services.async_call(
        "persistent_notification",
        "create",
        {
            "title": "Tado CE: API Limit Reached",
            "message": message + "\n\n**Tip:** Use the official Tado app for emergency temperature changes.",
            "notification_id": "tado_ce_api_limit",
        },
    )


async def async_check_bootstrap_reserve_or_raise(
    hass: HomeAssistant,
    entity_name: str = "",
    coordinator: TadoDataUpdateCoordinator = None,  # type: ignore[assignment]
    cost: int = 1,
) -> None:
    """Raise HomeAssistantError and show a persistent notification when quota is at the reserve."""
    from homeassistant.exceptions import HomeAssistantError

    should_block, reason = await async_check_bootstrap_reserve(hass, coordinator=coordinator, cost=cost)
    if should_block:
        log_name = f" for {entity_name}" if entity_name else ""
        _LOGGER.warning(
            "Rate Limit: blocking manual action%s: %s",
            log_name, reason,
        )
        await async_show_api_limit_notification(hass, reason)
        raise HomeAssistantError(
            reason,
            translation_domain=DOMAIN,
            translation_key="api_quota_critically_low",
        )




def _find_reset_in_history(history: list[Any]) -> datetime | None:
    min_value = float("inf")
    min_time = None
    prev_value = None
    last_drop_time = None

    for state in history:
        try:
            value = int(state.state)
            state_time = state.last_changed

            if prev_value is not None and prev_value > 50:
                if value < prev_value * 0.2 or value < 10:
                    _LOGGER.debug(
                        "Rate Limit: detected reset in history (%s → %s at %s)",
                        prev_value, value, state_time,
                    )
                    last_drop_time = state_time

            if value < min_value:
                min_value = value
                min_time = state_time

            prev_value = value

        except (ValueError, TypeError):
            continue

    if last_drop_time is not None:
        return last_drop_time.replace(tzinfo=UTC) if last_drop_time.tzinfo is None else last_drop_time  # type: ignore[no-any-return]

    if min_time and min_value < 20:
        _LOGGER.debug(
            "Rate Limit: no clear reset in history, using minimum-value "
            "timestamp as a fallback (min=%s at %s)",
            min_value, min_time,
        )
        return min_time.replace(tzinfo=UTC) if min_time.tzinfo is None else min_time  # type: ignore[no-any-return]

    _LOGGER.debug(
        "Rate Limit: history did not contain a usable reset point "
        "(minimum value seen was %s)",
        min_value,
    )
    return None


def _resolve_api_usage_entity_id(hass: HomeAssistant, home_id: str | None) -> str:
    from homeassistant.helpers import entity_registry as er

    if home_id:
        target_uid = f"tado_ce_{home_id}_api_usage"
        registry = er.async_get(hass)
        entry = registry.async_get_entity_id("sensor", "tado_ce", target_uid)
        if entry:
            _LOGGER.debug(
                "Rate Limit: found API usage sensor via registry: %s "
                "(unique_id=%s)",
                entry, mask_unique_id(target_uid),
            )
            return entry
        _LOGGER.debug(
            "Rate Limit: registry has no entry for unique_id %s, "
            "falling back to default entity id",
            mask_unique_id(target_uid),
        )

    _LOGGER.debug("Rate Limit: using fallback entity id sensor.tado_ce_api_usage")
    return "sensor.tado_ce_api_usage"


async def async_detect_reset_from_history(hass: HomeAssistant, home_id: str | None = None) -> datetime | None:
    """Infer the most recent quota reset from the last 36 h of the API-usage sensor's recorder history, or None."""
    try:
        from homeassistant.components.recorder import get_instance
        from homeassistant.components.recorder.history import get_significant_states

        end_time = dt_util.utcnow()
        start_time = end_time - timedelta(hours=36)

        entity_id = _resolve_api_usage_entity_id(hass, home_id)

        def _get_history() -> dict[str, list[Any]]:
            result = get_significant_states(
                hass, start_time, end_time, [entity_id],
                significant_changes_only=False,
            )
            return dict(result) if result else {}

        states = await get_instance(hass).async_add_executor_job(_get_history)

        if not states or entity_id not in states:
            available_keys = list(states.keys()) if states else []
            _LOGGER.debug(
                "Rate Limit: no recorder history for %s "
                "(available keys: %s)",
                entity_id,
                available_keys[:5] if available_keys else "none",
            )
            return None

        history = states[entity_id]
        if len(history) < 10:
            _LOGGER.debug(
                "Rate Limit: %s only has %d history point(s), not "
                "enough for reset detection",
                entity_id, len(history),
            )
            return None

        return _find_reset_in_history(history)

    except ImportError:
        _LOGGER.debug(
            "Rate Limit: HA recorder component not available, "
            "skipping history-based reset detection",
        )
        return None
    except Exception as e:
        # Broad on purpose: history-based reset detection is an optional extra, the extrapolation fallback keeps rate limiting working.
        _LOGGER.debug(
            "Rate Limit: history-based reset detection failed (%s), "
            "falling back to extrapolation",
            e,
        )
        return None


def _recalculate_reset_fields(data: dict[str, Any], detected_reset: datetime) -> None:
    now_utc = dt_util.utcnow()
    next_reset = detected_reset + timedelta(hours=24)

    while next_reset <= now_utc:
        next_reset += timedelta(hours=24)

    seconds_until_reset = int((next_reset - now_utc).total_seconds())

    if seconds_until_reset > 0:
        hours = seconds_until_reset // 3600
        minutes = (seconds_until_reset % 3600) // 60
        data["reset_seconds"] = seconds_until_reset
        data["reset_at"] = next_reset.isoformat()
        data["reset_human"] = f"{hours}h {minutes}m" if hours > 0 else f"{minutes}m"


async def async_update_ratelimit_reset_time(
    hass: HomeAssistant,
    detected_reset: datetime,
    home_id: str | None = None,
    data_loader: DataLoader | None = None,
) -> None:
    """Store a reset time detected from HA history unless it matches or is older than the recorded one."""
    try:
        if data_loader is None:
            return

        cached = data_loader.get_cached("ratelimit")
        if not isinstance(cached, dict):
            return
        data = dict(cached)

        new_reset = detected_reset.strftime("%Y-%m-%dT%H:%M:%SZ")
        if data.get("last_reset_utc") == new_reset:
            return

        # History can hold yesterday's reset too; an older one would mark today's as already passed.
        try:
            is_not_newer = detected_reset <= parse_iso_datetime(data["last_reset_utc"])
        except (KeyError, ValueError, TypeError) as e:
            _LOGGER.debug("Rate Limit: recorded reset time not usable (%s), replacing it", e)
        else:
            if is_not_newer:
                _LOGGER.debug(
                    "Rate Limit: history reset %s UTC is not newer than the recorded one, keeping it",
                    detected_reset.strftime("%Y-%m-%d %H:%M"),
                )
                return

        data["last_reset_utc"] = new_reset
        _recalculate_reset_fields(data, detected_reset)

        await data_loader.async_update_store("ratelimit", data)

        _LOGGER.debug(
            "Rate Limit: updated quota reset time from HA history. "
            "%s UTC",
            detected_reset.strftime("%H:%M"),
        )

    except (OSError, ValueError) as e:
        _LOGGER.debug(
            "Rate Limit: could not update reset time (%s), keeping "
            "previously-cached value",
            e,
        )
