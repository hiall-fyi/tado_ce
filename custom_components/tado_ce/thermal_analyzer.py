"""Second-order heating dynamics, acceleration and approach factor, for preheat estimation."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .heating_models import HeatingCycle, HeatingCycleReading

_LOGGER = logging.getLogger(__name__)

_MIN_READINGS_PER_HALF = 3
_MIN_RATE_THRESHOLD = 0.001
_MIN_READINGS_FOR_ANALYSIS = 6
_MIN_READINGS_FOR_REGRESSION = 2
_MIN_READINGS_FOR_EXPONENTIAL = 20
_MIN_DURATION_HOURS = 0.1
_MIN_TEMP_DELTA = 0.5  # °C
_REGRESSION_EPSILON = 0.001
_SLOPE_EPSILON = -0.001  # a heating slope is more negative than this
_LOG_DIFF_EPSILON = 0.05
_APPROACH_VALIDATION_DIFF = 0.3
_MIN_READINGS_FOR_POINT_BASED = 2
_MIN_TIME_SPAN_MINUTES = 0.5
_ACCELERATION_MAX = 50.0  # °C/h²
_RATE_MAX_VALID = 15.0  # °C/h
_DEDUP_THRESHOLD_SECONDS = 2


def _deduplicate_readings(
    readings: list[HeatingCycleReading],
) -> list[HeatingCycleReading]:
    # HomeKit events and cloud polls can land in the same second and distort the rates, so the last reading inside the threshold is kept.
    if not readings:
        return []
    sorted_readings = sorted(readings, key=lambda r: r.time)
    deduped: list[HeatingCycleReading] = [sorted_readings[0]]
    for r in sorted_readings[1:]:
        if abs((r.time - deduped[-1].time).total_seconds()) >= _DEDUP_THRESHOLD_SECONDS:
            deduped.append(r)
        else:
            deduped[-1] = r
    return deduped


class ThermalAnalyzer:
    """Derive heating acceleration and approach factor from completed heating cycles."""

    def __init__(self, min_cycles: int = 3) -> None:
        self._min_cycles = min_cycles

    def calculate_acceleration(
        self,
        cycles: list[HeatingCycle],
    ) -> float | None:
        """Return the average heating acceleration in °C/h² over the valid cycles, or None without enough data."""
        valid_cycles = [
            c
            for c in cycles
            if c.completed
            and c.start_temp is not None
            and c.start_temp < c.target_temp - 0.1
        ]

        if len(valid_cycles) < self._min_cycles:
            return None

        accelerations = []

        for cycle in valid_cycles:
            accel = self._calculate_cycle_acceleration(cycle)
            if accel is not None:
                accelerations.append(accel)

        if not accelerations:
            return None

        avg_acceleration = sum(accelerations) / len(accelerations)

        _LOGGER.debug(
            "Thermal Analyzer: heating acceleration averaged across "
            "%d cycles: %.2f °C/h²",
            len(accelerations),
            avg_acceleration,
        )

        return round(avg_acceleration, 2)

    def _calculate_cycle_acceleration(
        self,
        cycle: HeatingCycle,
    ) -> float | None:
        readings = _deduplicate_readings(cycle.temperature_readings)

        if len(readings) < _MIN_READINGS_FOR_ANALYSIS:
            return None

        third = len(readings) // 3

        initial_readings = readings[:third]
        initial_rate = self._calculate_rate_from_readings(initial_readings)

        final_readings = [r for r in readings[2 * third :] if r.temp < cycle.target_temp - 0.1]

        if len(final_readings) < _MIN_READINGS_FOR_REGRESSION:
            final_readings = readings[2 * third :]

        final_rate = self._calculate_rate_from_readings(final_readings)

        if initial_rate is None or final_rate is None:
            return None

        if not readings:
            return None

        duration_hours = (readings[-1].time - readings[0].time).total_seconds() / 3600

        if duration_hours < _MIN_DURATION_HOURS:
            return None

        # The rates come in °C/min and are converted to °C/h.
        initial_rate_h = initial_rate * 60
        final_rate_h = final_rate * 60

        if abs(initial_rate_h) > _RATE_MAX_VALID or abs(final_rate_h) > _RATE_MAX_VALID:
            _LOGGER.debug(
                "Thermal Analyzer: skipped cycle, extreme rate "
                "(initial %.1f, final %.1f °C/h) suggests near-zero "
                "time deltas in readings",
                initial_rate_h, final_rate_h,
            )
            return None

        acceleration = (final_rate_h - initial_rate_h) / duration_hours

        if abs(acceleration) > _ACCELERATION_MAX:
            _LOGGER.debug(
                "Thermal Analyzer: skipped cycle, acceleration %.1f "
                "°C/h² exceeds the ±%.0f sanity bound",
                acceleration, _ACCELERATION_MAX,
            )
            return None

        return acceleration

    def _calculate_rate_from_readings(
        self,
        readings: list[HeatingCycleReading],
    ) -> float | None:
        if len(readings) < _MIN_READINGS_FOR_REGRESSION:
            return None

        times = [(r.time - readings[0].time).total_seconds() / 60 for r in readings]
        temps = [r.temp for r in readings]

        n = len(readings)
        sum_t = sum(times)
        sum_temp = sum(temps)
        sum_t_temp = sum(t * temp for t, temp in zip(times, temps, strict=True))
        sum_t2 = sum(t * t for t in times)

        denominator = n * sum_t2 - sum_t * sum_t

        if abs(denominator) < _REGRESSION_EPSILON:
            return None

        # The times are in minutes, so the slope is in °C/min.
        rate = (n * sum_t_temp - sum_t * sum_temp) / denominator

        return rate

    def calculate_approach_factor(
        self,
        cycles: list[HeatingCycle],
    ) -> float | None:
        """Return the average approach factor as a percentage from 0 to 200, or None without enough data."""
        valid_cycles = [
            c
            for c in cycles
            if c.completed
            and c.start_temp is not None
            and c.start_temp < c.target_temp - 0.1
        ]

        if len(valid_cycles) < self._min_cycles:
            return None

        factors = []

        for cycle in valid_cycles:
            factor = self._calculate_cycle_approach_factor(cycle)
            if factor is not None:
                factors.append(factor)

        if not factors:
            return None

        avg_factor = sum(factors) / len(factors)

        _LOGGER.debug(
            "Thermal Analyzer: approach factor averaged across %d "
            "cycles: %.1f%%",
            len(factors),
            avg_factor * 100,
        )

        return round(avg_factor * 100, 1)

    def _calculate_cycle_approach_factor(
        self,
        cycle: HeatingCycle,
    ) -> float | None:
        readings = _deduplicate_readings(cycle.temperature_readings)

        if len(readings) < _MIN_READINGS_FOR_ANALYSIS or cycle.start_temp is None:
            _LOGGER.debug(
                "Thermal Analyzer: skipped cycle, only %d readings "
                "or missing start_temp (need ≥ %d)",
                len(readings), _MIN_READINGS_FOR_ANALYSIS,
            )
            return None

        temp_delta = cycle.target_temp - cycle.start_temp

        if temp_delta < _MIN_TEMP_DELTA:
            _LOGGER.debug(
                "Thermal Analyzer: skipped cycle, temperature delta "
                "%.2f°C below the %.1f°C minimum",
                temp_delta, _MIN_TEMP_DELTA,
            )
            return None

        factor = self._calculate_approach_factor_rate_ratio(cycle, readings, temp_delta)

        if factor is not None:
            if len(readings) >= _MIN_READINGS_FOR_EXPONENTIAL:
                exp_factor = self._calculate_approach_factor_exponential(
                    cycle,
                    readings,
                    temp_delta,
                )
                if exp_factor is not None:
                    diff = abs(factor - exp_factor)
                    if diff > _APPROACH_VALIDATION_DIFF:
                        _LOGGER.debug(
                            "Thermal Analyzer: rate-ratio (%.2f) and "
                            "exponential (%.2f) approach factors "
                            "diverge by %.2f, blending 70/30",
                            factor,
                            exp_factor,
                            diff,
                        )
                        factor = factor * 0.7 + exp_factor * 0.3

            return factor

        return self._calculate_approach_factor_point_based(cycle, readings, temp_delta)

    def _calculate_approach_factor_rate_ratio(
        self,
        cycle: HeatingCycle,
        readings: list[HeatingCycleReading],
        temp_delta: float,
    ) -> float | None:
        mid_temp = cycle.start_temp + temp_delta * 0.5  # type: ignore[operator]

        first_half = [r for r in readings if r.temp < mid_temp]
        second_half = [r for r in readings if r.temp >= mid_temp]

        if len(first_half) < _MIN_READINGS_PER_HALF or len(second_half) < _MIN_READINGS_PER_HALF:
            _LOGGER.debug(
                "Thermal Analyzer: rate-ratio method skipped, "
                "first half %d readings, second half %d (need ≥ %d "
                "each)",
                len(first_half),
                len(second_half),
                _MIN_READINGS_PER_HALF,
            )
            return None

        first_half = sorted(first_half, key=lambda r: r.time)
        second_half = sorted(second_half, key=lambda r: r.time)

        rate_first = self._calculate_average_rate(first_half)
        rate_second = self._calculate_average_rate(second_half)

        if rate_first is None:
            _LOGGER.debug(
                "Thermal Analyzer: rate-ratio method skipped, "
                "first-half rate could not be computed",
            )
            return None

        if rate_first <= _MIN_RATE_THRESHOLD:
            _LOGGER.debug(
                "Thermal Analyzer: rate-ratio method skipped, "
                "first-half rate %.6f °C/min below the noise threshold",
                rate_first,
            )
            return None

        if rate_second is None:
            rate_second = 0.0

        factor = rate_second / rate_first

        factor = max(0.0, min(2.0, factor))

        _LOGGER.debug(
            "Thermal Analyzer: rate-ratio method, first %.4f, "
            "second %.4f °C/min → factor %.2f",
            rate_first,
            rate_second,
            factor,
        )

        return factor

    def _calculate_average_rate(
        self,
        readings: list[HeatingCycleReading],
    ) -> float | None:
        if len(readings) < _MIN_READINGS_FOR_REGRESSION:
            return None

        temp_change = readings[-1].temp - readings[0].temp
        time_change = (readings[-1].time - readings[0].time).total_seconds() / 60

        if time_change < _MIN_TIME_SPAN_MINUTES:
            return None

        return temp_change / time_change

    def _linearize_approach_data(
        self,
        valid_data: list[tuple[float, float]],
        target: float,
    ) -> float | None:
        import math

        # For T(t) = T_target - A * exp(-t/tau), ln(T_target - T) = ln(A) - t/tau, so the regression slope is -1/tau.
        log_diffs = []
        log_times = []
        for t, temp in valid_data:
            diff = target - temp
            if diff > _LOG_DIFF_EPSILON:
                log_diffs.append(math.log(diff))
                log_times.append(t)

        if len(log_diffs) < 10:
            return None

        n = len(log_diffs)
        sum_t = sum(log_times)
        sum_log = sum(log_diffs)
        sum_t_log = sum(t * log for t, log in zip(log_times, log_diffs, strict=True))
        sum_t2 = sum(t * t for t in log_times)

        denominator = n * sum_t2 - sum_t * sum_t
        if abs(denominator) < _REGRESSION_EPSILON:
            return None

        slope = (n * sum_t_log - sum_t * sum_log) / denominator

        if slope >= _SLOPE_EPSILON:
            return None

        return -1.0 / slope  # minutes

    def _calculate_approach_factor_exponential(
        self,
        cycle: HeatingCycle,
        readings: list[HeatingCycleReading],
        temp_delta: float,
    ) -> float | None:
        if len(readings) < _MIN_READINGS_FOR_EXPONENTIAL:
            return None

        sorted_readings = sorted(readings, key=lambda r: r.time)

        base_time = sorted_readings[0].time
        times = [(r.time - base_time).total_seconds() / 60 for r in sorted_readings]
        temps = [r.temp for r in sorted_readings]

        temp_range = max(temps) - min(temps)
        if temp_range < _MIN_TEMP_DELTA:
            return None

        target = cycle.target_temp

        valid_data = [
            (t, temp)
            for t, temp in zip(times, temps, strict=True)
            if temp < target - 0.1
        ]

        if len(valid_data) < 10:
            return None

        try:
            tau = self._linearize_approach_data(valid_data, target)
            if tau is None or tau <= 0:
                return None

            cycle_duration = times[-1] - times[0]
            if cycle_duration <= 0:
                return None

            expected_tau = cycle_duration / 3
            factor = max(0.0, min(2.0, expected_tau / tau))

            _LOGGER.debug(
                "Thermal Analyzer: exponential method, τ=%.1f min, "
                "expected τ=%.1f min → factor %.2f",
                tau, expected_tau, factor,
            )

            return factor

        except (ValueError, ZeroDivisionError) as e:
            _LOGGER.debug(
                "Thermal Analyzer: exponential method skipped (%s)",
                e,
            )
            return None

    def _calculate_approach_factor_point_based(
        self,
        cycle: HeatingCycle,
        readings: list[HeatingCycleReading],
        temp_delta: float,
    ) -> float | None:
        temp_50 = cycle.start_temp + temp_delta * 0.5  # type: ignore[operator]
        temp_90 = cycle.start_temp + temp_delta * 0.9  # type: ignore[operator]

        readings_50 = self._get_readings_near_temp(readings, temp_50, tolerance=0.3)
        readings_90 = self._get_readings_near_temp(readings, temp_90, tolerance=0.3)

        if len(readings_50) < _MIN_READINGS_FOR_POINT_BASED or len(readings_90) < _MIN_READINGS_FOR_POINT_BASED:
            _LOGGER.debug(
                "Thermal Analyzer: point-based method skipped. "
                "%d readings near 50%%, %d near 90%% (need ≥ %d each)",
                len(readings_50),
                len(readings_90),
                _MIN_READINGS_FOR_POINT_BASED,
            )
            return None

        rate_50 = self._calculate_rate_from_readings(readings_50)
        rate_90 = self._calculate_rate_from_readings(readings_90)

        if rate_50 is None or rate_90 is None:
            _LOGGER.debug(
                "Thermal Analyzer: point-based method skipped, could "
                "not compute rates (rate_50=%s, rate_90=%s)",
                rate_50,
                rate_90,
            )
            return None

        if abs(rate_50) < _MIN_RATE_THRESHOLD:
            _LOGGER.debug(
                "Thermal Analyzer: point-based method skipped, "
                "rate at 50%% (%.6f °C/min) below the noise threshold",
                rate_50,
            )
            return None

        if rate_50 <= 0:
            _LOGGER.debug(
                "Thermal Analyzer: point-based method skipped, "
                "rate at 50%% (%.4f °C/min) is non-positive",
                rate_50,
            )
            return None

        factor = rate_90 / rate_50

        factor = max(0.0, min(2.0, factor))

        _LOGGER.debug(
            "Thermal Analyzer: point-based method, rate at 50%% "
            "%.4f, at 90%% %.4f °C/min → factor %.2f",
            rate_50,
            rate_90,
            factor,
        )

        return factor

    def _get_readings_near_temp(
        self,
        readings: list[HeatingCycleReading],
        target_temp: float,
        tolerance: float = 0.3,
    ) -> list[HeatingCycleReading]:
        return [r for r in readings if abs(r.temp - target_temp) <= tolerance]
