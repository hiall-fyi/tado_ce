"""Capture and restore zone state across overlay operations."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
import json
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .data_loader import DataLoader, make_store
from .helpers import get_zone_states, parse_iso_datetime

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.storage import Store

    from .config_manager import ConfigurationManager
    from .coordinator import TadoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

_STALE_THRESHOLD = timedelta(hours=24)

STORE_VERSION = 1
SAVE_DELAY = 5

# Consecutive overlay=null polls needed before the restoration event fires, so one partial or quota-reset response does not trigger it.
CONSECUTIVE_CLEARED_THRESHOLD = 2


@dataclass
class CapturedState:
    """Snapshot of one zone's state taken before an overlay operation."""

    zone_id: str
    entity_type: str
    temperature: float | None = None
    hvac_mode: str | None = None
    power: str | None = None
    overlay_type: str | None = None
    termination: dict[str, Any] | None = None
    fan_mode: str | None = None
    fan_key: str | None = None
    swing_mode: str | None = None
    horizontal_swing_mode: str | None = None
    captured_at: str = ""
    source: str = ""


def _state_to_dict(state: CapturedState) -> dict[str, Any]:
    return {
        "zone_id": state.zone_id,
        "entity_type": state.entity_type,
        "temperature": state.temperature,
        "hvac_mode": state.hvac_mode,
        "power": state.power,
        "overlay_type": state.overlay_type,
        "termination": state.termination,
        "fan_mode": state.fan_mode,
        "fan_key": state.fan_key,
        "swing_mode": state.swing_mode,
        "horizontal_swing_mode": state.horizontal_swing_mode,
        "captured_at": state.captured_at,
        "source": state.source,
    }


def _state_from_dict(data: dict[str, Any]) -> CapturedState:
    return CapturedState(
        zone_id=data.get("zone_id", ""),
        entity_type=data.get("entity_type", ""),
        temperature=data.get("temperature"),
        hvac_mode=data.get("hvac_mode"),
        power=data.get("power"),
        overlay_type=data.get("overlay_type"),
        termination=data.get("termination"),
        fan_mode=data.get("fan_mode"),
        fan_key=data.get("fan_key"),
        swing_mode=data.get("swing_mode"),
        horizontal_swing_mode=data.get("horizontal_swing_mode"),
        captured_at=data.get("captured_at", ""),
        source=data.get("source", ""),
    )


def _make_store_key(zone_id: str, entity_type: str) -> str:
    return f"{zone_id}:{entity_type}"


