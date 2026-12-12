"""Derive inertia, heating rate, minutes per degree and confidence from completed heating cycles."""

from __future__ import annotations

import logging
import statistics
from typing import TYPE_CHECKING, Any

from .heating_models import MIN_PREHEAT_RISE

if TYPE_CHECKING:
    from .heating_models import HeatingCycle

_LOGGER = logging.getLogger(__name__)


class HeatingCycleAnalyzer:
    """Analyze heating cycles to extract performance metrics."""

    def __init__(self, min_cycles: int = 3) -> None:
        self._min_cycles = min_cycles

    def analyze_cycles(self, cycles: list[HeatingCycle]) -> dict[str, Any] | None:
        """Analyze completed cycles and return metrics, or None if insufficient data."""
        # The 0.1°C floor drops cycles that finished the moment they started, for example a setpoint that matched the current temperature.
        valid_cycles = [
            c
            for c in cycles
            if c.completed
            and c.start_temp is not None
            and c.start_temp < c.target_temp - 0.1
        ]

        if len(valid_cycles) < self._min_cycles:
            _LOGGER.debug(
                "Heating Analyzer: insufficient valid cycles for "
                "analysis: %d valid of %d total (need %d)",
                len(valid_cycles),
                len(cycles),
                self._min_cycles,
            )
            return None

        inertia_times = []
        samples: list[tuple[float, float, float, float]] = []

        # A top-up run (rise under MIN_PREHEAT_RISE) counts for none of the metrics.
        for cycle in valid_cycles:
            if cycle.end_time and cycle.start_temp is not None:
                duration_hours = (cycle.end_time - cycle.start_time).total_seconds() / 3600
                temp_delta = cycle.target_temp - cycle.start_temp
                if duration_hours > 0 and temp_delta > 0 and round(temp_delta, 2) >= MIN_PREHEAT_RISE:
                    duration_minutes = duration_hours * 60
                    samples.append(
                        (
                            cycle.start_temp,
                            cycle.target_temp,
                            duration_minutes,
                            duration_minutes / temp_delta,
                        )
                    )
                    if cycle.first_rise_time and cycle.start_time:
                        inertia_times.append((cycle.first_rise_time - cycle.start_time).total_seconds() / 60)

        if not inertia_times:
            _LOGGER.debug(
                "Heating Analyzer: cycles passed filtering but no "
                "inertia values were extractable, returning "
                "None",
            )
            return None

        avg_inertia = sum(inertia_times) / len(inertia_times)
        median_minutes_per_degree = statistics.median(s[3] for s in samples)
        confidence = self._backtest_confidence(samples)

        return {
            "inertia_time": round(avg_inertia, 1),  # minutes
            "heating_rate": round(60 / median_minutes_per_degree, 2),  # °C/h
            "minutes_per_degree": round(median_minutes_per_degree, 2),
            "confidence_score": confidence,  # 0.0-1.0 or None
            "cycle_count": len(cycles),
            "completed_count": len(cycles),
            "real_cycle_count": len(samples),
        }

    def estimate_preheat_time(
        self,
        current_temp: float,
        target_temp: float,
        metrics: dict[str, Any],
    ) -> float | None:
        """Estimate preheat minutes as the deficit times the room's median minutes per degree, or None without that figure."""
        if not metrics:
            return None

        minutes_per_degree: float | None = metrics.get("minutes_per_degree")
        if minutes_per_degree is None or minutes_per_degree <= 0:
            return None

        if target_temp <= current_temp:
            return 0.0

        return round((target_temp - current_temp) * minutes_per_degree, 1)

    def _backtest_confidence(self, samples: list[tuple[float, float, float, float]]) -> float | None:
        if len(samples) < 5:
            return None

        errors = []
        for index, (start_temp, target_temp, duration_minutes, _) in enumerate(samples):
            others = [s[3] for i, s in enumerate(samples) if i != index]
            predicted = self.estimate_preheat_time(
                start_temp, target_temp, {"minutes_per_degree": statistics.median(others)}
            )
            if predicted is not None:
                errors.append(abs(predicted - duration_minutes) / duration_minutes)

        if not errors:
            return None
        return round(min(1.0, max(0.0, 1 - sum(errors) / len(errors))), 2)
