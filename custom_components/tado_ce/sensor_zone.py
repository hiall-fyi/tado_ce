"""Tado CE per-zone sensors: temperature, humidity, target, overlay, heating / AC power."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .climate_helpers import ac_power_percentage, read_external_sensor, subscribe_external_sensors
from .const import OPEN_WINDOW_DEFAULT_TEMP, SIGNAL_HOMEKIT_UPDATE
from .device_manager import get_hub_device_info, get_zone_device_info
from .entity_registry import ENTITY_REGISTRY, get_entity_category
from .helpers import (
    PerEntityAvailabilityMixin,
    get_zone_state,
    merge_homekit_into_zone_data,
    resolve_boiler_flow_temperature,
)
from .zone_signals import owes_held_on, resolve_zone_card_target, zone_power

if TYPE_CHECKING:
    from homeassistant.core import CALLBACK_TYPE, Event
    from homeassistant.helpers.event import EventStateChangedData

    from .coordinator import TadoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

_FOLLOW_EXTERNAL_KEY = "zone_sensors_follow_external"
_FOLLOW_EXTERNAL_TRIGGER_KEYS = (_FOLLOW_EXTERNAL_KEY, "external_temp_sensor", "external_humidity_sensor")


class TadoZoneSensor(PerEntityAvailabilityMixin, CoordinatorEntity["TadoDataUpdateCoordinator"], SensorEntity):
    """Represent a base Tado zone sensor."""

    _attr_has_entity_name = True
    _merge_purpose = "control"

    def __init__(
        self, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str, zone_type: str = "HEATING",
    ) -> None:
        super().__init__(coordinator)
        self._home_id = coordinator.home_id
        self._zone_id = zone_id
        self._zone_name = zone_name
        self._zone_type = zone_type
        self._data_present = False
        self._attr_native_value = None
        self._attr_device_info = get_zone_device_info(zone_id, zone_name, zone_type, coordinator.home_id)

    async def async_added_to_hass(self) -> None:
        """Register listeners when entity is added to hass."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_HOMEKIT_UPDATE.format(home_id=self._home_id),
                self._handle_homekit_signal,
            ),
        )

    @callback
    def _handle_homekit_signal(self, zone_id: str) -> None:
        if zone_id != self._zone_id:
            return
        self._handle_coordinator_update()

    def _get_zone_data(self) -> dict[str, Any] | None:
        try:
            zone_data = get_zone_state(self.coordinator.data, self._zone_id)
        except Exception:
            # Broad on purpose: one entity failing must not make the other entities of the platform unavailable, None makes this entity unavailable and the next update retries.
            _LOGGER.debug(
                "Zone Sensor: could not read zone %s data, returning "
                "None so the entity falls back to unavailable",
                self._zone_id,
            )
            return None
        if zone_data is None:
            return None
        return merge_homekit_into_zone_data(zone_data, self._zone_id, self.coordinator, purpose=self._merge_purpose)

    @callback
    def _handle_coordinator_update(self) -> None:
        zone_data = self._get_zone_data()
        if zone_data:
            self._update_from_zone_data(zone_data)
            self._data_present = True
        else:
            self._data_present = False
        self.async_write_ha_state()

    @callback
    def _update_from_zone_data(self, zone_data: dict[str, Any]) -> None:
        pass

    @property
    def _base_zone_attributes(self) -> dict[str, str]:
        from .format_helpers import format_zone_type

        return {"zone_type": format_zone_type(self._zone_type)}


