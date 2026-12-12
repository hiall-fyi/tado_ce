"""Shared models and constants for the Tado CE insights engine."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class InsightPriority(IntEnum):
    """Priority levels for insights (higher = more urgent)."""

    NONE = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class Insight:
    """Represent an actionable insight."""

    priority: InsightPriority
    recommendation: str
    insight_type: str
    zone_name: str | None = None


# Mold risk humidity thresholds, in percent.
MOLD_HUMIDITY_CRITICAL = 70
MOLD_HUMIDITY_HIGH = 70
MOLD_HUMIDITY_MEDIUM = 65

# Mold risk dew point margin thresholds, in °C.
MOLD_MARGIN_HIGH = 5
MOLD_MARGIN_MEDIUM = 7

OFFLINE_RECENT_MINUTES = 30
OFFLINE_SHORT_MINUTES = 120
OFFLINE_DAY_MINUTES = 1440

# API usage thresholds, in percent.
API_USAGE_NOTICE = 70
API_USAGE_WARNING = 80
API_USAGE_HIGH = 90
API_USAGE_CRITICAL = 95

# Historical temperature deviation thresholds, in °C.
TEMP_DEVIATION_NORMAL = 1.5
TEMP_DEVIATION_SIGNIFICANT = 3.0
TEMP_DEVIATION_MIN_SAMPLES = 3

# Thermal analysis confidence threshold, in percent.
CONFIDENCE_ADEQUATE = 70

HEATING_ANOMALY_MIN_MINUTES = 60
HEATING_ANOMALY_POWER_THRESHOLD = 80  # %
HEATING_ANOMALY_TEMP_DELTA = 0.5  # °C

PREHEAT_LONG_MINUTES = 30

SUMMARY_MAX_LENGTH = 300

CROSS_ZONE_MOLD_MIN_ZONES = 3
CROSS_ZONE_CONDENSATION_MIN_ZONES = 3
CROSS_ZONE_EFFICIENCY_MIN_ZONES = 2

API_QUOTA_BUFFER_HOURS = 6
API_QUOTA_HIGH_BUFFER_HOURS = 12

# Weather impact thresholds, in °C.
WEATHER_COLD_SNAP_DELTA = 5.0
WEATHER_SEVERE_COLD_SNAP_DELTA = 10

CALLS_PER_HOUR_MIN_SAMPLES = 2

SCHEDULE_GAP_MIN_OFF_HOURS = 6
SCHEDULE_GAP_MIN_DEFICIT = 2.0  # °C

# Home all off and heating off cold thresholds, in °C.
HOME_COLD_MIN_DEFICIT = 2.0
HEATING_OFF_COLD_MIN_DEFICIT = 3.0

# Frost risk threshold, in °C.
FROST_RISK_TEMP = 3.0

BOILER_FLOW_HIGH_TEMP = 60  # °C
BOILER_FLOW_LOW_DEMAND = 20  # %
BOILER_FLOW_LOW_TEMP = 30  # °C
BOILER_FLOW_HIGH_DEMAND = 80  # %

THERMAL_EFFICIENCY_MIN_CYCLES = 5
THERMAL_INERTIA_HIGH_MINUTES = 60
HEATING_RATE_SLOW = 0.5  # °C/h

# Temperature imbalance threshold, in °C.
TEMP_IMBALANCE_MIN_DIFF = 4.0

# Humidity imbalance threshold, in percent.
HUMIDITY_IMBALANCE_MIN_EXCESS = 15

HUMIDITY_TREND_MIN_SAMPLES = 6
HUMIDITY_TREND_MIN_RISE = 10  # %

VENTILATION_OPPORTUNITY_MIN_SAMPLES = 6
VENTILATION_OPPORTUNITY_MIN_RISE = 2.0  # g/m3

# API usage spike threshold, as a ratio of the average.
API_USAGE_SPIKE_RATIO = 2.0


# Per insight_type, (days_threshold, escalated_priority) pairs; the highest priority among the thresholds reached wins.
ESCALATION_RULES: dict[str, list[tuple[int, InsightPriority]]] = {
    "battery": [(7, InsightPriority.HIGH), (14, InsightPriority.CRITICAL)],
    "mold_risk": [(3, InsightPriority.HIGH), (7, InsightPriority.CRITICAL)],
    "condensation": [(3, InsightPriority.HIGH)],
    "connection": [(2, InsightPriority.CRITICAL)],
    "heating_anomaly": [(1, InsightPriority.CRITICAL)],
    "humidity_trend": [(5, InsightPriority.HIGH)],
    "heating_off_cold": [(2, InsightPriority.HIGH)],
    "frost_risk": [(1, InsightPriority.HIGH), (3, InsightPriority.CRITICAL)],
}

CORRELATION_GROUPS: dict[str, list[str]] = {
    "humidity_problem": [
        "mold_risk",
        "humidity_trend",
        "condensation",
        "cross_zone_condensation",
    ],
    "heating_efficiency_issue": [
        "heating_anomaly",
        "thermal_efficiency",
        "boiler_flow_anomaly",
    ],
    "schedule_review": [
        "schedule_gap",
        "schedule_deviation",
    ],
    "device_maintenance": ["battery", "connection"],
}

_INSIGHT_TO_GROUP: dict[str, str] = {
    t: grp for grp, types in CORRELATION_GROUPS.items() for t in types
}
