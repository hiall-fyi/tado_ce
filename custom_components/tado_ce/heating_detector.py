"""Per-zone state machine that delimits one heating cycle from setpoint rise to target or timeout."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging

from homeassistant.util import dt as dt_util

from .heating_models import HeatingCycle, HeatingCycleConfig, HeatingCycleReading

_LOGGER = logging.getLogger(__name__)

MAX_CYCLE_DURATION = timedelta(hours=6)


class HeatingCycleDetector:
    """Detect the start and end of a heating cycle for a single zone, following its target."""

    def __init__(self, zone_id: str, config: HeatingCycleConfig) -> None:
        self._zone_id = zone_id
        self._config = config
        self._active_cycle: HeatingCycle | None = None
        self._last_target_temp: float | None = None

    def check_setpoint_change(
        self,
        new_target: float,
        timestamp: datetime,
        current_temp: float | None = None,
    ) -> bool:
        """Start a cycle on a raised setpoint, or on the first reading or the first one after a turn-on when already below target; an active cycle keeps running on a raise and is retargeted, left alone or dropped on a lowering; True when one started."""
        _LOGGER.debug(
            "Heating Detector: zone %s check_setpoint_change, "
            "last_target=%s, new_target=%.1f, current_temp=%s",
            self._zone_id,
            self._last_target_temp,
            new_target,
            current_temp,
        )

        if self._last_target_temp is None:
            self._last_target_temp = new_target

            if current_temp is not None and current_temp < new_target - 0.1:
                _LOGGER.info(
                    "Heating Detector: zone %s below target on its first "
                    "reading or after it was turned back on (current %.1f°C < target %.1f°C), "
                    "starting cycle",
                    self._zone_id,
                    current_temp,
                    new_target,
                )
                self._active_cycle = HeatingCycle(
                    zone_id=self._zone_id,
                    start_time=timestamp,
                    end_time=None,
                    start_temp=current_temp,
                    target_temp=new_target,
                    first_rise_time=None,
                    first_rise_temp=None,
                    temperature_readings=[HeatingCycleReading(time=timestamp, temp=current_temp)],
                    completed=False,
                    interrupted=False,
                    interrupt_reason=None,
                )
                return True
            return False

        cycle = self._active_cycle
        if cycle is not None:
            old_target = cycle.target_temp
            if new_target > old_target:
                cycle.target_temp = new_target
                _LOGGER.debug(
                    "Heating Detector: zone %s cycle follows the raised target %.1f → %.1f°C",
                    self._zone_id,
                    old_target,
                    new_target,
                )
            elif new_target < old_target:
                start = cycle.start_temp
                if start is None:
                    cycle.target_temp = new_target
                elif round(start - new_target, 2) >= 1.0:
                    _LOGGER.debug(
                        "Heating Detector: zone %s discarding cycle, target lowered %.1f → %.1f°C "
                        "at least 1.0°C below its start %.1f°C",
                        self._zone_id,
                        old_target,
                        new_target,
                        start,
                    )
                    self._active_cycle = None
                elif round(new_target - start, 2) <= 0.1:
                    _LOGGER.debug(
                        "Heating Detector: zone %s ignoring lowered target %.1f → %.1f°C, "
                        "within 0.1°C of the cycle start %.1f°C",
                        self._zone_id,
                        old_target,
                        new_target,
                        start,
                    )
                else:
                    cycle.target_temp = new_target
                    _LOGGER.debug(
                        "Heating Detector: zone %s cycle retargeted to the lowered target %.1f → %.1f°C",
                        self._zone_id,
                        old_target,
                        new_target,
                    )
            self._last_target_temp = new_target
            return False

        if new_target > self._last_target_temp:
            _LOGGER.debug(
                "Heating Detector: zone %s setpoint raised %.1f → "
                "%.1f°C, starting a new cycle",
                self._zone_id,
                self._last_target_temp,
                new_target,
            )

            self._active_cycle = HeatingCycle(
                zone_id=self._zone_id,
                start_time=timestamp,
                end_time=None,
                start_temp=None,  # Will be set on first temp update
                target_temp=new_target,
                first_rise_time=None,
                first_rise_temp=None,
                temperature_readings=[],
                completed=False,
                interrupted=False,
                interrupt_reason=None,
            )
            self._last_target_temp = new_target

            _LOGGER.debug(
                "Heating Detector: zone %s started a new cycle, "
                "target %.1f°C",
                self._zone_id,
                new_target,
            )
            return True

        self._last_target_temp = new_target
        return False

    def on_temperature_update(self, temp: float, timestamp: datetime) -> None:
        """Record a reading on the active cycle, merging readings under 2 seconds apart and capping them at 100."""
        if not self._active_cycle:
            return

        if self._active_cycle.start_temp is None:
            self._active_cycle.start_temp = temp
            _LOGGER.debug(
                "Heating Detector: zone %s cycle start_temp set to "
                "%.1f°C",
                self._zone_id,
                temp,
            )

        # HomeKit events and cloud polls can land in the same second, and duplicate timestamps distort the rate, so a gap under 2s replaces the last reading.
        if self._active_cycle.temperature_readings:
            last = self._active_cycle.temperature_readings[-1]
            if abs((timestamp - last.time).total_seconds()) < 2:
                self._active_cycle.temperature_readings[-1] = HeatingCycleReading(
                    time=timestamp, temp=temp,
                )
                return

        if len(self._active_cycle.temperature_readings) < 100:
            self._active_cycle.temperature_readings.append(
                HeatingCycleReading(time=timestamp, temp=temp),
            )
        else:
            # At the 100 reading cap the last reading is replaced so the newest point is kept.
            self._active_cycle.temperature_readings[-1] = HeatingCycleReading(
                time=timestamp,
                temp=temp,
            )

        if self._active_cycle.first_rise_time is None and self._active_cycle.start_temp is not None:
            temp_increase = temp - self._active_cycle.start_temp
            if temp_increase >= self._config.inertia_threshold_celsius:
                self._active_cycle.first_rise_time = timestamp
                self._active_cycle.first_rise_temp = temp
                _LOGGER.debug(
                    "Heating Detector: zone %s first rise observed "
                    "at %.1f°C (+%.2f°C from start)",
                    self._zone_id,
                    temp,
                    temp_increase,
                )

    def note_heating(self, heating: bool | None) -> None:
        """Add this tick's heating evidence to the active cycle; None means the feeder has no signal."""
        if heating is None or not self._active_cycle:
            return
        self._active_cycle.heating_seen = bool(self._active_cycle.heating_seen) or heating

    def check_cycle_complete(self) -> HeatingCycle | None:
        """Check if the active cycle is complete; returns it, ended at the first reading at or above the target, when target is reached; None otherwise or when no heating was seen."""
        if not self._active_cycle:
            return None

        if not self._active_cycle.temperature_readings:
            return None

        current_temp = self._active_cycle.temperature_readings[-1].temp
        if current_temp >= self._active_cycle.target_temp:
            if self._active_cycle.heating_seen is False:
                _LOGGER.debug(
                    "Heating Detector: zone %s discarding cycle, no heating "
                    "seen while it ran (%s°C to %.1f°C)",
                    self._zone_id,
                    self._active_cycle.start_temp,
                    self._active_cycle.target_temp,
                )
                self._active_cycle = None
                return None

            # The rise ended when the room first reached the target, whatever the target did afterwards, so later readings are dropped.
            readings = self._active_cycle.temperature_readings
            end_time = next(r.time for r in readings if r.temp >= self._active_cycle.target_temp)
            self._active_cycle.end_time = end_time
            self._active_cycle.temperature_readings = [r for r in readings if r.time <= end_time]

            start_temp = self._active_cycle.start_temp
            target_temp = self._active_cycle.target_temp

            if start_temp is not None and start_temp < target_temp - 0.1:
                self._active_cycle.completed = True
                completed = self._active_cycle
                self._active_cycle = None

                _LOGGER.info(
                    "Heating Detector: zone %s cycle completed, "
                    "duration %.1f min, %.1f°C → %.1f°C",
                    self._zone_id,
                    (completed.end_time - completed.start_time).total_seconds() / 60,  # type: ignore[operator]
                    start_temp,
                    target_temp,
                )
                return completed
            _LOGGER.debug(
                "Heating Detector: zone %s discarding cycle, "
                "start_temp (%.1f°C) was already at or above target "
                "(%.1f°C), no actual heating occurred",
                self._zone_id,
                start_temp or 0,
                target_temp,
            )
            self._active_cycle = None
            return None

        return None

    def check_cycle_timeout(self) -> bool:
        """Check if active cycle has timed out; returns True when timed out and cycle was closed."""
        if not self._active_cycle:
            return False

        age = dt_util.utcnow() - self._active_cycle.start_time
        if age > MAX_CYCLE_DURATION:
            self._active_cycle.interrupted = True
            self._active_cycle.interrupt_reason = "timeout"
            self._active_cycle.end_time = dt_util.utcnow()

            _LOGGER.debug(
                "Heating Detector: zone %s cycle timed out after "
                "%.1f hour(s), marking interrupted, expected target "
                "never reached",
                self._zone_id,
                age.total_seconds() / 3600,
            )

            self._active_cycle = None
            return True

        return False

    def resume_cycle(self, cycle: HeatingCycle) -> None:
        """Re-attach an in-progress cycle after HA restart so analysis continues."""
        self._active_cycle = cycle
        self._last_target_temp = cycle.target_temp

        _LOGGER.info(
            "Heating Detector: zone %s resumed in-progress cycle "
            "started %s",
            self._zone_id,
            cycle.start_time.isoformat(),
        )

    def on_zone_off(self) -> bool:
        """Drop the active cycle and forget the last target so the next ON starts through the first-call branch; True when a cycle was dropped."""
        cycle = self._active_cycle
        self._active_cycle = None
        self._last_target_temp = None
        if cycle is None:
            return False
        _LOGGER.debug(
            "Heating Detector: zone %s turned off, dropping its cycle (start %s°C)",
            self._zone_id,
            cycle.start_temp,
        )
        return True

    def get_active_cycle(self) -> HeatingCycle | None:
        """Return the cycle in progress, if any."""
        return self._active_cycle