class _ExternalFollowSensor(TadoZoneSensor):
    _external_config_key = ""

    def __init__(
        self, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str, zone_type: str = "HEATING",
    ) -> None:
        super().__init__(coordinator, zone_id, zone_name, zone_type)
        self._external_active = False
        self._external_unsubs: list[CALLBACK_TYPE] = []

    async def async_added_to_hass(self) -> None:
        """Listen for zone option changes and subscribe to the bound sensor while the option is on."""
        await super().async_added_to_hass()
        zcm = self.coordinator.zone_config_manager
        if zcm:
            self.async_on_remove(zcm.add_listener(self._handle_zone_config_change))
        self._subscribe_external()
        self.async_on_remove(self._unsubscribe_external)

    def _follows_external(self) -> bool:
        zcm = self.coordinator.zone_config_manager
        if not zcm or self._zone_type not in ("HEATING", "AIR_CONDITIONING"):
            return False
        return bool(zcm.get_zone_value(self._zone_id, _FOLLOW_EXTERNAL_KEY, False) is True)

    def _read_external(self) -> float | None:
        if not self._follows_external():
            return None
        return read_external_sensor(
            self.hass, self.coordinator.zone_config_manager, self._zone_id, self._external_config_key,
        )

    def _unsubscribe_external(self) -> None:
        for unsub in self._external_unsubs:
            unsub()
        self._external_unsubs = []

    def _subscribe_external(self) -> None:
        self._unsubscribe_external()
        if self._follows_external():
            self._external_unsubs = subscribe_external_sensors(self, self._zone_id, self._handle_external_change)

    @callback
    def _handle_external_change(self, event: Event[EventStateChangedData]) -> None:
        self._handle_coordinator_update()

    @callback
    def _handle_zone_config_change(self, zone_id: str, key: str, value: Any) -> None:
        if zone_id == self._zone_id and key in _FOLLOW_EXTERNAL_TRIGGER_KEYS:
            self._subscribe_external()
            self._handle_coordinator_update()