class StateRestoreManager:
    """Capture and restore one CapturedState per (zone, entity_type) pair."""

    def __init__(
        self,
        hass: HomeAssistant,
        config_manager: ConfigurationManager,
        data_loader: DataLoader,
    ) -> None:
        self._hass = hass
        self._config_manager = config_manager
        self._data_loader = data_loader
        self._coordinator: TadoDataUpdateCoordinator | None = None
        self._captured: dict[str, CapturedState] = {}
        self._lock = asyncio.Lock()
        # Whether a zone is treated as having an overlay: seeded True for loaded captures and kept True while the zone's expiry count runs.
        self._previous_overlay_states: dict[str, bool] = {}
        # Dropped when the overlay re-appears, the event fires, or restore, clear, clear_all or forget_zone runs.
        self._consecutive_cleared: dict[str, int] = {}
        self._store: Store[dict[str, Any]] = make_store(hass, data_loader.home_id, "state_restore", STORE_VERSION)

    def set_coordinator(self, coordinator: TadoDataUpdateCoordinator) -> None:
        """Wire the coordinator back-reference once it has been created."""
        self._coordinator = coordinator

    async def async_setup(self) -> None:
        """Load captured states from the Store, drop entries older than 24 h and arm the overlay flag of each kept one."""
        try:
            raw: dict[str, Any] | list[Any] | None = await self._store.async_load()
        except (HomeAssistantError, OSError, json.JSONDecodeError) as e:
            # A corrupt storage file must not block integration setup.
            _LOGGER.warning(
                "State Restore: could not load persisted state (%s), "
                "starting fresh, in-progress overlay restorations will be lost",
                e,
            )
            return

        if not raw or not isinstance(raw, dict):
            _LOGGER.debug("State Restore: no persisted state, starting fresh")
            return

        now = dt_util.utcnow()
        loaded = 0
        purged = 0
        for key, entry in raw.items():
            if not isinstance(entry, dict):
                continue
            state = _state_from_dict(entry)
            if state.captured_at:
                try:
                    captured_dt = parse_iso_datetime(state.captured_at)
                    if now - captured_dt > _STALE_THRESHOLD:
                        purged += 1
                        continue
                except (ValueError, TypeError):
                    # An entry whose timestamp cannot be parsed is kept, because losing a capture is worse than keeping a stale one.
                    pass
            self._captured[key] = state
            # A restored capture is presumed to still have its overlay until a poll says otherwise.
            self._previous_overlay_states[state.zone_id] = True
            loaded += 1

        if loaded or purged:
            _LOGGER.debug(
                "State Restore: restored %d captured state(s), "
                "purged %d stale entry(ies)",
                loaded, purged,
            )
        if purged:
            self._schedule_persist()

    async def async_shutdown(self) -> None:
        """Save the captured states to the Store at once, without the save delay."""
        async with self._lock:
            data = {key: _state_to_dict(state) for key, state in self._captured.items()}
        await self._store.async_save(data)
        _LOGGER.debug("State Restore: state persisted on shutdown")

    async def capture(
        self,
        zone_id: str,
        entity_type: str,
        source: str,
    ) -> bool:
        """Snapshot the zone's current state unless one is already captured, returning True only when a new snapshot was stored."""
        key = _make_store_key(zone_id, entity_type)

        async with self._lock:
            if key in self._captured:
                _LOGGER.debug(
                    "State Restore: %s already captured by %s, "
                    "keeping the original pre-overlay state",
                    key, self._captured[key].source,
                )
                return False

            if not self._coordinator:
                _LOGGER.warning(
                    "State Restore: cannot capture %s, coordinator not "
                    "wired up yet, restoration will be unavailable for "
                    "this overlay",
                    key,
                )
                return False

            coord_data = self._coordinator.data or {}
            zone_states = get_zone_states(coord_data)
            zone_data = zone_states.get(zone_id) or zone_states.get(str(zone_id))

            if not zone_data:
                _LOGGER.debug(
                    "State Restore: no zone data for zone %s yet, "
                    "skipping capture, restoration will be unavailable",
                    zone_id,
                )
                return False

            state = self._extract_state(zone_id, entity_type, zone_data, source)
            self._captured[key] = state
            self._schedule_persist()

            _LOGGER.debug(
                "State Restore: captured %s (temp=%s, power=%s, "
                "overlay=%s, source=%s)",
                key, state.temperature, state.power, state.overlay_type, source,
            )
            return True

    async def restore(
        self,
        zone_id: str,
        entity_type: str,
    ) -> CapturedState | None:
        """Consume and return the captured state for one zone, or None; also resets the zone's expiry tracking."""
        key = _make_store_key(zone_id, entity_type)

        async with self._lock:
            state = self._captured.pop(key, None)
            # The next capture of this zone must not inherit a running expiry count, nor an armed overlay flag once no capture of the zone remains.
            self._reset_overlay_tracking(zone_id)
            if state:
                self._schedule_persist()
                _LOGGER.debug("State Restore: consumed %s for restoration", key)
            return state

    async def forget_zone(self, zone_id: str) -> bool:
        """Drop a zone's captures and poll counters so a later restore can't apply another room's snapshot; True when any was held."""
        async with self._lock:
            to_drop = [k for k in self._captured if k.split(":", 1)[0] == zone_id]
            for k in to_drop:
                del self._captured[k]
            if to_drop:
                self._schedule_persist()
            overlay, cleared = self._reset_overlay_tracking(zone_id)
        _LOGGER.debug("State Restore: forgot zone %s (%d capture(s))", zone_id, len(to_drop))
        # A False overlay flag is the steady state of every zone, so only a True one counts as held.
        return bool(to_drop) or bool(overlay) or cleared is not None

    async def peek(
        self,
        zone_id: str,
        entity_type: str,
    ) -> CapturedState | None:
        """Return the captured state without consuming it."""
        key = _make_store_key(zone_id, entity_type)
        async with self._lock:
            return self._captured.get(key)

    async def clear(self, zone_id: str, entity_type: str) -> None:
        """Drop the capture for one zone and entity type and reset the zone's expiry tracking."""
        key = _make_store_key(zone_id, entity_type)
        async with self._lock:
            if self._captured.pop(key, None):
                self._schedule_persist()
                _LOGGER.debug("State Restore: cleared %s", key)
            # The next capture of this zone must not inherit a running expiry count, nor an armed overlay flag once no capture of the zone remains.
            self._reset_overlay_tracking(zone_id)

    def _reset_overlay_tracking(self, zone_id: str) -> tuple[bool | None, int | None]:
        cleared = self._consecutive_cleared.pop(zone_id, None)
        if any(c.zone_id == zone_id for c in self._captured.values()):
            return None, cleared
        return self._previous_overlay_states.pop(zone_id, None), cleared

    async def clear_all(self) -> None:
        """Drop every captured state and all expiry tracking."""
        async with self._lock:
            # The next captures must not inherit a running expiry count or an armed overlay flag.
            self._consecutive_cleared.clear()
            self._previous_overlay_states.clear()
            if self._captured:
                count = len(self._captured)
                self._captured.clear()
                self._schedule_persist()
                _LOGGER.info(
                    "State Restore: cleared all %d captured state(s), "
                    "no overlay restorations are pending",
                    count,
                )

    def on_poll_update(self, coordinator_data: dict[str, Any]) -> None:
        """Fire a restoration event once a zone's overlay has been gone for CONSECUTIVE_CLEARED_THRESHOLD consecutive polls."""
        zone_states = get_zone_states(coordinator_data)

        for key, captured in list(self._captured.items()):
            zone_id = captured.zone_id
            zone_data = zone_states.get(zone_id) or zone_states.get(str(zone_id))

            has_overlay = bool(zone_data and zone_data.get("overlay"))
            had_overlay = self._previous_overlay_states.get(zone_id, False)

            if has_overlay:
                # The overlay re-appeared, so the counter restarts and transient blips do not add up across unrelated polls.
                self._consecutive_cleared.pop(zone_id, None)
                continue

            if not had_overlay:
                continue

            count = self._consecutive_cleared.get(zone_id, 0) + 1
            self._consecutive_cleared[zone_id] = count

            if count < CONSECUTIVE_CLEARED_THRESHOLD:
                _LOGGER.debug(
                    "State Restore: zone %s overlay missing on poll %d/%d, "
                    "waiting for confirmation before firing restoration event",
                    zone_id, count, CONSECUTIVE_CLEARED_THRESHOLD,
                )
                continue

            if key in self._captured:
                _LOGGER.info(
                    "State Restore: zone %s overlay cleared (confirmed across "
                    "%d consecutive polls), restoration now available for "
                    "the captured pre-overlay state",
                    zone_id, count,
                )
                self._fire_restoration_event(captured, zone_data)
                self._captured.pop(key, None)
                self._consecutive_cleared.pop(zone_id, None)
                self._schedule_persist()

        for zone_id_str in zone_states:
            zd = zone_states[zone_id_str]
            # Stay armed while the confirmation counter runs, else the flag drops after poll one and the threshold is unreachable.
            self._previous_overlay_states[zone_id_str] = bool(zd and zd.get("overlay")) or zone_id_str in self._consecutive_cleared

    def _fire_restoration_event(
        self,
        captured: CapturedState,
        zone_data: dict[str, Any] | None,
    ) -> None:
        zone_name = ""
        if zone_data:
            zone_name = zone_data.get("name", "")

        self._hass.bus.async_fire(
            "tado_ce_state_restoration_available",
            {
                "zone_id": captured.zone_id,
                "zone_name": zone_name,
                "entity_type": captured.entity_type,
                "captured_temperature": captured.temperature,
                "captured_hvac_mode": captured.hvac_mode,
                "source": captured.source,
            },
        )

    def _extract_state(
        self,
        zone_id: str,
        entity_type: str,
        zone_data: dict[str, Any],
        source: str,
    ) -> CapturedState:
        setting = zone_data.get("setting") or {}
        overlay = zone_data.get("overlay")
        overlay_type = zone_data.get("overlayType")

        power = setting.get("power")
        temperature = (setting.get("temperature") or {}).get("celsius")

        termination: dict[str, Any] | None = None
        if overlay and isinstance(overlay, dict):
            termination = overlay.get("termination")

        # A heating zone has no hvac_mode field, so it is derived from power and overlay type in the shape the climate entity expects.
        hvac_mode: str | None = None
        if entity_type in ("climate_heating", "climate_ac"):
            if entity_type == "climate_ac":
                hvac_mode = setting.get("mode")
            elif power == "ON":
                hvac_mode = "heat" if overlay_type == "MANUAL" else "auto"
            elif overlay_type == "MANUAL":
                hvac_mode = "off"
            else:
                hvac_mode = "auto"

        fan_mode: str | None = None
        fan_key: str | None = None
        swing_mode: str | None = None
        horizontal_swing_mode: str | None = None
        if entity_type == "climate_ac":
            # The payload field is fanLevel or fanSpeed; fan_key remembers which one this unit uses so the restore writes the same key.
            if setting.get("fanLevel") is not None:
                fan_mode, fan_key = setting["fanLevel"], "fanLevel"
            elif setting.get("fanSpeed") is not None:
                fan_mode, fan_key = setting["fanSpeed"], "fanSpeed"
            swing_mode = setting.get("verticalSwing")
            horizontal_swing_mode = setting.get("horizontalSwing")

        return CapturedState(
            zone_id=zone_id,
            entity_type=entity_type,
            temperature=temperature,
            hvac_mode=hvac_mode,
            power=power,
            overlay_type=overlay_type,
            termination=termination,
            fan_mode=fan_mode,
            fan_key=fan_key,
            swing_mode=swing_mode,
            horizontal_swing_mode=horizontal_swing_mode,
            captured_at=dt_util.utcnow().isoformat(),
            source=source,
        )

    def _schedule_persist(self) -> None:
        self._store.async_delay_save(
            lambda: {key: _state_to_dict(s) for key, s in self._captured.items()},
            SAVE_DELAY,
        )
