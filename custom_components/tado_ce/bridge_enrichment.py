"""Bridge API field enrichment registry: known field metadata mappings."""

from __future__ import annotations

from .bridge_discovery import FieldEnrichment, get_unique_id_suffix

FIELD_ENRICHMENT: dict[str, FieldEnrichment] = {
    "state": FieldEnrichment(
        entity_category="diagnostic",
        translation_key="boiler_wiring_state",
        value_formatter="format_bridge_wiring_state",
        unique_id_suffix="boiler_wiring_state",
    ),
    "boiler.outputTemperature.celsius": FieldEnrichment(
        device_class="temperature",
        state_class="measurement",
        unit_of_measurement="°C",
        entity_category="diagnostic",
        translation_key="boiler_output_temperature",
        unique_id_suffix="boiler_output_temperature",
    ),
    "boiler.outputTemperature.timestamp": FieldEnrichment(
        device_class="timestamp",
        entity_category="diagnostic",
        translation_key="boiler_output_temperature_time",
        enabled_default=False,
        unique_id_suffix="boiler_output_temperature_time",
    ),
    "boiler.flowTemperature.celsius": FieldEnrichment(
        device_class="temperature",
        state_class="measurement",
        unit_of_measurement="°C",
        entity_category="diagnostic",
        translation_key="boiler_flow_temperature",
        # Full word, never boiler_flow_temp, which is the cloud sensor's own suffix and sits outside the bridge feature group.
        unique_id_suffix="boiler_flow_temperature",
    ),
    "boiler.flowTemperature.timestamp": FieldEnrichment(
        device_class="timestamp",
        entity_category="diagnostic",
        translation_key="boiler_flow_temperature_time",
        enabled_default=False,
        unique_id_suffix="boiler_flow_temperature_time",
    ),
    "boilerMaxOutputTemperatureInCelsius": FieldEnrichment(
        device_class="temperature",
        state_class="measurement",
        unit_of_measurement="°C",
        entity_category="diagnostic",
        translation_key="boiler_max_output_temperature",
        enabled_default=False,
        unique_id_suffix="boiler_max_output_temperature",
    ),
    "bridgeConnected": FieldEnrichment(
        entity_category="diagnostic",
        value_formatter="format_boolean_connected",
        # No entity is built from this path (sensor.py skip_paths); the suffix stays for the cleanup derivation and is prefixed to avoid the registry entity's bare suffix.
        unique_id_suffix="boiler_bridge_connected",
    ),
    "hotWaterZonePresent": FieldEnrichment(
        entity_category="diagnostic",
        translation_key="boiler_hot_water_present",
        value_formatter="format_boolean_yes_no",
        enabled_default=False,
        unique_id_suffix="boiler_hot_water_present",
    ),
    "deviceWiredToBoiler.type": FieldEnrichment(
        entity_category="diagnostic",
        translation_key="boiler_device_type",
        enabled_default=False,
        unique_id_suffix="boiler_device_type",
    ),
    "deviceWiredToBoiler.serialNo": FieldEnrichment(
        entity_category="diagnostic",
        translation_key="boiler_device_serial",
        enabled_default=False,
        unique_id_suffix="boiler_device_serial",
    ),
    "deviceWiredToBoiler.thermInterfaceType": FieldEnrichment(
        entity_category="diagnostic",
        translation_key="boiler_interface_type",
        enabled_default=False,
        unique_id_suffix="boiler_interface_type",
    ),
    "deviceWiredToBoiler.connected": FieldEnrichment(
        entity_category="diagnostic",
        translation_key="boiler_device_connected",
        value_formatter="format_boolean_connected",
        enabled_default=False,
        unique_id_suffix="boiler_device_connected",
    ),
}


def bridge_cleanup_suffixes() -> frozenset[str]:
    """Return the bridge unique_id suffixes that do not start with `bridge_`, which an open `bridge_` tail pattern already covers."""
    return frozenset(
        suffix
        for path in FIELD_ENRICHMENT
        if not (suffix := get_unique_id_suffix(path, FIELD_ENRICHMENT)).startswith("bridge_")
    )
