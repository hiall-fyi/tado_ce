"""Tado CE physics calculations: dew point, surface temp, mold/comfort/heat-risk classifiers."""

from __future__ import annotations

import logging
import math

from .const import INTERIOR_SURFACE_HEAT_TRANSFER_COEFFICIENT

_LOGGER = logging.getLogger(__name__)

MAGNUS_A: float = 17.27
MAGNUS_B: float = 237.7  # °C

MOLD_RISK_CRITICAL: float = 3.0  # °C
MOLD_RISK_HIGH: float = 5.0  # °C
MOLD_RISK_MEDIUM: float = 7.0  # °C

# Margin is surface_temp - indoor_dew_point, compared with <=.
CONDENSATION_HEATING_CRITICAL: float = 1.0  # °C
CONDENSATION_HEATING_HIGH: float = 3.0  # °C
CONDENSATION_HEATING_MEDIUM: float = 5.0  # °C
CONDENSATION_HEATING_LOW: float = 7.0  # °C

# Margin is window_outer_surface_temp - outdoor_dew_point, compared with <.
CONDENSATION_AC_CRITICAL: float = 2.0  # °C
CONDENSATION_AC_HIGH: float = 4.0  # °C
CONDENSATION_AC_MEDIUM: float = 6.0  # °C

ASHRAE_SLOPE: float = 0.31
ASHRAE_INTERCEPT: float = 17.8  # °C

SEASONAL_LAT_OFFSETS: tuple[tuple[float, float], ...] = (
    (55.0, -1.0),
    (45.0, -0.5),
    (40.0, 0.0),
    (30.0, 0.5),
    (0.0, 1.0),
)

SEASONAL_BASE_TARGETS: dict[str, float] = {
    "summer": 24.0,
    "winter": 20.0,
}

COMFORT_COLD: float = 16.0  # °C
COMFORT_COOL: float = 18.0  # °C
COMFORT_WARM: float = 24.0  # °C
COMFORT_HOT: float = 26.0  # °C

# Cooling rate is in °C per hour, the slope smart_comfort._calculate_rate computes over hours.
COOLING_RATE_MIN: float = -5.0  # °C/h
COOLING_RATE_STABLE: float = -0.1  # °C/h

HEAT_INDEX_ACTIVATION_TEMP: float = 26.7  # °C

_TRANSITION_THRESHOLD_F: float = 80.0  # °F
_BLEND_WIDTH_F: float = 2.0  # °F

HEAT_RISK_THRESHOLDS: tuple[tuple[float, str], ...] = (
    (51.0, "Extreme Danger"),
    (39.0, "Danger"),
    (32.0, "Extreme Caution"),
    (27.0, "Caution"),
)


def calculate_heat_index(temperature: float, humidity: float) -> float:
    """Return the NOAA/NWS Heat Index in °C, or the air temperature unchanged below the activation temperature."""
    if temperature < HEAT_INDEX_ACTIVATION_TEMP:
        return temperature

    t_f = temperature * 9.0 / 5.0 + 32.0
    rh = humidity

    hi_simple = 0.5 * (t_f + 61.0 + (t_f - 68.0) * 1.2 + rh * 0.094)

    hi_simple_c = (hi_simple - 32.0) * 5.0 / 9.0

    avg = (hi_simple + t_f) / 2.0
    if avg < _TRANSITION_THRESHOLD_F:
        return hi_simple_c

    hi = (
        -42.379
        + 2.04901523 * t_f
        + 10.14333127 * rh
        - 0.22475541 * t_f * rh
        - 0.00683783 * t_f * t_f
        - 0.05481717 * rh * rh
        + 0.00122874 * t_f * t_f * rh
        + 0.00085282 * t_f * rh * rh
        - 0.00000199 * t_f * t_f * rh * rh
    )

    if rh < 13.0 and 80.0 < t_f < 112.0:
        hi -= ((13.0 - rh) / 4.0) * math.sqrt((17.0 - abs(t_f - 95.0)) / 17.0)

    elif rh > 85.0 and 80.0 < t_f < 87.0:
        hi += ((rh - 85.0) / 10.0) * ((87.0 - t_f) / 5.0)

    rothfusz_c = (hi - 32.0) * 5.0 / 9.0

    # Blending over the window above the switch point removes the step where the two formulas disagree.
    if avg < _TRANSITION_THRESHOLD_F + _BLEND_WIDTH_F:
        alpha = (avg - _TRANSITION_THRESHOLD_F) / _BLEND_WIDTH_F
        return hi_simple_c * (1.0 - alpha) + rothfusz_c * alpha

    return rothfusz_c


def classify_heat_risk_level(heat_index: float) -> str:
    """Classify a Heat Index in °C into a NOAA risk level, or "None" below the lowest threshold."""
    for threshold, level in HEAT_RISK_THRESHOLDS:
        if heat_index >= threshold:
            return level
    return "None"


# WHO indoor-temperature bands in absolute °C; the 16 °C boundary matches COMFORT_COLD.
COLD_RISK_THRESHOLDS: tuple[tuple[float, str], ...] = (
    (16.0, "None"),
    (12.0, "Respiratory"),
    (0.0, "Cardiovascular"),
)


def classify_cold_risk_level(inside_temp: float) -> str:
    """Classify indoor temperature into a WHO cold-health-risk band."""
    for threshold, level in COLD_RISK_THRESHOLDS:
        if inside_temp >= threshold:
            return level
    return "Cardiovascular"


def _saturation_vapor_pressure(temperature: float) -> float:
    return 6.112 * math.exp((MAGNUS_A * temperature) / (temperature + MAGNUS_B))


