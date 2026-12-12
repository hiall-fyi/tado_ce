"""Tado CE sensor platform: instantiate every sensor entity per config entry."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.components.sensor import SensorEntity
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .config_manager import ConfigurationManager
    from .coordinator import TadoConfigEntry, TadoDataUpdateCoordinator
    from .data_loader import DataLoader

from .sensor_bridge import TadoDynamicBridgeSensor
from .sensor_device import (
    TadoBatterySensor,
)
from .sensor_environment import (
    TadoAbsoluteHumiditySensor,
    TadoComfortLevelSensor,
    TadoCondensationRiskSensor,
    TadoDewPointSensor,
    TadoMoldRiskPercentageSensor,
    TadoMoldRiskSensor,
    TadoSurfaceTemperatureSensor,
)
from .sensor_hub import (
    TadoApiBreakdownSensor,
    TadoApiHistorySensor,
    TadoApiLimitSensor,
    TadoApiResetSensor,
    TadoApiStatusSensor,
    TadoApiUsageSensor,
    TadoDataAgeSensor,
    TadoHomeIdSensor,
    TadoHomekitReadsSavedSensor,
    TadoHomekitWritesSavedSensor,
    TadoLastSyncSensor,
    TadoNextSyncSensor,
    TadoPollingIntervalSensor,
    TadoTokenStatusSensor,
    TadoZoneCountSensor,
)
from .sensor_insight import (
    TadoHomeInsightsSensor,
    TadoZoneInsightsSensor,
)
from .sensor_smart_comfort import (
    TadoNextScheduleTempSensor,
    TadoNextScheduleTimeSensor,
    TadoPreheatAdvisorSensor,
    TadoScheduleDeviationSensor,
    TadoSmartComfortTargetSensor,
)
from .sensor_thermal import (
    TadoApproachFactorSensor,
    TadoConfidenceSensor,
    TadoHeatingAccelerationSensor,
    TadoHeatingRateSensor,
    TadoPreheatTimeSensor,
    TadoThermalInertiaSensor,
)
from .sensor_weather import (
    TadoOutsideTemperatureSensor,
    TadoSolarIntensitySensor,
    TadoWeatherStateSensor,
)
from .sensor_zone import (
    TadoACPowerSensor,
    TadoBoilerFlowTemperatureSensor,
    TadoHeatingPowerSensor,
    TadoHumiditySensor,
    TadoOverlaySensor,
    TadoTargetTempSensor,
    TadoTemperatureSensor,
)
from .zone_entity_adder import start_zone_entity_adder

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


def _create_common_zone_sensors(
    coordinator: TadoDataUpdateCoordinator,
    zone_id: str,
    zone_name: str,
    zone_type: str,
    config_manager: ConfigurationManager,
) -> list[SensorEntity]:
    sensors: list[SensorEntity] = [
        TadoTemperatureSensor(coordinator, zone_id, zone_name, zone_type),
        TadoHumiditySensor(coordinator, zone_id, zone_name, zone_type),
        TadoTargetTempSensor(coordinator, zone_id, zone_name, zone_type),
        TadoOverlaySensor(coordinator, zone_id, zone_name, zone_type),
    ]
    sensors.append(TadoZoneInsightsSensor(coordinator, zone_id, zone_name, zone_type))
    sensors.extend(
        [
            TadoMoldRiskSensor(coordinator, zone_id, zone_name, zone_type),
            TadoMoldRiskPercentageSensor(coordinator, zone_id, zone_name, zone_type),
            TadoComfortLevelSensor(coordinator, zone_id, zone_name, zone_type),
            TadoCondensationRiskSensor(coordinator, zone_id, zone_name, zone_type),
            TadoSurfaceTemperatureSensor(coordinator, zone_id, zone_name, zone_type),
            TadoDewPointSensor(coordinator, zone_id, zone_name, zone_type),
            TadoAbsoluteHumiditySensor(coordinator, zone_id, zone_name, zone_type),
        ],
    )
    if config_manager.get_smart_comfort_enabled():
        sensors.extend(
            [
                TadoScheduleDeviationSensor(coordinator, zone_id, zone_name, zone_type),
                TadoNextScheduleTimeSensor(coordinator, zone_id, zone_name, zone_type),
                TadoNextScheduleTempSensor(coordinator, zone_id, zone_name, zone_type),
                TadoPreheatAdvisorSensor(coordinator, zone_id, zone_name, zone_type),
                TadoSmartComfortTargetSensor(coordinator, zone_id, zone_name, zone_type),
            ],
        )
    return sensors


def _create_heating_zone_sensors(
    coordinator: TadoDataUpdateCoordinator,
    zone_id: str,
    zone_name: str,
    zone_type: str,
    config_manager: Any,
    zones_with_heating_power: set[str],
    sensors: list[SensorEntity],
) -> None:
    sensors.extend(
        _create_common_zone_sensors(coordinator, zone_id, zone_name, zone_type, config_manager),
    )
    sensors.append(TadoHeatingPowerSensor(coordinator, zone_id, zone_name, zone_type))

    thermal_analytics_zones = config_manager.get_thermal_analytics_zones()
    zone_thermal_enabled = (not thermal_analytics_zones) or (zone_id in thermal_analytics_zones)
    if not (
        config_manager.get_thermal_analytics_enabled()
        and zone_id in zones_with_heating_power
        and zone_thermal_enabled
    ):
        return

    hcc = coordinator.heating_cycle_coordinator
    if not hcc:
        _LOGGER.warning(
            "Sensor: zone %s reports heating power but the heating "
            "cycle coordinator is not running, so no thermal analytics "
            "sensors are created for it",
            zone_name,
        )
        return

    sensors.extend([
        TadoThermalInertiaSensor(coordinator.home_id, hcc, zone_id, zone_name, zone_type),
        TadoHeatingRateSensor(coordinator.home_id, hcc, zone_id, zone_name, zone_type),
        TadoPreheatTimeSensor(coordinator.home_id, hcc, zone_id, zone_name, zone_type),
        TadoConfidenceSensor(coordinator.home_id, hcc, zone_id, zone_name, zone_type),
        TadoHeatingAccelerationSensor(coordinator.home_id, hcc, zone_id, zone_name, zone_type),
        TadoApproachFactorSensor(coordinator.home_id, hcc, zone_id, zone_name, zone_type),
    ])


def _create_hot_water_sensors(
    coordinator: TadoDataUpdateCoordinator,
    zone_id: str,
    zone_name: str,
    zone_type: str,
    has_temperature: bool,
    sensors: list[SensorEntity],
) -> None:
    if has_temperature:
        sensors.append(TadoTemperatureSensor(coordinator, zone_id, zone_name, zone_type))
    sensors.append(TadoOverlaySensor(coordinator, zone_id, zone_name, zone_type))


def _create_zone_sensors(
    coordinator: TadoDataUpdateCoordinator,
    data_loader: Any,
    config_manager: Any,
    zone_names: dict[str, str],
    sensors: list[SensorEntity],
    zone_ids: frozenset[str] | None = None,
) -> None:
    zones_data = data_loader.load_zones_file()
    zones_info = data_loader.load_zones_info_file()

    zone_types: dict[str, str] = {}
    if zones_info:
        zone_types = {str(z.get("id")): z.get("type") or "" for z in zones_info}

    zones_with_heating_power: set[str] = set()
    if not zones_data:
        return

    zone_states = zones_data.get("zoneStates") or {}
    for zone_id, zone_data in zone_states.items():
        activity_data = zone_data.get("activityDataPoints") or {}
        if activity_data.get("heatingPower") is not None:
            zones_with_heating_power.add(zone_id)

    if zones_with_heating_power:
        _LOGGER.debug(
            "Sensor: zones reporting heating power: %s",
            zones_with_heating_power,
        )

    for zone_id, zone_data in zone_states.items():
        if zone_ids is not None and zone_id not in zone_ids:
            continue
        zone_type = zone_types.get(zone_id, "")
        zone_name = zone_names.get(zone_id, f"Zone {zone_id}")

        if zone_type == "HEATING":
            _create_heating_zone_sensors(
                coordinator, zone_id, zone_name, zone_type,
                config_manager, zones_with_heating_power, sensors,
            )
        elif zone_type == "AIR_CONDITIONING":
            sensors.extend(
                _create_common_zone_sensors(coordinator, zone_id, zone_name, zone_type, config_manager),
            )
            sensors.append(TadoACPowerSensor(coordinator, zone_id, zone_name, zone_type))
        elif zone_type == "HOT_WATER":
            sensor_data = zone_data.get("sensorDataPoints") or {}
            has_temperature = (sensor_data.get("insideTemperature") or {}).get("celsius") is not None
            _create_hot_water_sensors(coordinator, zone_id, zone_name, zone_type, has_temperature, sensors)


def _entity_zone_ids(entities: list[SensorEntity]) -> set[str]:
    return {zone_id for entity in entities if isinstance(zone_id := getattr(entity, "_zone_id", None), str)}


def _zone_priority(item: tuple[Any, ...]) -> int:
    zt = item[2]
    if zt == "HEATING":
        return 0
    if zt == "AIR_CONDITIONING":
        return 1
    return 2


def _build_device_zone_map(
    zones_info: list[dict[str, Any]],
) -> dict[str, list[tuple[str, str, str, dict[str, Any]]]]:
    device_zones: dict[str, list[tuple[str, str, str, dict[str, Any]]]] = {}
    for zone in zones_info:
        zone_id = str(zone.get("id"))
        zone_name = zone.get("name", f"Zone {zone_id}")
        zone_type = zone.get("type") or ""
        for device in zone.get("devices") or []:
            serial = device.get("shortSerialNo")
            if serial:
                if serial not in device_zones:
                    device_zones[serial] = []
                device_zones[serial].append((zone_id, zone_name, zone_type, device))
    return device_zones


def _create_device_sensors(
    coordinator: TadoDataUpdateCoordinator,
    data_loader: Any,
    sensors: list[SensorEntity],
    zone_ids: frozenset[str] | None = None,
    serial_zones: dict[str, str] | None = None,
) -> None:
    zones_info = data_loader.load_zones_info_file()
    if not zones_info:
        return

    device_zones = _build_device_zone_map(zones_info)
    built = serial_zones if serial_zones is not None else {}

    for serial, zone_list in device_zones.items():
        zone_list.sort(key=_zone_priority)
        zone_id, zone_name, zone_type, device = zone_list[0]
        if serial in built or (zone_ids is not None and zone_id not in zone_ids):
            continue

        if "batteryState" in device:
            built[serial] = zone_id
            sensors.append(
                TadoBatterySensor(coordinator, zone_id, zone_name, zone_type, device, zones_info),
            )


def _create_bridge_sensors(
    coordinator: TadoDataUpdateCoordinator,
    bridge_data: dict[str, Any] | None,
    bridge_serial: str,
    sensors: list[SensorEntity],
) -> None:
    # Only setup calls this, so bridge data that lands later waits for a reload.
    if bridge_data:
        from .bridge_discovery import flatten_response, resolve_entities
        from .bridge_enrichment import FIELD_ENRICHMENT

        fields = flatten_response(bridge_data)
        resolved = resolve_entities(
            fields, FIELD_ENRICHMENT,
            skip_paths=frozenset({"bridgeConnected"}),
        )
        bridge_sensor_count = 0
        for entity in resolved:
            if entity.platform == "sensor":
                sensors.append(TadoDynamicBridgeSensor(coordinator, entity, bridge_serial))
                bridge_sensor_count += 1
        _LOGGER.info(
            "Sensor: discovered %d bridge sensor(s) from %d bridge fields",
            bridge_sensor_count, len(fields),
        )

    # Meta sensors are created even before the first bridge poll lands.
    from .sensor_bridge import (
        TadoBridgeCapabilitiesSensor,
        TadoBridgeSchemaVersionSensor,
    )

    sensors.append(TadoBridgeCapabilitiesSensor(coordinator, bridge_serial))
    sensors.append(TadoBridgeSchemaVersionSensor(coordinator, bridge_serial))
    _LOGGER.debug(
        "Sensor: bridge meta sensors created (capabilities + schema version)",
    )

    if not bridge_data:
        _LOGGER.info(
            "Sensor: bridge credentials configured but no bridge data "
            "yet, dynamic bridge sensors will be created after the "
            "next reload",
        )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TadoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Tado CE sensors from a config entry."""
    coordinator = entry.runtime_data
    config_manager = coordinator.config_manager
    data_loader = coordinator.data_loader

    zones_info = coordinator.data.get("zones_info") or []
    zone_names = {str(z.get("id")): z.get("name", f"Zone {z.get('id')}") for z in zones_info}

    sensors: list[SensorEntity] = []
    serial_zones: dict[str, str] = {}
    zone_phase_rooms: set[str] = set()

    sensors.append(TadoHomeIdSensor(coordinator))
    sensors.append(TadoApiUsageSensor(coordinator))
    sensors.append(TadoApiLimitSensor(coordinator))
    sensors.append(TadoApiResetSensor(coordinator))
    sensors.append(TadoApiStatusSensor(coordinator))
    sensors.append(TadoTokenStatusSensor(coordinator))
    sensors.append(TadoZoneCountSensor(coordinator))
    sensors.append(TadoLastSyncSensor(coordinator))

    sensors.append(TadoNextSyncSensor(coordinator))
    sensors.append(TadoPollingIntervalSensor(coordinator))
    sensors.append(TadoApiHistorySensor(coordinator))
    sensors.append(TadoApiBreakdownSensor(coordinator))
    sensors.append(TadoDataAgeSensor(coordinator))
    sensors.append(TadoHomeInsightsSensor(coordinator))

    boiler_flow_created = await hass.async_add_executor_job(_has_boiler_flow_temperature_data, data_loader, config_manager)
    if boiler_flow_created:
        _LOGGER.debug(
            "Sensor: boiler flow temperature available, creating "
            "TadoBoilerFlowTemperatureSensor",
        )
        sensors.append(TadoBoilerFlowTemperatureSensor(coordinator))
    else:
        _LOGGER.debug(
            "Sensor: no boiler flow temperature in zone data, boiler "
            "flow sensor not created (no flow temperature in the zone data read at setup)",
        )

    if config_manager.get_weather_enabled():
        sensors.append(TadoOutsideTemperatureSensor(coordinator))
        sensors.append(TadoSolarIntensitySensor(coordinator))
        sensors.append(TadoWeatherStateSensor(coordinator))

    if config_manager.get_homekit_enabled():
        sensors.append(TadoHomekitReadsSavedSensor(coordinator))
        sensors.append(TadoHomekitWritesSavedSensor(coordinator))

    first_build_failed = False
    zone_start = len(sensors)
    zone_phase_sensors: list[SensorEntity] = []
    try:
        await hass.async_add_executor_job(
            _create_zone_sensors, coordinator, data_loader, config_manager, zone_names, sensors,
        )
        zone_phase_sensors = sensors[zone_start:]
        zone_phase_rooms.update(_entity_zone_ids(zone_phase_sensors))
    except Exception:
        # Broad on purpose: zone sensors are skipped for now so the other sensors still load, a later poll adds them.
        first_build_failed = True
        del sensors[zone_start:]
        _LOGGER.warning(
            "Sensor: could not parse zone list while creating zone "
            "sensors, the missing sensors are added by a later poll",
            exc_info=True,
        )

    try:
        await hass.async_add_executor_job(
            _create_device_sensors, coordinator, data_loader, sensors, None, serial_zones,
        )
    except Exception as e:
        # Broad on purpose: battery sensors are skipped for now so the other sensors still load, a later poll adds them.
        first_build_failed = True
        _LOGGER.warning(
            "Sensor: could not parse device list while creating "
            "battery sensors (%s), the missing sensors are added by a later poll",
            e,
        )

    bridge_serial = entry.options.get("bridge_serial")
    bridge_auth_key = entry.options.get("bridge_auth_key")
    if bridge_serial and bridge_auth_key and config_manager.get_bridge_enabled():
        bridge_data = coordinator.data.get("bridge")
        _create_bridge_sensors(coordinator, bridge_data, bridge_serial, sensors)

    if config_manager.get_wc_enabled() and coordinator.bridge_api_client:
        from .sensor_weather_compensation import (
            TadoWeatherCompensationStatusSensor,
            TadoWeatherCompensationTargetSensor,
        )

        sensors.append(TadoWeatherCompensationTargetSensor(coordinator))
        sensors.append(TadoWeatherCompensationStatusSensor(coordinator))
        _LOGGER.debug(
            "Sensor: weather compensation sensors created (target + status)",
        )

    async_add_entities(sensors, True)
    _LOGGER.info("Sensor: created %d sensor entity(ies)", len(sensors))

    boiler_flow = {"created": boiler_flow_created}
    boiler_rooms: set[str] = set()

    async def build_room_sensors(zone_ids: frozenset[str]) -> list[SensorEntity]:
        names = {str(z.get("id")): z.get("name", f"Zone {z.get('id')}") for z in coordinator.data.get("zones_info") or []}
        room_sensors: list[SensorEntity] = []
        pending = dict(serial_zones)
        zone_todo = zone_ids - zone_phase_rooms
        if zone_todo:
            await hass.async_add_executor_job(
                _create_zone_sensors, coordinator, data_loader, config_manager, names, room_sensors, zone_todo,
            )
        await hass.async_add_executor_job(_create_device_sensors, coordinator, data_loader, room_sensors, zone_ids, pending)
        if not boiler_flow["created"] and await hass.async_add_executor_job(
            _has_boiler_flow_temperature_data, data_loader, config_manager,
        ):
            room_sensors.append(TadoBoilerFlowTemperatureSensor(coordinator))
            boiler_flow["created"] = True
            boiler_rooms.update(zone_ids)
        serial_zones.update(pending)
        return room_sensors

    setup_serials = set(serial_zones)

    def remove_room_setup_state(zone_id: str) -> None:
        setup_serials.difference_update([s for s, z in serial_zones.items() if z == zone_id])
        zone_phase_rooms.discard(zone_id)

    def forget_room_serials(zone_id: str) -> None:
        for serial in [s for s, z in serial_zones.items() if z == zone_id and s not in setup_serials]:
            del serial_zones[serial]
        if zone_id in boiler_rooms:
            boiler_rooms.discard(zone_id)
            boiler_flow["created"] = zone_id in adder.known

    adder = start_zone_entity_adder(
        hass, entry, coordinator, async_add_entities, build_room_sensors, "Sensor", () if first_build_failed else zone_phase_sensors,
        on_forget=forget_room_serials, known_from_data=not first_build_failed, on_remove=remove_room_setup_state,
    )


def _has_boiler_flow_temperature_data(
    data_loader: DataLoader, config_manager: ConfigurationManager,
) -> bool:
    if config_manager.get_boiler_flow_temp_entity():
        return True

    try:
        data = data_loader.load_zones_file()
        if not data:
            return False

        zone_states = data.get("zoneStates") or {}
        for zone_id, zone_data in zone_states.items():
            activity_data = zone_data.get("activityDataPoints") or {}
            flow_temp = (activity_data.get("boilerFlowTemperature") or {}).get("celsius")
            if flow_temp is not None:
                _LOGGER.debug(
                    "Sensor: zone %s reports boiler flow %s°C, boiler "
                    "flow sensor will be created",
                    zone_id, flow_temp,
                )
                return True

        return False
    except Exception as e:
        # Broad on purpose: the boiler flow sensor is optional, the base sensors still work without it.
        _LOGGER.debug(
            "Sensor: could not probe zone data for boiler flow "
            "temperature (%s), boiler flow sensor not created",
            e,
        )
        return False