class TadoTemperatureSensor(_ExternalFollowSensor):
    """Represent a Tado zone temperature sensor."""

    _attr_has_entity_name = True
    _merge_purpose = "display"
    _external_config_key = "external_temp_sensor"

    def __init__(
        self, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str, zone_type: str = "HEATING",
    ) -> None:
        super().__init__(coordinator, zone_id, zone_name, zone_type)
        _meta = ENTITY_REGISTRY["sensor_temperature"]
        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{coordinator.home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_device_class = SensorDeviceClass.TEMPERATURE
        self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_suggested_display_precision = 1
        self._data_source: str = "cloud"
        self._last_homekit_update: str | None = None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra state attributes."""
        attrs = self._base_zone_attributes
        attrs["data_source"] = self._data_source
        if self._last_homekit_update is not None:
            attrs["last_homekit_update"] = self._last_homekit_update
        return attrs

    @callback
    def _handle_coordinator_update(self) -> None:
        zone_data = self._get_zone_data()
        if zone_data:
            self._update_from_zone_data(zone_data)
            self._update_homekit_attributes()
            self._data_present = self._attr_native_value is not None
        else:
            self._data_present = False
        self.async_write_ha_state()

    @callback
    def _update_from_zone_data(self, zone_data: dict[str, Any]) -> None:
        sensor_data = zone_data.get("sensorDataPoints") or {}
        new_value = (sensor_data.get("insideTemperature") or {}).get("celsius")
        external = self._read_external()
        self._external_active = external is not None
        if external is not None:
            new_value = external
        if new_value != self._attr_native_value:
            _LOGGER.debug(
                "Zone Sensor: zone %s temperature %s → %s°C (source %s)",
                self._zone_id, self._attr_native_value, new_value, self._data_source,
            )
        self._attr_native_value = new_value

    def _update_homekit_attributes(self) -> None:
        if self._external_active:
            self._data_source = "external"
            self._last_homekit_update = None
            return
        try:
            provider = self.coordinator.homekit_provider
            reconciler = self.coordinator.state_reconciler
            if provider and reconciler and provider.is_connected:
                reconciler.local_provider = provider
                zcm = self.coordinator.zone_config_manager
                display_source = (
                    zcm.get_zone_value(self._zone_id, "display_temp_source", "auto")
                    if zcm else "auto"
                )
                result = reconciler.merge_zone_temperature(
                    self._zone_id, None,
                    display_source=display_source, purpose="display",
                )
                if isinstance(result, tuple) and len(result) == 2 and result[1] == "homekit":
                    self._data_source = "homekit"
                    _, _changed, observed = provider.get_temperature(self._zone_id)
                    self._last_homekit_update = observed.isoformat() if observed else None
                    return
        except AttributeError:
            # The coordinator or provider may not be set up yet on the first poll, so the cloud default applies.
            pass
        self._data_source = "cloud"
        self._last_homekit_update = None


class TadoHumiditySensor(_ExternalFollowSensor):
    """Represent a Tado zone humidity sensor."""

    _attr_has_entity_name = True
    _external_config_key = "external_humidity_sensor"

    def __init__(
        self, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str, zone_type: str = "HEATING",
    ) -> None:
        super().__init__(coordinator, zone_id, zone_name, zone_type)
        _meta = ENTITY_REGISTRY["sensor_humidity"]
        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{coordinator.home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_device_class = SensorDeviceClass.HUMIDITY
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._data_source: str = "cloud"
        self._last_homekit_update: str | None = None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra state attributes."""
        attrs = self._base_zone_attributes
        attrs["data_source"] = self._data_source
        if self._last_homekit_update is not None:
            attrs["last_homekit_update"] = self._last_homekit_update
        return attrs

    @callback
    def _handle_coordinator_update(self) -> None:
        zone_data = self._get_zone_data()
        if zone_data:
            self._update_from_zone_data(zone_data)
            self._update_homekit_attributes()
            self._data_present = self._attr_native_value is not None
        else:
            self._data_present = False
        self.async_write_ha_state()

    @callback
    def _update_from_zone_data(self, zone_data: dict[str, Any]) -> None:
        sensor_data = zone_data.get("sensorDataPoints") or {}
        new_value = (sensor_data.get("humidity") or {}).get("percentage")
        external = self._read_external()
        self._external_active = external is not None
        if external is not None:
            new_value = external
        if new_value != self._attr_native_value:
            _LOGGER.debug(
                "Zone Sensor: zone %s humidity %s → %s%% (source %s)",
                self._zone_id, self._attr_native_value, new_value, self._data_source,
            )
        self._attr_native_value = new_value

    def _update_homekit_attributes(self) -> None:
        if self._external_active:
            self._data_source = "external"
            self._last_homekit_update = None
            return
        zone = get_zone_state(self.coordinator.data, self._zone_id) or {}
        cloud = ((zone.get("sensorDataPoints") or {}).get("humidity") or {}).get("percentage")
        self._data_source = "homekit" if cloud is None and self._attr_native_value is not None else "cloud"
        self._last_homekit_update = None


class TadoHeatingPowerSensor(TadoZoneSensor):
    """Represent a Tado heating power percentage sensor."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str, zone_type: str = "HEATING",
    ) -> None:
        super().__init__(coordinator, zone_id, zone_name, zone_type)
        _meta = ENTITY_REGISTRY["sensor_heating_power"]
        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{coordinator.home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_entity_category = get_entity_category(_meta)
        self._attr_state_class = SensorStateClass.MEASUREMENT

    @callback
    def _update_from_zone_data(self, zone_data: dict[str, Any]) -> None:
        activity_data = zone_data.get("activityDataPoints") or {}
        power = (activity_data.get("heatingPower") or {}).get("percentage")
        self._attr_native_value = power if power is not None else 0


class TadoACPowerSensor(TadoZoneSensor):
    """Represent a Tado AC power state sensor."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str, zone_type: str = "AIR_CONDITIONING",
    ) -> None:
        super().__init__(coordinator, zone_id, zone_name, zone_type)
        _meta = ENTITY_REGISTRY["sensor_ac_power"]
        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{coordinator.home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_entity_category = get_entity_category(_meta)
        self._attr_state_class = SensorStateClass.MEASUREMENT

    @callback
    def _update_from_zone_data(self, zone_data: dict[str, Any]) -> None:
        activity_data = zone_data.get("activityDataPoints") or {}
        self._attr_native_value = ac_power_percentage(activity_data)


class TadoBoilerFlowTemperatureSensor(
    PerEntityAvailabilityMixin, CoordinatorEntity["TadoDataUpdateCoordinator"], SensorEntity,
):
    """Hub-level boiler flow temperature, sourced from a reporting zone or a bound external entity."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TadoDataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        _meta = ENTITY_REGISTRY["sensor_boiler_flow_temp"]
        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{coordinator.home_id}_{_meta.unique_id_suffix}"
        self._attr_device_class = SensorDeviceClass.TEMPERATURE
        self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_suggested_display_precision = 1
        self._attr_entity_category = get_entity_category(_meta)
        self._attr_device_info = get_hub_device_info(coordinator.home_id)
        self._data_present = False
        self._attr_native_value = None
        self._source_zone: str | None = None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes."""
        return {
            "source_zone": self._source_zone,
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        try:
            if not self.coordinator.data:
                self._data_present = False
                self.async_write_ha_state()
                return

            flow_temp, source = resolve_boiler_flow_temperature(self.coordinator)
            self._attr_native_value = flow_temp
            self._source_zone = source
            self._data_present = flow_temp is not None
        except Exception:
            # Broad on purpose: one entity failing must not make the other entities of the platform unavailable, the next update retries.
            _LOGGER.debug(
                "Zone Sensor: boiler flow temperature update failed, "
                "marking unavailable until the next poll",
                exc_info=True,
            )
            self._data_present = False
        self.async_write_ha_state()


class TadoTargetTempSensor(TadoZoneSensor):
    """Represent a Tado target temperature sensor."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str, zone_type: str = "HEATING",
    ) -> None:
        super().__init__(coordinator, zone_id, zone_name, zone_type)
        _meta = ENTITY_REGISTRY["sensor_target"]
        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{coordinator.home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_device_class = SensorDeviceClass.TEMPERATURE
        self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
        self._attr_suggested_display_precision = 1

    @callback
    def _update_from_zone_data(self, zone_data: dict[str, Any]) -> None:
        setting = zone_data.get("setting") or {}
        held_target = self.coordinator.write_ledger.owed_target(self._zone_id) if owes_held_on(self.coordinator, self._zone_id) else None
        if setting.get("power") == "ON":
            celsius = (setting.get("temperature") or {}).get("celsius")
            if celsius is not None:
                celsius, _ = resolve_zone_card_target(
                    self.coordinator, self._zone_id, cloud_celsius=celsius,
                    power=zone_power(self.coordinator, self._zone_id),
                    fetch_epoch=self.coordinator.last_zone_fetch_ts(),
                )
            self._attr_native_value = celsius
        elif held_target is not None:
            # A switch-on of ours is held and newer than the cloud OFF.
            self._attr_native_value = held_target
        elif zone_data.get("overlayType") == "MANUAL" or self._zone_type == "HEATING":
            # Frost protection is shown for an OFF heating zone and for a manual AC OFF.
            self._attr_native_value = OPEN_WINDOW_DEFAULT_TEMP
        else:
            self._attr_native_value = None


class TadoOverlaySensor(TadoZoneSensor):
    """Represent a Tado overlay mode sensor."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TadoDataUpdateCoordinator, zone_id: str, zone_name: str, zone_type: str = "HEATING",
    ) -> None:
        super().__init__(coordinator, zone_id, zone_name, zone_type)
        _meta = ENTITY_REGISTRY["sensor_overlay"]
        self._attr_translation_key = _meta.translation_key
        self._attr_unique_id = f"tado_ce_{coordinator.home_id}_{_meta.unique_id_suffix.format(zone_id=zone_id)}"
        self._attr_entity_category = get_entity_category(_meta)
        self._next_change = None
        self._next_temp = None
        self._overlay_expiry: str | None = None
        self._overlay_remaining: int | None = None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes."""
        attrs: dict[str, Any] = {
            "next_change": self._next_change,
            "next_temperature": self._next_temp,
        }
        if self._overlay_expiry is not None:
            attrs["overlay_expiry"] = self._overlay_expiry
        if self._overlay_remaining is not None:
            attrs["overlay_remaining_seconds"] = self._overlay_remaining
        return attrs

    @callback
    def _update_from_zone_data(self, zone_data: dict[str, Any]) -> None:
        overlay_type = zone_data.get("overlayType")
        setting = zone_data.get("setting") or {}
        power = setting.get("power")

        # A cloud OFF is stale while a switch-on of ours is held.
        if power == "OFF" and not owes_held_on(self.coordinator, self._zone_id):
            self._attr_native_value = "Off"
        elif overlay_type == "MANUAL":
            self._attr_native_value = "Manual"
        else:
            self._attr_native_value = "Schedule"

        overlay = zone_data.get("overlay") or {}
        termination = overlay.get("termination") or {}
        if termination.get("type") == "TIMER":
            self._overlay_expiry = termination.get("expiry") or termination.get("projectedExpiry")
            self._overlay_remaining = termination.get("remainingTimeInSeconds")
        else:
            self._overlay_expiry = None
            self._overlay_remaining = None

        if self._overlay_expiry:
            # A timer overlay reverts to the schedule, whose target at that moment the zone snapshot does not give, so next_temp stays blank.
            self._next_change = self._overlay_expiry
            self._next_temp = None
        else:
            next_change = zone_data.get("nextScheduleChange")
            if next_change:
                self._next_change = next_change.get("start")
                next_setting = next_change.get("setting")
                if next_setting:
                    temp = next_setting.get("temperature")
                    self._next_temp = temp.get("celsius") if temp else None
                else:
                    self._next_temp = None
            else:
                self._next_change = None
                self._next_temp = None

