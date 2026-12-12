"""Tado CE Central Entity Registry: single source of truth for entity metadata."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.const import EntityCategory


@dataclass(frozen=True, slots=True)
class EntityMeta:
    """Represent metadata for a single entity type."""

    translation_key: str | None
    unique_id_suffix: str
    entity_category: str | None  # "diagnostic", "config", or None
    enabled_default: bool = True
    feature_group: str | None = None  # cleanup group tag; None = core, never cleaned up


# Keyed by "{platform}_{translation_key}"; unique_id_suffix omits the "tado_ce_{home_id}_" prefix that entity classes add at runtime.
ENTITY_REGISTRY: dict[str, EntityMeta] = {
    "sensor_home_id": EntityMeta(
        translation_key="home_id",
        unique_id_suffix="home_id",
        entity_category="diagnostic",
        enabled_default=False,
    ),
    "sensor_api_usage": EntityMeta(
        translation_key="api_usage",
        unique_id_suffix="api_usage",
        entity_category="diagnostic",
    ),
    "sensor_api_reset": EntityMeta(
        translation_key="api_reset",
        unique_id_suffix="api_reset",
        entity_category="diagnostic",
    ),
    "sensor_api_limit": EntityMeta(
        translation_key="api_limit",
        unique_id_suffix="api_limit",
        entity_category="diagnostic",
    ),
    "sensor_api_status": EntityMeta(
        translation_key="api_status",
        unique_id_suffix="api_status",
        entity_category="diagnostic",
    ),
    "sensor_token_status": EntityMeta(
        translation_key="token_status",
        unique_id_suffix="token_status",
        entity_category="diagnostic",
        enabled_default=False,
    ),
    "sensor_zone_count": EntityMeta(
        translation_key="zone_count",
        unique_id_suffix="zone_count",
        entity_category="diagnostic",
    ),
    "sensor_last_sync": EntityMeta(
        translation_key="last_sync",
        unique_id_suffix="last_sync",
        entity_category="diagnostic",
    ),
    "sensor_next_sync": EntityMeta(
        translation_key="next_sync",
        unique_id_suffix="next_sync",
        entity_category="diagnostic",
    ),
    "sensor_polling_interval": EntityMeta(
        translation_key="polling_interval",
        unique_id_suffix="polling_interval",
        entity_category="diagnostic",
        enabled_default=False,
    ),
    "sensor_call_history": EntityMeta(
        translation_key="call_history",
        unique_id_suffix="call_history",
        entity_category="diagnostic",
        enabled_default=False,
    ),
    "sensor_api_breakdown": EntityMeta(
        translation_key="api_breakdown",
        unique_id_suffix="api_breakdown",
        entity_category="diagnostic",
    ),
    "sensor_data_age": EntityMeta(
        translation_key="data_age",
        unique_id_suffix="data_age",
        entity_category="diagnostic",
    ),
    "sensor_outside_temp": EntityMeta(
        translation_key="outside_temp",
        unique_id_suffix="outside_temp",
        entity_category="diagnostic",
        feature_group="weather",
    ),
    "sensor_solar_intensity": EntityMeta(
        translation_key="solar_intensity",
        unique_id_suffix="solar_intensity",
        entity_category="diagnostic",
        feature_group="weather",
    ),
    "sensor_weather": EntityMeta(
        translation_key="weather",
        unique_id_suffix="weather_state",
        entity_category="diagnostic",
        feature_group="weather",
    ),
    "sensor_temperature": EntityMeta(
        translation_key="temperature",
        unique_id_suffix="zone_{zone_id}_temp",
        entity_category=None,
    ),
    "sensor_humidity": EntityMeta(
        translation_key="humidity",
        unique_id_suffix="zone_{zone_id}_humidity",
        entity_category=None,
    ),
    "sensor_heating_power": EntityMeta(
        translation_key="heating_power",
        unique_id_suffix="zone_{zone_id}_heating",
        entity_category="diagnostic",
    ),
    "sensor_ac_power": EntityMeta(
        translation_key="ac_power",
        unique_id_suffix="zone_{zone_id}_ac",
        entity_category="diagnostic",
    ),
    "sensor_boiler_flow_temp": EntityMeta(
        translation_key="boiler_flow_temp",
        unique_id_suffix="boiler_flow_temp",
        entity_category="diagnostic",
        feature_group="boiler_flow",
    ),
    "sensor_target": EntityMeta(
        translation_key="target",
        unique_id_suffix="zone_{zone_id}_target",
        entity_category=None,
    ),
    "sensor_overlay": EntityMeta(
        translation_key="overlay",
        unique_id_suffix="zone_{zone_id}_overlay",
        entity_category="diagnostic",
    ),
    "sensor_schedule_deviation": EntityMeta(
        translation_key="schedule_deviation",
        unique_id_suffix="zone_{zone_id}_schedule_deviation",
        entity_category="diagnostic",
        feature_group="smart_comfort",
    ),
    "sensor_next_schedule": EntityMeta(
        translation_key="next_schedule",
        unique_id_suffix="zone_{zone_id}_next_schedule",
        entity_category="diagnostic",
        feature_group="smart_comfort",
    ),
    "sensor_next_sched_temp": EntityMeta(
        translation_key="next_sched_temp",
        unique_id_suffix="zone_{zone_id}_next_sched_temp",
        entity_category="diagnostic",
        feature_group="smart_comfort",
    ),
    "sensor_preheat_advisor": EntityMeta(
        translation_key="preheat_advisor",
        unique_id_suffix="zone_{zone_id}_preheat_advisor",
        entity_category="diagnostic",
        feature_group="smart_comfort",
    ),
    "sensor_comfort_target": EntityMeta(
        translation_key="comfort_target",
        unique_id_suffix="zone_{zone_id}_comfort_target",
        entity_category="diagnostic",
        feature_group="smart_comfort",
    ),
    "sensor_mold_risk": EntityMeta(
        translation_key="mold_risk",
        unique_id_suffix="zone_{zone_id}_mold_risk",
        entity_category="diagnostic",
    ),
    "sensor_mold_risk_pct": EntityMeta(
        translation_key="mold_risk_pct",
        unique_id_suffix="zone_{zone_id}_mold_risk_pct",
        entity_category="diagnostic",
    ),
    "sensor_condensation_risk": EntityMeta(
        translation_key="condensation_risk",
        unique_id_suffix="zone_{zone_id}_condensation",
        entity_category="diagnostic",
    ),
    "sensor_surface_temp": EntityMeta(
        translation_key="surface_temp",
        unique_id_suffix="zone_{zone_id}_surface_temp",
        entity_category="diagnostic",
    ),
    "sensor_dew_point": EntityMeta(
        translation_key="dew_point",
        unique_id_suffix="zone_{zone_id}_dew_point",
        entity_category="diagnostic",
    ),
    "sensor_absolute_humidity": EntityMeta(
        translation_key="absolute_humidity",
        unique_id_suffix="zone_{zone_id}_absolute_humidity",
        entity_category="diagnostic",
    ),
    "sensor_comfort_level": EntityMeta(
        translation_key="comfort_level",
        unique_id_suffix="zone_{zone_id}_comfort_level",
        entity_category="diagnostic",
    ),
    "sensor_thermal_inertia": EntityMeta(
        translation_key="thermal_inertia",
        unique_id_suffix="zone_{zone_id}_thermal_inertia",
        entity_category="diagnostic",
        enabled_default=False,
        feature_group="thermal",
    ),
    "sensor_heating_rate": EntityMeta(
        translation_key="heating_rate",
        unique_id_suffix="zone_{zone_id}_heating_rate",
        entity_category="diagnostic",
        enabled_default=False,
        feature_group="thermal",
    ),
    "sensor_preheat_time": EntityMeta(
        translation_key="preheat_time",
        unique_id_suffix="zone_{zone_id}_preheat_time",
        entity_category="diagnostic",
        enabled_default=False,
        feature_group="thermal",
    ),
    "sensor_confidence": EntityMeta(
        translation_key="confidence",
        unique_id_suffix="zone_{zone_id}_confidence",
        entity_category="diagnostic",
        enabled_default=False,
        feature_group="thermal",
    ),
    "sensor_heat_accel": EntityMeta(
        translation_key="heat_accel",
        unique_id_suffix="zone_{zone_id}_heat_accel",
        entity_category="diagnostic",
        enabled_default=False,
        feature_group="thermal",
    ),
    "sensor_approach_factor": EntityMeta(
        translation_key="approach_factor",
        unique_id_suffix="zone_{zone_id}_approach_factor",
        entity_category="diagnostic",
        enabled_default=False,
        feature_group="thermal",
    ),
    "sensor_home_insights": EntityMeta(
        translation_key="home_insights",
        unique_id_suffix="home_insights",
        entity_category="diagnostic",
    ),
    "sensor_insights": EntityMeta(
        translation_key="insights",
        unique_id_suffix="zone_{zone_id}_insights",
        entity_category="diagnostic",
    ),
    "sensor_battery": EntityMeta(
        translation_key="battery",
        unique_id_suffix="device_{serial}_battery",
        entity_category="diagnostic",
    ),
    "sensor_battery_suffixed": EntityMeta(
        translation_key="battery_suffixed",
        unique_id_suffix="device_{serial}_battery",
        entity_category="diagnostic",
    ),
    "binary_sensor_home": EntityMeta(
        translation_key="home",
        unique_id_suffix="home",
        entity_category="diagnostic",
    ),
    "binary_sensor_window": EntityMeta(
        translation_key="window",
        unique_id_suffix="zone_{zone_id}_open_window",
        entity_category=None,
    ),
    "binary_sensor_early_start_active": EntityMeta(
        translation_key="early_start_active",
        unique_id_suffix="zone_{zone_id}_early_start_active",
        entity_category=None,
    ),
    "binary_sensor_preheat_now": EntityMeta(
        translation_key="preheat_now",
        unique_id_suffix="zone_{zone_id}_preheat_now",
        entity_category="diagnostic",
        feature_group="smart_comfort",
    ),
    "binary_sensor_bridge_connected": EntityMeta(
        translation_key="bridge_connected",
        unique_id_suffix="bridge_connected",
        entity_category="diagnostic",
        feature_group="bridge",
    ),
    "binary_sensor_connection": EntityMeta(
        translation_key="connection",
        unique_id_suffix="device_{serial}_connection",
        entity_category="diagnostic",
    ),
    "binary_sensor_connection_suffixed": EntityMeta(
        translation_key="connection_suffixed",
        unique_id_suffix="device_{serial}_connection",
        entity_category="diagnostic",
    ),
    "binary_sensor_power": EntityMeta(
        translation_key="power",
        unique_id_suffix="zone_{zone_id}_power",
        entity_category="diagnostic",
    ),
    "binary_sensor_homekit_connected": EntityMeta(
        translation_key="homekit_connected",
        unique_id_suffix="homekit_connected",
        entity_category="diagnostic",
        feature_group="homekit",
    ),
    "sensor_homekit_reads_saved": EntityMeta(
        translation_key="homekit_reads_saved",
        unique_id_suffix="homekit_reads_saved",
        entity_category="diagnostic",
        enabled_default=False,
        feature_group="homekit",
    ),
    "sensor_homekit_writes_saved": EntityMeta(
        translation_key="homekit_writes_saved",
        unique_id_suffix="homekit_writes_saved",
        entity_category="diagnostic",
        enabled_default=False,
        feature_group="homekit",
    ),

    "button_resume_all": EntityMeta(
        translation_key="resume_all",
        unique_id_suffix="resume_all",
        entity_category=None,
    ),
    "button_refresh_zone_capabilities": EntityMeta(
        translation_key="refresh_zone_capabilities",
        unique_id_suffix="refresh_zone_capabilities",
        entity_category="config",
    ),
    "button_identify": EntityMeta(
        translation_key=None,  # uses dynamic _attr_name = f"Identify{suffix}"
        unique_id_suffix="device_{serial}_identify",
        entity_category="diagnostic",
    ),
    "button_timer": EntityMeta(
        translation_key=None,  # uses dynamic _attr_name = f"{duration}min Timer"
        unique_id_suffix="zone_{zone_id}_timer_{duration}min",
        entity_category="config",
    ),
    "button_refresh_schedule": EntityMeta(
        translation_key="refresh_schedule",
        unique_id_suffix="zone_{zone_id}_refresh_schedule",
        entity_category=None,
    ),
    "button_resume_schedule": EntityMeta(
        translation_key="resume_schedule",
        unique_id_suffix="zone_{zone_id}_resume_schedule",
        entity_category=None,
    ),
    "button_boost": EntityMeta(
        translation_key="boost",
        unique_id_suffix="zone_{zone_id}_boost",
        entity_category=None,
    ),
    "button_smart_boost": EntityMeta(
        translation_key="smart_boost",
        unique_id_suffix="zone_{zone_id}_smart_boost",
        entity_category=None,
    ),
    "select_presence_mode": EntityMeta(
        translation_key="presence_mode",
        unique_id_suffix="presence_mode",
        entity_category=None,
    ),
    "select_overlay_mode": EntityMeta(
        translation_key="overlay_mode",
        unique_id_suffix="overlay_mode",
        entity_category="config",
    ),
    "select_timer_duration": EntityMeta(
        translation_key="timer_duration",
        unique_id_suffix="overlay_timer",
        entity_category="config",
    ),
    "select_heating_circuit": EntityMeta(
        translation_key="heating_circuit",
        unique_id_suffix="heating_circuit",  # per-zone, the unique id puts the zone id before this suffix
        entity_category="config",
        feature_group="heating_circuit",
    ),
    "switch_early_start": EntityMeta(
        translation_key="early_start",
        unique_id_suffix="zone_{zone_id}_early_start",
        entity_category="config",
    ),
    "switch_child_lock": EntityMeta(
        translation_key="child_lock",
        unique_id_suffix="device_{serial}_child_lock",
        entity_category="config",
    ),
    "switch_quota_reserve": EntityMeta(
        translation_key="quota_reserve",
        unique_id_suffix="quota_reserve_enabled",  # option_key used as suffix
        entity_category="config",
    ),
    "climate_heating": EntityMeta(
        translation_key="heating",
        unique_id_suffix="zone_{zone_id}_climate",
        entity_category=None,
    ),
    "climate_ac": EntityMeta(
        translation_key="ac",
        unique_id_suffix="zone_{zone_id}_ac_climate",
        entity_category=None,
    ),
    "water_heater_hot_water": EntityMeta(
        translation_key="hot_water",
        unique_id_suffix="zone_{zone_id}_water_heater",
        entity_category=None,
    ),
    "calendar_schedule": EntityMeta(
        translation_key="schedule",
        unique_id_suffix="zone_{zone_id}_schedule",
        entity_category=None,
        feature_group="schedule_calendar",
    ),
    "device_tracker_mobile": EntityMeta(
        translation_key=None,  # uses dynamic _attr_name = device_name
        unique_id_suffix="device_{device_id}",
        entity_category="diagnostic",
        feature_group="mobile_devices",
    ),
    "number_boiler_max_output_temp": EntityMeta(
        translation_key="boiler_max_output_temp",
        unique_id_suffix="boiler_max_output_temp",
        entity_category=None,
        feature_group="bridge",
    ),
    "sensor_bridge_capabilities": EntityMeta(
        translation_key="bridge_capabilities",
        unique_id_suffix="bridge_capabilities",
        entity_category="diagnostic",
        enabled_default=False,
        feature_group="bridge",
    ),
    "sensor_bridge_schema_version": EntityMeta(
        translation_key="bridge_schema_version",
        unique_id_suffix="bridge_schema_version",
        entity_category="diagnostic",
        enabled_default=False,
        feature_group="bridge",
    ),
    "sensor_wc_target_flow_temp": EntityMeta(
        translation_key="wc_target_flow_temp",
        unique_id_suffix="wc_target_flow_temp",
        entity_category="diagnostic",
        feature_group="weather_compensation",
    ),
    "sensor_wc_status": EntityMeta(
        translation_key="wc_status",
        unique_id_suffix="wc_status",
        entity_category="diagnostic",
        feature_group="weather_compensation",
    ),
}


def get_meta(key: str) -> EntityMeta:
    """Look up entity metadata by registry key, raising KeyError when it is missing."""
    return ENTITY_REGISTRY[key]


def get_entity_category(meta: EntityMeta) -> EntityCategory | None:
    """Resolve the entity_category string to HA's EntityCategory, or None when unset."""
    if meta.entity_category is None:
        return None
    from homeassistant.const import EntityCategory

    return EntityCategory(meta.entity_category)
