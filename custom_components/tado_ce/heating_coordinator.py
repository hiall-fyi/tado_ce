"""Coordinate heating cycle detection, storage and metrics for every zone."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .heating_analyzer import HeatingCycleAnalyzer
from .heating_detector import HeatingCycleDetector
from .heating_models import MIN_PREHEAT_RISE
from .heating_storage import HeatingCycleStorage
from .helpers import mask_home_id
from .thermal_analyzer import ThermalAnalyzer

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .heating_models import HeatingCycleConfig

_LOGGER = logging.getLogger(__name__)
RESUME_MAX_GAP = timedelta(minutes=30)



class HeatingCycleCoordinator(DataUpdateCoordinator):
    """Coordinate heating cycle detection and analysis for all zones."""

    def __init__(
        self,
        hass: HomeAssistant,
        home_id: str,
        config: HeatingCycleConfig,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"heating_cycle_{mask_home_id(home_id)}",
            update_interval=None,
        )
        self._home_id = home_id
        self._config = config
        self._storage = HeatingCycleStorage(hass, home_id)
        self._analyzer = HeatingCycleAnalyzer(config.min_cycles)
        self._second_order = ThermalAnalyzer(config.min_cycles)
        self._detectors: dict[str, HeatingCycleDetector] = {}
        self._zone_data: dict[str, dict[str, Any]] = {}
        self._zone_states: dict[str, dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    async def async_flush_storage(self) -> None:
        """Write the queued cycle history to disk at once."""
        await self._storage.async_flush()

    async def _async_update_data(self) -> dict[str, Any]:
        return self._zone_data

    async def async_setup(self) -> None:
        """Load storage, resume the cycles with a recent reading, close the others, and prime per-zone metrics."""
        _LOGGER.debug(
            "Heating Cycle: setting up cycle tracker for home %s",
            mask_home_id(self._home_id),
        )

        await self._storage.async_load()

        active_cycles = await self._storage.get_active_cycles()

        for zone_id, cycle in active_cycles.items():
            last_reading = cycle.temperature_readings[-1].time if cycle.temperature_readings else cycle.start_time
            if dt_util.utcnow() - last_reading > RESUME_MAX_GAP:
                cycle.interrupted = True
                cycle.interrupt_reason = "restart_gap"
                cycle.end_time = dt_util.utcnow()
                await self._storage.save_cycle(
                    zone_id, cycle,
                    window_days=self._config.rolling_window_days,
                )
                _LOGGER.info(
                    "Heating Cycle: zone %s heating cycle was ended at start-up because its last reading (%s) is more than %d minutes old",
                    zone_id,
                    last_reading.isoformat(),
                    RESUME_MAX_GAP.total_seconds() // 60,
                )
                continue
            detector = self._get_or_create_detector(zone_id)
            detector.resume_cycle(cycle)
            _LOGGER.debug(
                "Heating Cycle: zone %s resumed cycle started at %s",
                zone_id,
                cycle.start_time.isoformat(),
            )

        all_zone_ids = await self._storage.get_all_zone_ids()
        for zone_id in all_zone_ids:
            await self._async_update_zone_data(zone_id)

        _LOGGER.debug(
            "Heating Cycle: setup complete (%d zone(s) tracked)",
            len(all_zone_ids),
        )

    def _get_or_create_detector(self, zone_id: str) -> HeatingCycleDetector:
        if zone_id not in self._detectors:
            self._detectors[zone_id] = HeatingCycleDetector(zone_id, self._config)
        return self._detectors[zone_id]

    async def on_zone_update(
        self,
        zone_id: str,
        target_temp: float,
        current_temp: float,
        timestamp: datetime | None = None,
        *,
        source: str = "entity",
        track_cycle: bool = True,
        heating: bool | None = None,
    ) -> None:
        """Cache one zone's reading and, unless track_cycle is False, feed the cycle detector under the lock; heating adds this tick's evidence."""
        if timestamp is None:
            timestamp = dt_util.utcnow()

        _LOGGER.debug(
            "Heating Cycle: zone %s update, target=%.1f°C, current=%.1f°C",
            zone_id, target_temp, current_temp,
        )

        self._zone_states[zone_id] = {
            "current_temp": current_temp,
            "target_temp": target_temp,
            "timestamp": timestamp,
            "source": source,
        }

        self.async_set_updated_data(self._zone_data)

        if not track_cycle:
            return

        async with self._lock:
            detector = self._get_or_create_detector(zone_id)

            previous = detector.get_active_cycle()
            cycle_started = detector.check_setpoint_change(target_temp, timestamp, current_temp)

            if cycle_started:
                _LOGGER.debug(
                    "Heating Cycle: zone %s new cycle started "
                    "(target=%.1f°C, current=%.1f°C)",
                    zone_id, target_temp, current_temp,
                )
            if previous is not None and detector.get_active_cycle() is None:
                await self._storage.discard_active_cycle(zone_id)

            detector.on_temperature_update(current_temp, timestamp)
            detector.note_heating(heating)
            active_before = detector.get_active_cycle()

            completed_cycle = detector.check_cycle_complete()
            if completed_cycle:
                await self._storage.save_cycle(
                    zone_id, completed_cycle,
                    window_days=self._config.rolling_window_days,
                )
                _LOGGER.debug(
                    "Heating Cycle: zone %s cycle completed and saved",
                    zone_id,
                )
                await self._async_update_zone_data(zone_id)
            else:
                running = detector.get_active_cycle()
                if running is not None:
                    await self._storage.save_cycle(
                        zone_id, running,
                        window_days=self._config.rolling_window_days,
                    )
                elif active_before is not None:
                    await self._storage.discard_active_cycle(zone_id)

    async def on_zone_off(self, zone_id: str) -> None:
        """End a zone's running cycle when it is turned off, in memory and in storage."""
        async with self._lock:
            detector = self._detectors.get(zone_id)
            if detector is not None and detector.on_zone_off():
                await self._storage.discard_active_cycle(zone_id)

    @callback
    def clear_zone_state(self, zone_id: str, *, source: str | None = None) -> None:
        """Drop the cached temperatures for a zone that has no room reading, only if `source` (when given) wrote them."""
        state = self._zone_states.get(zone_id)
        if state is None or (source is not None and state.get("source") != source):
            return
        del self._zone_states[zone_id]
        _LOGGER.debug("Heating Cycle: zone %s has no room temperature, cleared its cached reading", zone_id)
        self.async_set_updated_data(self._zone_data)

    async def async_forget_zone(self, zone_id: str) -> bool:
        """Drop a zone's detector, cached readings, metrics and stored cycles; True when it held any."""
        async with self._lock:
            held = [
                self._detectors.pop(zone_id, None) is not None,
                self._zone_data.pop(zone_id, None) is not None,
                self._zone_states.pop(zone_id, None) is not None,
                self._storage.drop_zone(zone_id),
            ]
            if any(held):
                self.async_set_updated_data(self._zone_data)
        return any(held)

    async def check_timeouts(self) -> None:
        """Time out any active cycles whose completion criteria stalled."""
        async with self._lock:
            for zone_id, detector in self._detectors.items():
                running = detector.get_active_cycle()
                if running is not None and detector.check_cycle_timeout():
                    _LOGGER.debug(
                        "Heating Cycle: zone %s cycle timed out",
                        zone_id,
                    )
                    await self._storage.save_cycle(
                        zone_id, running,
                        window_days=self._config.rolling_window_days,
                    )
                    await self._async_update_zone_data(zone_id)

    async def _async_update_zone_data(self, zone_id: str) -> None:
        cycles = await self._storage.get_cycles(zone_id, self._config.rolling_window_days)

        # No completed cycle in the window: no record, so the sensors read it like a zone that never had one.
        if not cycles:
            self._zone_data.pop(zone_id, None)
            self.async_set_updated_data(self._zone_data)
            return

        metrics = self._analyzer.analyze_cycles(cycles)

        acceleration = self._second_order.calculate_acceleration(cycles)
        approach_factor = self._second_order.calculate_approach_factor(cycles)

        if metrics:
            self._zone_data[zone_id] = {
                **metrics,
                "acceleration": acceleration,
                "approach_factor": approach_factor,
            }
            _LOGGER.debug(
                "Heating Cycle: zone %s metrics, inertia=%.1f min, "
                "rate=%.2f °C/h, accel=%s °C/h², approach=%s%%, "
                "confidence=%s",
                zone_id,
                metrics["inertia_time"],
                metrics["heating_rate"],
                acceleration,
                approach_factor,
                metrics["confidence_score"],
            )
        else:
            self._zone_data[zone_id] = {
                "inertia_time": None,
                "heating_rate": None,
                "confidence_score": None,
                "cycle_count": len(cycles),
                "completed_count": len(cycles),
                "real_cycle_count": 0,
                "acceleration": None,
                "approach_factor": None,
            }
            _LOGGER.debug(
                "Heating Cycle: zone %s has %d stored cycle(s) but no metrics "
                "yet (too few, or none that raised the room by %.1f°C)",
                zone_id, len(cycles), MIN_PREHEAT_RISE,
            )

        self.async_set_updated_data(self._zone_data)

    def get_zone_data(self, zone_id: str) -> dict[str, Any] | None:
        """Return computed metrics for one zone, or None if no data yet."""
        return self._zone_data.get(zone_id)

    def get_zone_state(self, zone_id: str) -> dict[str, Any] | None:
        """Return cached current/target temperature snapshot: lets sensors read sync without blocking on storage."""
        return self._zone_states.get(zone_id)

    def estimate_preheat_time(
        self,
        zone_id: str,
        current_temp: float,
        target_temp: float,
    ) -> float | None:
        """Estimate preheat time in minutes, or None when there isn't enough data."""
        metrics = self._zone_data.get(zone_id)
        if not metrics:
            return None

        return self._analyzer.estimate_preheat_time(current_temp, target_temp, metrics)