def calculate_dew_point(temperature: float, humidity: float) -> float:
    """Return the unrounded dew point in °C from the air temperature in °C and relative humidity in %."""
    humidity = max(1.0, min(100.0, humidity))
    alpha = (MAGNUS_A * temperature) / (MAGNUS_B + temperature) + math.log(humidity / 100.0)
    return (MAGNUS_B * alpha) / (MAGNUS_A - alpha)


def calculate_absolute_humidity(temperature: float, humidity: float) -> float:
    """Return the unrounded absolute humidity in g/m³ from the air temperature in °C and relative humidity in %."""
    vapor_pressure = _saturation_vapor_pressure(temperature) * (humidity / 100.0)
    return 216.7 * vapor_pressure / (273.15 + temperature)


def calculate_surface_temperature(
    indoor_temp: float,
    outdoor_temp: float,
    u_value: float,
    h: float = INTERIOR_SURFACE_HEAT_TRANSFER_COEFFICIENT,
) -> float:
    """Return the unrounded window surface temperature in °C from the U-value in W/m²K and surface coefficient `h`."""
    temp_diff = indoor_temp - outdoor_temp
    return indoor_temp - (temp_diff * u_value / (u_value + h))


def calculate_surface_rh(effective_temp: float, dew_point: float) -> int | None:
    """Return the relative humidity at the window surface as a whole percentage, or None when it cannot be computed."""
    try:
        surface_rh = (
            _saturation_vapor_pressure(dew_point) / _saturation_vapor_pressure(effective_temp)
        ) * 100.0
        return round(min(100.0, max(0.0, surface_rh)))
    except (ValueError, TypeError, ZeroDivisionError):
        _LOGGER.debug(
            "Calculations: surface RH could not be computed "
            "(effective_temp=%s, dew_point=%s), returning None",
            effective_temp,
            dew_point,
        )
        return None


def classify_mold_risk_by_margin(margin: float) -> str:
    """Classify mold risk as Critical, High, Medium or Low from the margin in °C between temperature and dew point."""
    if margin < MOLD_RISK_CRITICAL:
        return "Critical"
    if margin < MOLD_RISK_HIGH:
        return "High"
    if margin < MOLD_RISK_MEDIUM:
        return "Medium"
    return "Low"


def classify_mold_risk_level(inside_temp: float, humidity: float) -> str:
    """Classify mold risk from the unrounded dew point, so a warmer room never worsens the level."""
    dew_point = calculate_dew_point(inside_temp, humidity)
    margin = inside_temp - dew_point
    return classify_mold_risk_by_margin(margin)


def classify_condensation_risk(margin: float, zone_type: str) -> str:
    """Classify condensation risk from the margin in °C; HEATING zones have a "None" level, any other zone type is treated as AC."""
    if zone_type == "HEATING":
        if margin <= CONDENSATION_HEATING_CRITICAL:
            return "Critical"
        if margin <= CONDENSATION_HEATING_HIGH:
            return "High"
        if margin <= CONDENSATION_HEATING_MEDIUM:
            return "Medium"
        if margin <= CONDENSATION_HEATING_LOW:
            return "Low"
        return "None"

    if margin < CONDENSATION_AC_CRITICAL:
        return "Critical"
    if margin < CONDENSATION_AC_HIGH:
        return "High"
    if margin < CONDENSATION_AC_MEDIUM:
        return "Medium"
    return "Low"


def classify_comfort_level(inside_temp: float) -> str:
    """Classify indoor temperature in °C as Cold, Cool, Comfortable, Warm or Hot."""
    if inside_temp < COMFORT_COLD:
        return "Cold"
    if inside_temp < COMFORT_COOL:
        return "Cool"
    if inside_temp <= COMFORT_WARM:
        return "Comfortable"
    if inside_temp <= COMFORT_HOT:
        return "Warm"
    return "Hot"


def calculate_ashrae_comfort_temp(outdoor_temp: float) -> float:
    """Return the unrounded ASHRAE 55 adaptive neutral comfort temperature in °C for an outdoor temperature in °C."""
    return ASHRAE_SLOPE * outdoor_temp + ASHRAE_INTERCEPT


SEASONAL_PEAK_DAY: float = 197.0  # mid-July


def calculate_seasonal_comfort_target(latitude: float, day_of_year: int) -> float:
    """Return the comfort target in °C: a cosine blend of the summer and winter base targets by day of year, shifted by latitude."""
    half_year = 365.25 / 2
    peak_day = SEASONAL_PEAK_DAY - half_year if latitude < 0 else SEASONAL_PEAK_DAY
    phase = 2 * math.pi * (day_of_year - peak_day) / 365.25
    seasonal_factor = (math.cos(phase) + 1) / 2  # 1.0 at peak_day, 0.0 half a year later

    abs_lat = abs(latitude)
    lat_offset = 0.0
    for threshold, offset in SEASONAL_LAT_OFFSETS:
        if abs_lat > threshold:
            lat_offset = offset
            break

    base = SEASONAL_BASE_TARGETS["winter"] + seasonal_factor * (
        SEASONAL_BASE_TARGETS["summer"] - SEASONAL_BASE_TARGETS["winter"]
    )
    return base + lat_offset


def estimate_cooling_crossover(
    current_temp: float,
    target_temp: float,
    cooling_rate: float,
) -> float | None:
    """Return the hours until the temperature falls below target at the cooling rate in °C/h, or None when already below or not cooling."""
    if current_temp < target_temp:
        return None

    if cooling_rate >= COOLING_RATE_STABLE:
        return None

    effective_rate = max(cooling_rate, COOLING_RATE_MIN)

    temp_margin = current_temp - target_temp
    hours = temp_margin / abs(effective_rate)

    return hours

