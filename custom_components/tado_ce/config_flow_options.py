"""Menu-based options flow for Tado CE."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from homeassistant import config_entries, data_entry_flow
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import probatio as vol

from .config_manager import (
    DEFAULT_DAY_START_HOUR,
    DEFAULT_HOT_WATER_TIMER_DURATION,
    DEFAULT_NIGHT_START_HOUR,
    DEFAULT_REFRESH_DEBOUNCE_SECONDS,
    MAX_HOUR,
    MAX_REFRESH_DEBOUNCE_SECONDS,
    MIN_HOUR,
    MIN_REFRESH_DEBOUNCE_SECONDS,
    ConfigurationManager,
)
from .const import (
    DEFAULT_HOMEKIT_CLOUD_SYNC_MINUTES,
    DEFAULT_MOBILE_DEVICES_MIN_REFRESH_MINUTES,
    DEFAULT_PRESENCE_MIN_REFRESH_MINUTES,
    DEFAULT_WEATHER_MIN_REFRESH_MINUTES,
    DEVICE_SYNC_DELAY_DEFAULT,
    DEVICE_SYNC_DELAY_MAX,
    DEVICE_SYNC_DELAY_MIN,
    HEATING_TYPE_RADIATOR,
    MAX_CUSTOM_INTERVAL,
    MAX_HOMEKIT_CLOUD_SYNC_MINUTES,
    MAX_MOBILE_DEVICES_MIN_REFRESH_MINUTES,
    MAX_PRESENCE_MIN_REFRESH_MINUTES,
    MAX_WEATHER_MIN_REFRESH_MINUTES,
    MIN_HOMEKIT_CLOUD_SYNC_MINUTES,
    MIN_MOBILE_DEVICES_MIN_REFRESH_MINUTES,
    MIN_PRESENCE_MIN_REFRESH_MINUTES,
    MIN_WEATHER_MIN_REFRESH_MINUTES,
    OVERLAY_MODE_DEFAULT,
    OVERLAY_MODE_KEYS,
    SMART_ACTIONS_DEBOUNCE_DEFAULT,
    SMART_ACTIONS_DEBOUNCE_MAX,
    SMART_ACTIONS_DEBOUNCE_MIN,
    SURFACE_TEMP_OFFSET_MAX,
    SURFACE_TEMP_OFFSET_MIN,
    SURFACE_TEMP_OFFSET_STEP,
    SVC_OFFSET_MIN_CHANGE_MAX,
    SVC_OFFSET_MIN_CHANGE_MIN,
    TIMER_DURATION_MAX,
    TIMER_DURATION_MIN,
    TIMER_DURATION_OPTIONS,
    WRITE_ROUTE_AUTO,
    WRITE_ROUTE_CLOUD,
    ZONE_TEMP_MAX_CEILING,
    ZONE_TEMP_MIN_FLOOR,
    is_climate_zone,
)
from .helpers import live_zones, normalise_timer_minutes

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry, ConfigFlowResult

_LOGGER = logging.getLogger(__name__)

# Zone form select option keys; each key is also the stored value (overlay_mode stores the uppercase).
_DISPLAY_TEMP_SOURCE_KEYS = ("auto", "homekit", "cloud")
_HEATING_TYPE_KEYS = (HEATING_TYPE_RADIATOR, "ufh")
_WRITE_ROUTE_KEYS = (WRITE_ROUTE_AUTO, WRITE_ROUTE_CLOUD)


def _pick_option(raw: Any, keys: tuple[str, ...], default: str) -> str | None:
    if raw is None:
        return None
    return raw if raw in keys else default

_ALL_TOGGLE_KEYS = (
    "smart_comfort_enabled",
    "thermal_analytics_enabled",
    "adaptive_preheat_enabled",
    "schedule_calendar_enabled",
    "wc_enabled",
    "homekit_enabled",
    "weather_enabled",
    "home_state_sync_enabled",
    "mobile_devices_enabled",
    "offset_enabled",
    "zone_configuration_enabled",
    "heating_circuit_enabled",
    "write_timing_enabled",
)

RESET_DEFAULTS: dict[str, dict[str, Any]] = {
    "smart_comfort": {
        "use_feels_like": False,
        "mold_risk_window_type": "double_pane",
        "smart_comfort_history_days": 7,
    },
    "external_data_sources": {
        "outdoor_temp_entity": "",
        "boiler_flow_temp_entity": "",
    },
    "comfort_safety": {
        "comfort_heat_vulnerable_group": False,
    },
    "thermal_analytics": {
        "thermal_analytics_zones": [],
        "heating_cycle_history_days": 7,
        "heating_cycle_min_cycles": 3,
        "heating_cycle_inertia_threshold": 0.1,
    },
    "weather_compensation": {
        "wc_heating_system_preset": "radiators_standard",
        "wc_slope": 1.5,
        "wc_curve_shape": "linear",
        "wc_curve_k": 0.02,
        "wc_design_outdoor_temp": -5.0,
        "wc_max_flow_temp": 65.0,
        "wc_min_flow_temp": 30.0,
        "wc_shutoff_temp": 18.0,
        "wc_smoothing_method": "ema",
        "wc_smoothing_window": 60,
        "wc_room_compensation_enabled": False,
        "wc_room_compensation_factor": 3.0,
        "wc_step_size": 1.0,
        "wc_hysteresis": 1.0,
    },
    "bridge": {
        "bridge_serial": "",
        "bridge_auth_key": "",
    },
    "homekit": {
        "homekit_cloud_sync_minutes": DEFAULT_HOMEKIT_CLOUD_SYNC_MINUTES,
    },
    "polling_api": {
        "day_start_hour": 7,
        "night_start_hour": 23,
        "custom_day_interval": None,
        "custom_night_interval": None,
        "refresh_debounce_seconds": 15,
        "api_history_retention_days": 14,
        "smart_actions_debounce_seconds": 3,
        "device_sync_delay_seconds": 1.0,
        "mobile_devices_frequent_sync": False,
        "hot_water_timer_duration": 60,
        "presence_min_refresh_minutes": 5,
        "weather_min_refresh_minutes": 30,
        "mobile_devices_min_refresh_minutes": 5,
    },
}

_RESET_SCOPE_OPTIONS = [
    "everything",
    "smart_comfort",
    "external_data_sources",
    "comfort_safety",
    "thermal_analytics",
    "weather_compensation",
    "bridge",
    "homekit",
    "polling_api",
]


class TadoCEOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for Tado CE with menu-based navigation."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        super().__init__()
        self._selected_zone_id: str | None = None
        self._pending_general_options: dict[str, Any] = {}
        self._first_enable_done: set[str] = set()
        self._pending_advanced_options: dict[str, Any] = {}
        self._reset_scope: str = "everything"

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Show navigation menu for options."""
        menu_options = ["general_settings", "advanced_settings"]
        if self.config_entry.options.get("zone_configuration_enabled", False):
            menu_options.append("zone_config")
        menu_options.append("reset_to_defaults")
        return self.async_show_menu(
            step_id="init",
            menu_options=menu_options,
        )

    def _build_general_schema(self, source: dict[str, Any] | None = None) -> vol.Schema:
        opt = (self.config_entry.options if source is None else source).get
        has_bridge_credentials = bool(opt("bridge_serial", "")) and bool(opt("bridge_auth_key", ""))
        return vol.Schema(
            {
                vol.Required("tado_features"): data_entry_flow.section(
                    vol.Schema(
                        {
                            vol.Optional(
                                "home_state_sync_enabled",
                                default=opt("home_state_sync_enabled", False),
                            ): BooleanSelector(),
                            vol.Optional(
                                "mobile_devices_enabled",
                                default=opt("mobile_devices_enabled", False),
                            ): BooleanSelector(),
                            vol.Optional(
                                "weather_enabled",
                                default=opt("weather_enabled", False),
                            ): BooleanSelector(),
                            vol.Optional(
                                "offset_enabled",
                                default=opt("offset_enabled", False),
                            ): BooleanSelector(),
                            vol.Optional(
                                "heating_circuit_enabled",
                                default=opt("heating_circuit_enabled", False),
                            ): BooleanSelector(),
                            vol.Optional(
                                "schedule_calendar_enabled",
                                default=opt("schedule_calendar_enabled", False),
                            ): BooleanSelector(),
                        },
                    ),
                    {"collapsed": False},
                ),
                vol.Required("hardware_connections"): data_entry_flow.section(
                    vol.Schema(
                        {
                            vol.Optional(
                                "bridge_enabled",
                                default=opt("bridge_enabled", has_bridge_credentials),
                            ): BooleanSelector(),
                            vol.Optional(
                                "homekit_enabled",
                                default=opt("homekit_enabled", False),
                            ): BooleanSelector(),
                        },
                    ),
                    {"collapsed": False},
                ),
                vol.Required("smart_automations"): data_entry_flow.section(
                    vol.Schema(
                        {
                            vol.Optional(
                                "smart_comfort_enabled",
                                default=opt("smart_comfort_enabled", False),
                            ): BooleanSelector(),
                            vol.Optional(
                                "thermal_analytics_enabled",
                                default=opt("thermal_analytics_enabled", False),
                            ): BooleanSelector(),
                            vol.Optional(
                                "adaptive_preheat_enabled",
                                default=opt("adaptive_preheat_enabled", False),
                            ): BooleanSelector(),
                            # wc last: it has the most prerequisites (needs the bridge)
                            vol.Optional(
                                "wc_enabled",
                                default=opt("wc_enabled", False),
                            ): BooleanSelector(),
                        },
                    ),
                    {"collapsed": False},
                ),
                vol.Required("advanced"): data_entry_flow.section(
                    vol.Schema(
                        {
                            vol.Optional(
                                "zone_configuration_enabled",
                                default=opt("zone_configuration_enabled", False),
                            ): BooleanSelector(),
                            vol.Optional(
                                "write_timing_enabled",
                                default=opt("write_timing_enabled", False),
                            ): BooleanSelector(),
                        },
                    ),
                    {"collapsed": False},
                ),
            },
        )

    def _build_advanced_schema(
        self,
        zones_with_heating_power: list[dict[str, str]],
        has_homekit_pairing: bool = False,
    ) -> vol.Schema:
        options = self.config_entry.options
        opt = options.get
        sections: dict[vol.Required, Any] = {}

        # Credential presence, not the bridge_enabled toggle, so it stays true when the toggle is off.
        has_bridge_credentials = bool(opt("bridge_serial", "")) and bool(opt("bridge_auth_key", ""))

        if has_bridge_credentials:
            sections[vol.Required("internet_bridge")] = data_entry_flow.section(
                vol.Schema(
                    {
                        vol.Optional("bridge_serial", description={"suggested_value": opt("bridge_serial", "")}): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
                        vol.Optional("bridge_auth_key", description={"suggested_value": opt("bridge_auth_key", "")}): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                    },
                ),
                {"collapsed": True},
            )

        # Connection status goes in the section description placeholders, not in an editable field.
        # Shown when a pairing exists or HomeKit is enabled, so a disabled but paired setup can be unpaired and an enabled but unpaired one can reach re-pair.
        if has_homekit_pairing or opt("homekit_enabled", False):
            sections[vol.Required("homekit")] = data_entry_flow.section(
                vol.Schema({
                    vol.Optional(
                        "homekit_cloud_sync_minutes",
                        default=opt("homekit_cloud_sync_minutes", DEFAULT_HOMEKIT_CLOUD_SYNC_MINUTES),
                    ): NumberSelector(NumberSelectorConfig(
                        min=MIN_HOMEKIT_CLOUD_SYNC_MINUTES, max=MAX_HOMEKIT_CLOUD_SYNC_MINUTES, step=1,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="min",
                    )),
                    vol.Optional("homekit_repair", default=False): BooleanSelector(),
                    vol.Optional("homekit_unpair", default=False): BooleanSelector(),
                }),
                {"collapsed": True},
            )

        if opt("smart_comfort_enabled", False):
            sections[vol.Required("smart_comfort")] = data_entry_flow.section(
                vol.Schema(
                    {
                        vol.Optional("use_feels_like", default=opt("use_feels_like", False)): BooleanSelector(),
                        vol.Optional(
                            "mold_risk_window_type",
                            description={"suggested_value": opt("mold_risk_window_type", "double_pane")},
                        ): SelectSelector(SelectSelectorConfig(options=["single_pane", "double_pane", "triple_pane", "passive_house"], translation_key="mold_risk_window_type", mode=SelectSelectorMode.DROPDOWN)),
                        vol.Optional("smart_comfort_history_days", default=opt("smart_comfort_history_days", 7)): NumberSelector(NumberSelectorConfig(min=1, max=30, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="d")),
                    },
                ),
                {"collapsed": True},
            )

        # Smart Comfort, the environment sensors and Weather Compensation all read the outdoor entity, so its bindings live in a neutral section.
        sections[vol.Required("external_data_sources")] = data_entry_flow.section(
            vol.Schema(
                {
                    vol.Optional(
                        "use_outdoor_temp_entity",
                        default=bool(opt("outdoor_temp_entity", "")),
                    ): BooleanSelector(),
                    vol.Optional(
                        "outdoor_temp_entity",
                        description={"suggested_value": opt("outdoor_temp_entity", "")}
                        if opt("outdoor_temp_entity", "") else None,
                    ): EntitySelector(EntitySelectorConfig(domain=["sensor", "weather"])),
                    vol.Optional(
                        "boiler_flow_temp_entity",
                        description={"suggested_value": opt("boiler_flow_temp_entity", "")}
                        if opt("boiler_flow_temp_entity", "") else None,
                    ): EntitySelector(EntitySelectorConfig(domain="sensor", device_class="temperature")),
                },
            ),
            {"collapsed": False},
        )
        if opt("thermal_analytics_enabled", False):
            current_thermal_zones = options.get("thermal_analytics_zones", [])
            if not current_thermal_zones and zones_with_heating_power:
                current_thermal_zones = [z["value"] for z in zones_with_heating_power]
            sections[vol.Required("thermal_analytics")] = data_entry_flow.section(
                vol.Schema(
                    {
                        vol.Optional("thermal_analytics_zones", description={"suggested_value": current_thermal_zones}): SelectSelector(
                            SelectSelectorConfig(options=zones_with_heating_power or [], multiple=True, mode=SelectSelectorMode.DROPDOWN),  # type: ignore[typeddict-item]
                        ),
                        vol.Optional("heating_cycle_history_days", default=opt("heating_cycle_history_days", 7)): NumberSelector(NumberSelectorConfig(min=1, max=30, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="d")),
                        vol.Optional("heating_cycle_min_cycles", default=opt("heating_cycle_min_cycles", 3)): NumberSelector(NumberSelectorConfig(min=1, max=10, step=1, mode=NumberSelectorMode.BOX)),
                        vol.Optional("heating_cycle_inertia_threshold", default=opt("heating_cycle_inertia_threshold", 0.1)): NumberSelector(NumberSelectorConfig(min=0.05, max=0.5, step=0.05, mode=NumberSelectorMode.BOX, unit_of_measurement="°C")),
                    },
                ),
                {"collapsed": True},
            )

        if opt("wc_enabled", False) and has_bridge_credentials:
            flow_limits = ConfigurationManager(self.config_entry)  # same clamping getters as the engine, read quietly so opening the form logs nothing
            sections[vol.Required("weather_compensation")] = data_entry_flow.section(
                vol.Schema(
                    {
                        vol.Optional("wc_heating_system_preset", description={"suggested_value": opt("wc_heating_system_preset", "radiators_standard")}): SelectSelector(SelectSelectorConfig(options=["radiators_standard", "radiators_low_temp", "underfloor", "custom"], translation_key="wc_heating_system_preset", mode=SelectSelectorMode.DROPDOWN)),
                        vol.Optional("wc_slope", default=opt("wc_slope", 1.5)): NumberSelector(NumberSelectorConfig(min=0.3, max=3.0, step=0.1, mode=NumberSelectorMode.BOX)),
                        vol.Optional("wc_curve_shape", description={"suggested_value": opt("wc_curve_shape", "linear")}): SelectSelector(SelectSelectorConfig(options=["linear", "exponential"], translation_key="wc_curve_shape", mode=SelectSelectorMode.DROPDOWN)),
                        vol.Optional("wc_curve_k", default=opt("wc_curve_k", 0.02)): NumberSelector(NumberSelectorConfig(min=0.005, max=0.10, step=0.005, mode=NumberSelectorMode.BOX)),
                        vol.Optional("wc_design_outdoor_temp", default=opt("wc_design_outdoor_temp", -5.0)): NumberSelector(NumberSelectorConfig(min=-30, max=10, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="°C")),
                        vol.Optional("wc_max_flow_temp", default=flow_limits.get_wc_max_flow_temp(log=False)): NumberSelector(NumberSelectorConfig(min=30, max=80, step=0.5, mode=NumberSelectorMode.BOX, unit_of_measurement="°C")),
                        vol.Optional("wc_min_flow_temp", default=flow_limits.get_wc_min_flow_temp(log=False)): NumberSelector(NumberSelectorConfig(min=30, max=60, step=0.5, mode=NumberSelectorMode.BOX, unit_of_measurement="°C")),
                        vol.Optional("wc_shutoff_temp", default=opt("wc_shutoff_temp", 18.0)): NumberSelector(NumberSelectorConfig(min=5, max=30, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="°C")),
                        vol.Optional("wc_smoothing_method", description={"suggested_value": opt("wc_smoothing_method", "ema")}): SelectSelector(SelectSelectorConfig(options=["none", "ema", "rolling_average"], translation_key="wc_smoothing_method", mode=SelectSelectorMode.DROPDOWN)),
                        vol.Optional("wc_smoothing_window", default=opt("wc_smoothing_window", 60)): NumberSelector(NumberSelectorConfig(min=15, max=MAX_CUSTOM_INTERVAL, step=15, mode=NumberSelectorMode.BOX, unit_of_measurement="min")),
                        vol.Optional("wc_room_compensation_enabled", default=opt("wc_room_compensation_enabled", False)): BooleanSelector(),
                        vol.Optional("wc_room_compensation_factor", default=opt("wc_room_compensation_factor", 3.0)): NumberSelector(NumberSelectorConfig(min=1.0, max=5.0, step=0.5, mode=NumberSelectorMode.BOX, unit_of_measurement="°C/°C")),
                        vol.Optional("wc_step_size", default=opt("wc_step_size", 1.0)): NumberSelector(NumberSelectorConfig(min=0.5, max=2.0, step=0.5, mode=NumberSelectorMode.BOX, unit_of_measurement="°C")),
                        vol.Optional("wc_hysteresis", default=opt("wc_hysteresis", 1.0)): NumberSelector(NumberSelectorConfig(min=0.5, max=3.0, step=0.5, mode=NumberSelectorMode.BOX, unit_of_measurement="°C")),
                    },
                ),
                {"collapsed": True},
            )

        sections[vol.Required("comfort_safety")] = data_entry_flow.section(
            vol.Schema(
                {
                    vol.Optional(
                        "comfort_heat_vulnerable_group",
                        default=opt("comfort_heat_vulnerable_group", False),
                    ): BooleanSelector(),
                },
            ),
            {"collapsed": False},
        )

        polling_schema_fields: dict[vol.Optional | vol.Required, Any] = {}

        polling_schema_fields[vol.Required("day_start_hour", default=opt("day_start_hour", DEFAULT_DAY_START_HOUR))] = NumberSelector(NumberSelectorConfig(min=MIN_HOUR, max=MAX_HOUR, step=1, mode=NumberSelectorMode.BOX))
        polling_schema_fields[vol.Required("night_start_hour", default=opt("night_start_hour", DEFAULT_NIGHT_START_HOUR))] = NumberSelector(NumberSelectorConfig(min=MIN_HOUR, max=MAX_HOUR, step=1, mode=NumberSelectorMode.BOX))

        custom_day_interval = options.get("custom_day_interval")
        custom_night_interval = options.get("custom_night_interval")
        # suggested_value, not default, because a default re-injects the old value when the box is cleared.
        custom_day_schema = (
            vol.Optional("custom_day_interval", description={"suggested_value": custom_day_interval})
            if custom_day_interval is not None else vol.Optional("custom_day_interval")
        )
        custom_night_schema = (
            vol.Optional("custom_night_interval", description={"suggested_value": custom_night_interval})
            if custom_night_interval is not None else vol.Optional("custom_night_interval")
        )

        polling_schema_fields[custom_day_schema] = NumberSelector(NumberSelectorConfig(min=0, max=MAX_CUSTOM_INTERVAL, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="min"))
        polling_schema_fields[custom_night_schema] = NumberSelector(NumberSelectorConfig(min=0, max=MAX_CUSTOM_INTERVAL, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="min"))
        if opt("home_state_sync_enabled", False):
            polling_schema_fields[vol.Optional(
                "presence_min_refresh_minutes",
                default=opt("presence_min_refresh_minutes", DEFAULT_PRESENCE_MIN_REFRESH_MINUTES),
            )] = NumberSelector(NumberSelectorConfig(
                min=MIN_PRESENCE_MIN_REFRESH_MINUTES,
                max=MAX_PRESENCE_MIN_REFRESH_MINUTES,
                step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="min",
            ))

        if opt("weather_enabled", False):
            polling_schema_fields[vol.Optional(
                "weather_min_refresh_minutes",
                default=opt("weather_min_refresh_minutes", DEFAULT_WEATHER_MIN_REFRESH_MINUTES),
            )] = NumberSelector(NumberSelectorConfig(
                min=MIN_WEATHER_MIN_REFRESH_MINUTES,
                max=MAX_WEATHER_MIN_REFRESH_MINUTES,
                step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="min",
            ))

        if opt("mobile_devices_enabled", False):
            polling_schema_fields[vol.Optional("mobile_devices_frequent_sync", default=opt("mobile_devices_frequent_sync", False))] = BooleanSelector()
            polling_schema_fields[vol.Optional(
                "mobile_devices_min_refresh_minutes",
                default=opt("mobile_devices_min_refresh_minutes", DEFAULT_MOBILE_DEVICES_MIN_REFRESH_MINUTES),
            )] = NumberSelector(NumberSelectorConfig(
                min=MIN_MOBILE_DEVICES_MIN_REFRESH_MINUTES,
                max=MAX_MOBILE_DEVICES_MIN_REFRESH_MINUTES,
                step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="min",
            ))

        polling_schema_fields[vol.Optional("refresh_debounce_seconds", default=opt("refresh_debounce_seconds", DEFAULT_REFRESH_DEBOUNCE_SECONDS))] = NumberSelector(NumberSelectorConfig(min=MIN_REFRESH_DEBOUNCE_SECONDS, max=MAX_REFRESH_DEBOUNCE_SECONDS, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="s"))
        polling_schema_fields[vol.Optional("api_history_retention_days", default=opt("api_history_retention_days", 14))] = NumberSelector(NumberSelectorConfig(min=0, max=365, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="d"))
        polling_schema_fields[vol.Optional("smart_actions_debounce_seconds", default=opt("smart_actions_debounce_seconds", SMART_ACTIONS_DEBOUNCE_DEFAULT))] = NumberSelector(NumberSelectorConfig(min=SMART_ACTIONS_DEBOUNCE_MIN, max=SMART_ACTIONS_DEBOUNCE_MAX, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="s"))
        polling_schema_fields[vol.Optional("device_sync_delay_seconds", default=opt("device_sync_delay_seconds", DEVICE_SYNC_DELAY_DEFAULT))] = NumberSelector(NumberSelectorConfig(min=DEVICE_SYNC_DELAY_MIN, max=DEVICE_SYNC_DELAY_MAX, step=0.5, mode=NumberSelectorMode.BOX, unit_of_measurement="s"))

        polling_schema_fields[vol.Optional("hot_water_timer_duration", default=normalise_timer_minutes(opt("hot_water_timer_duration", DEFAULT_HOT_WATER_TIMER_DURATION)))] = NumberSelector(NumberSelectorConfig(min=TIMER_DURATION_MIN, max=TIMER_DURATION_MAX, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="min"))

        sections[vol.Required("polling_api")] = data_entry_flow.section(
            vol.Schema(polling_schema_fields),
            {"collapsed": True},
        )

        return vol.Schema(sections)

    def _process_general_settings(
        self,
        user_input: dict[str, Any],
        processed: dict[str, Any],
    ) -> None:
        for section_key in (
            "tado_features",
            "hardware_connections",
            "smart_automations",
            "advanced",
        ):
            section = user_input.get(section_key, {})
            for key, value in section.items():
                processed[key] = value
        for key, value in self.config_entry.options.items():
            if key not in processed:
                processed[key] = value

    async def _detect_first_enable(self, new_options: dict[str, Any]) -> str | None:
        prev = self.config_entry.options
        done = self._first_enable_done

        if "bridge_setup" not in done and new_options.get("bridge_enabled") and not prev.get("bridge_serial"):
            return "bridge_setup"

        # HomeKitClient owns the Store, so asking it keeps the check where the pairing lives.
        if (
            "homekit_pairing" not in done
            and new_options.get("homekit_enabled")
            and not prev.get("homekit_enabled")
        ):
            from .homekit_client import HomeKitClient

            client = HomeKitClient(
                self.hass, self.config_entry.data.get("home_id") or "default",
            )
            if not await client.async_has_pairing():
                return "homekit_pairing"

        # WC: on while the bridge is off, whether newly ticked or left on from before
        if new_options.get("wc_enabled") and not new_options.get("bridge_enabled"):
            return "wc_bridge_prompt"

        return None

    async def _advance_first_enable(self, completed_step: str | None = None) -> ConfigFlowResult:
        if completed_step:
            self._first_enable_done.add(completed_step)
        redirect = await self._detect_first_enable(self._pending_general_options)
        if redirect:
            return await getattr(self, f"async_step_{redirect}")()  # type: ignore[no-any-return]

        from .entity_cleanup import queue_cleanup_flags

        queue_cleanup_flags(self.config_entry, self.config_entry.options, self._pending_general_options)
        return self.async_create_entry(title="", data=self._pending_general_options)

    async def async_step_general_settings(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle the General Settings step, which holds the feature toggles only."""
        errors: dict[str, str] = {}

        if user_input is not None:
            processed_input: dict[str, Any] = {}
            self._process_general_settings(user_input, processed_input)

            if not errors:
                self._pending_general_options = processed_input
                self._first_enable_done = set()
                return await self._advance_first_enable()

        schema = self._build_general_schema()
        return self.async_show_form(
            step_id="general_settings",
            data_schema=schema,
            errors=errors,
        )

    def _process_advanced_settings_input(
        self, user_input: dict[str, Any], errors: dict[str, str],
    ) -> dict[str, Any]:
        processed_input: dict[str, Any] = {}

        self._process_smart_comfort(user_input, processed_input)
        self._process_external_data_sources(user_input, processed_input)
        self._process_polling_api(user_input, processed_input, errors)

        if "comfort_safety" in user_input:
            section = user_input["comfort_safety"]
            if "comfort_heat_vulnerable_group" in section:
                processed_input["comfort_heat_vulnerable_group"] = section["comfort_heat_vulnerable_group"]

        if "thermal_analytics" in user_input:
            section = user_input["thermal_analytics"]
            for key in (
                "heating_cycle_history_days",
                "heating_cycle_min_cycles",
                "heating_cycle_inertia_threshold",
            ):
                if key in section:
                    processed_input[key] = section[key]
            # Always set, None when cleared, and removed again in async_step_advanced_settings.
            processed_input["thermal_analytics_zones"] = section.get("thermal_analytics_zones")

        if "homekit" in user_input:
            section = user_input["homekit"]
            if "homekit_cloud_sync_minutes" in section:
                processed_input["homekit_cloud_sync_minutes"] = section["homekit_cloud_sync_minutes"]
            # These set flags that async_step_advanced_settings turns into redirects.
            if section.get("homekit_repair", False):
                self._homekit_repair_requested = True
            if section.get("homekit_unpair", False):
                self._homekit_unpair_requested = True

        return processed_input

    async def async_step_advanced_settings(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle the Advanced Settings step, which holds the tuning parameters of the enabled features."""
        errors: dict[str, str] = {}

        if user_input is not None:
            processed_input = self._process_advanced_settings_input(user_input, errors)
            await self._process_internet_bridge(user_input, processed_input, errors)
            self._process_weather_compensation(user_input, processed_input, errors)

            if not errors:
                for key, value in self.config_entry.options.items():
                    if key not in processed_input:
                        processed_input[key] = value

                # A cleared field is present with None, which the preserve loop leaves alone, so it is stripped here.
                for key in (
                    "mold_risk_window_type",
                    "wc_heating_system_preset", "wc_smoothing_method", "wc_curve_shape",
                    "thermal_analytics_zones",
                ):
                    if processed_input.get(key) is None:
                        processed_input.pop(key, None)

                # Stashed for the redirect below, whose sub-flow does not see the rest of this form.
                self._pending_advanced_options = processed_input

            # Re-pair takes precedence over unpair, and neither runs with errors, because the stash above would not have run and the edits would be lost.
            if not errors:
                if getattr(self, "_homekit_repair_requested", False):
                    self._homekit_repair_requested = False
                    return await self.async_step_homekit_pairing()
                if getattr(self, "_homekit_unpair_requested", False):
                    self._homekit_unpair_requested = False
                    return await self.async_step_homekit_unpair()
            else:
                # Reset both flags so a later clean submit does not redirect on a stale request.
                self._homekit_repair_requested = False
                self._homekit_unpair_requested = False

            if not errors:
                from .entity_cleanup import queue_cleanup_flags

                queue_cleanup_flags(self.config_entry, self.config_entry.options, processed_input)
                return self.async_create_entry(title="", data=processed_input)

        zones_with_heating_power = await self._load_zones_with_heating_power()

        from .homekit_client import HomeKitClient

        hk_client = HomeKitClient(
            self.hass, self.config_entry.data.get("home_id") or "default",
        )
        has_homekit_pairing = await hk_client.async_has_pairing()
        schema = self._build_advanced_schema(
            zones_with_heating_power, has_homekit_pairing=has_homekit_pairing,
        )

        homekit_status = ""
        opt = self.config_entry.options.get
        coordinator = getattr(self.config_entry, "runtime_data", None)
        if opt("homekit_enabled", False) and coordinator is not None:
            hk_connected = (
                coordinator.homekit_provider is not None
                and coordinator.homekit_provider.is_connected
            )
            homekit_status = "Connected" if hk_connected else "Disconnected"

        return self.async_show_form(
            step_id="advanced_settings",
            data_schema=schema,
            errors=errors,
            description_placeholders={"homekit_status": homekit_status},
        )

    async def _check_bridge_credentials(self, serial: str, key: str) -> str | None:
        if not serial.upper().startswith("IB"):
            return "bridge_serial_invalid"
        from .bridge_api import TadoBridgeApiClient
        from .exceptions import TadoBridgeUnreachableError

        bridge_client = TadoBridgeApiClient(async_get_clientsession(self.hass), serial, key)
        try:
            if not await bridge_client.async_validate_credentials():
                return "bridge_auth_failed"
        except TadoBridgeUnreachableError:
            return "bridge_unreachable"
        return None

    async def async_step_bridge_setup(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle one-time bridge credential input on first enable."""
        errors: dict[str, str] = {}

        if user_input is not None:
            bridge_serial = (user_input.get("bridge_serial") or "").strip()
            bridge_auth_key = (user_input.get("bridge_auth_key") or "").strip()

            if not bridge_serial or not bridge_auth_key:
                errors["base"] = "bridge_credentials_required"
            elif error := await self._check_bridge_credentials(bridge_serial, bridge_auth_key):
                errors["base"] = error

            if not errors:
                self._pending_general_options["bridge_serial"] = bridge_serial
                self._pending_general_options["bridge_auth_key"] = bridge_auth_key
                return await self._advance_first_enable("bridge_setup")

        return self.async_show_form(
            step_id="bridge_setup",
            data_schema=vol.Schema(
                {
                    vol.Required("bridge_serial"): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.TEXT),
                    ),
                    vol.Required("bridge_auth_key"): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD),
                    ),
                },
            ),
            errors=errors,
        )

    async def async_step_homekit_pairing(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle HomeKit pairing sub-step."""
        from .homekit_client import async_step_homekit_pairing

        return await async_step_homekit_pairing(self, user_input)

    async def async_step_homekit_unpair(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle HomeKit unpairing sub-step."""
        from .homekit_client import async_step_homekit_unpair

        return await async_step_homekit_unpair(self, user_input)

    async def async_step_wc_bridge_prompt(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Offer to also enable the bridge when Weather Compensation is on without it."""
        if user_input is not None:
            if user_input.get("also_enable_bridge", False):
                self._pending_general_options["bridge_enabled"] = True
                stored = self.config_entry.options
                if stored.get("bridge_serial") and stored.get("bridge_auth_key"):
                    return await self._advance_first_enable("wc_bridge_prompt")
                return await self.async_step_bridge_setup()
            # Nothing saved: back to General Settings, showing the submitted values, to untick Weather Compensation.
            return self.async_show_form(
                step_id="general_settings",
                data_schema=self._build_general_schema(self._pending_general_options),
                errors={"base": "wc_requires_bridge"},
            )

        return self.async_show_form(
            step_id="wc_bridge_prompt",
            data_schema=vol.Schema(
                {
                    vol.Optional("also_enable_bridge", default=False): BooleanSelector(),
                },
            ),
        )

    def _apply_reset(self, scope: str) -> dict[str, Any]:
        current = dict(self.config_entry.options)
        if scope == "everything":
            for toggle in _ALL_TOGGLE_KEYS:
                current[toggle] = False
            for defaults in RESET_DEFAULTS.values():
                current.update(defaults)
            # Bridge credentials are kept, and bridge_enabled with them since it is not in _ALL_TOGGLE_KEYS.
            prev_serial = self.config_entry.options.get("bridge_serial", "")
            prev_auth = self.config_entry.options.get("bridge_auth_key", "")
            if prev_serial:
                current["bridge_serial"] = prev_serial
            if prev_auth:
                current["bridge_auth_key"] = prev_auth
            if not prev_serial and not prev_auth:
                current["bridge_enabled"] = False
        elif scope in RESET_DEFAULTS:
            current.update(RESET_DEFAULTS[scope])
            if scope == "bridge":
                current["bridge_enabled"] = False
                current["wc_enabled"] = False  # Weather Compensation cannot run without the bridge
        return current

    async def async_step_reset_to_defaults(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle the Reset to Defaults step, which picks the scope to reset."""
        if user_input is not None:
            self._reset_scope = user_input.get("reset_scope", "everything")
            return await self.async_step_reset_confirm()

        return self.async_show_form(
            step_id="reset_to_defaults",
            data_schema=vol.Schema(
                {
                    vol.Required("reset_scope", default="everything"): SelectSelector(
                        SelectSelectorConfig(
                            options=_RESET_SCOPE_OPTIONS,
                            translation_key="reset_scope",
                            mode=SelectSelectorMode.LIST,
                        ),
                    ),
                },
            ),
        )

    async def async_step_reset_confirm(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle Reset confirmation step."""
        if user_input is not None:
            reset_options = self._apply_reset(self._reset_scope)

            from .entity_cleanup import queue_cleanup_flags

            queue_cleanup_flags(self.config_entry, self.config_entry.options, reset_options)
            return self.async_create_entry(title="", data=reset_options)

        return self.async_show_form(
            step_id="reset_confirm",
            data_schema=vol.Schema({}),
        )

    def _process_smart_comfort(
        self,
        user_input: dict[str, Any],
        processed: dict[str, Any],
    ) -> None:
        if "smart_comfort" not in user_input:
            return
        section = user_input["smart_comfort"]
        for key in ["use_feels_like", "smart_comfort_history_days"]:
            if key in section:
                processed[key] = section[key]
        # Always set, None when cleared, and removed again in async_step_advanced_settings.
        processed["mold_risk_window_type"] = section.get("mold_risk_window_type")

    def _process_external_data_sources(
        self, user_input: dict[str, Any], processed: dict[str, Any],
    ) -> None:
        if "external_data_sources" not in user_input:
            return
        section = user_input["external_data_sources"]
        _LOGGER.debug("external_data_sources section submitted: %s", section)
        existing = self.config_entry.options
        for toggle_key, entity_key in (
            ("use_outdoor_temp_entity", "outdoor_temp_entity"),
        ):
            submitted = (section.get(entity_key) or "").strip()
            if toggle_key in section:
                use = section[toggle_key]
            else:  # defensive, the schema default always fills the toggle in
                use = bool(submitted) or bool(existing.get(entity_key, ""))
            processed[entity_key] = submitted if use else ""
        processed["boiler_flow_temp_entity"] = section.get("boiler_flow_temp_entity") or ""

    def _process_polling_api(
        self,
        user_input: dict[str, Any],
        processed: dict[str, Any],
        errors: dict[str, str],
    ) -> None:
        if "polling_api" in user_input:
            section = user_input["polling_api"]
            for key in [
                "day_start_hour",
                "night_start_hour",
                "refresh_debounce_seconds",
                "api_history_retention_days",
                "smart_actions_debounce_seconds",
                "device_sync_delay_seconds",
                "hot_water_timer_duration",
                "presence_min_refresh_minutes",
                "weather_min_refresh_minutes",
                "mobile_devices_min_refresh_minutes",
            ]:
                if key in section:
                    processed[key] = section[key]

            processed["custom_day_interval"] = section.get("custom_day_interval")
            processed["custom_night_interval"] = section.get("custom_night_interval")

            if "mobile_devices_frequent_sync" in section:
                processed["mobile_devices_frequent_sync"] = section["mobile_devices_frequent_sync"]

        # An interval of 0 means automatic and is stored as None.
        day_interval = processed.get("custom_day_interval")
        if day_interval is not None and day_interval == 0:
            processed["custom_day_interval"] = None
        elif day_interval is not None and (day_interval < 1 or day_interval > MAX_CUSTOM_INTERVAL):
            errors["custom_day_interval"] = "interval_out_of_range"
            processed["custom_day_interval"] = None

        night_interval = processed.get("custom_night_interval")
        if night_interval is not None and night_interval == 0:
            processed["custom_night_interval"] = None
        elif night_interval is not None and (night_interval < 1 or night_interval > MAX_CUSTOM_INTERVAL):
            errors["custom_night_interval"] = "interval_out_of_range"
            processed["custom_night_interval"] = None

    async def _process_internet_bridge(
        self,
        user_input: dict[str, Any],
        processed: dict[str, Any],
        errors: dict[str, str],
    ) -> None:
        if "internet_bridge" not in user_input:
            return
        section = user_input["internet_bridge"]
        existing = self.config_entry.options
        bridge_serial = (section.get("bridge_serial") or "").strip()
        bridge_auth_key = (section.get("bridge_auth_key") or "").strip()
        processed["bridge_serial"] = bridge_serial or existing.get("bridge_serial", "")
        processed["bridge_auth_key"] = bridge_auth_key or existing.get("bridge_auth_key", "")
        # Check only a changed pair: an untouched section sends the stored values back, and that must not need the bridge to be reachable.
        if (processed["bridge_serial"], processed["bridge_auth_key"]) != (
            existing.get("bridge_serial", ""),
            existing.get("bridge_auth_key", ""),
        ) and (error := await self._check_bridge_credentials(processed["bridge_serial"], processed["bridge_auth_key"])):
            errors["base"] = error

    def _process_weather_compensation(
        self,
        user_input: dict[str, Any],
        processed: dict[str, Any],
        errors: dict[str, str],
    ) -> None:
        if "weather_compensation" not in user_input:
            return
        section = user_input["weather_compensation"]
        for key in (
            "wc_slope",
            "wc_curve_k",
            "wc_design_outdoor_temp",
            "wc_max_flow_temp",
            "wc_min_flow_temp",
            "wc_shutoff_temp",
            "wc_smoothing_window",
            "wc_room_compensation_enabled",
            "wc_room_compensation_factor",
            "wc_step_size",
            "wc_hysteresis",
        ):
            if key in section:
                processed[key] = section[key]
        # Always set, None when cleared, and removed again in async_step_advanced_settings.
        processed["wc_heating_system_preset"] = section.get("wc_heating_system_preset")
        processed["wc_smoothing_method"] = section.get("wc_smoothing_method")
        processed["wc_curve_shape"] = section.get("wc_curve_shape")

        wc_min = processed.get("wc_min_flow_temp", 30.0)
        wc_max = processed.get("wc_max_flow_temp", 65.0)
        if wc_min > wc_max:
            errors["weather_compensation"] = "wc_min_exceeds_max"

    async def _load_zones_with_heating_power(self) -> list[dict[str, str]]:
        if not hasattr(self.config_entry, "runtime_data") or self.config_entry.runtime_data is None:
            return []
        coordinator = self.config_entry.runtime_data
        data_loader = coordinator.data_loader
        zones_info = await self.hass.async_add_executor_job(data_loader.load_zones_info_file)
        zones_data = await self.hass.async_add_executor_job(data_loader.load_zones_file)

        result: list[dict[str, str]] = []
        if zones_data and zones_info:
            zone_states = zones_data.get("zoneStates") or {}
            zone_names_map = {
                str(z.get("id")): z.get("name", f"Zone {z.get('id')}")
                for z in zones_info
            }
            for zone_id, zone_data in zone_states.items():
                activity_data = zone_data.get("activityDataPoints") or {}
                if activity_data.get("heatingPower") is not None:
                    zone_name = zone_names_map.get(zone_id, f"Zone {zone_id}")
                    result.append({"value": zone_id, "label": zone_name})
        return result

    async def async_step_zone_config(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Show zone picker for per-zone configuration."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        if coordinator is None:
            return self.async_abort(reason="integration_not_ready")
        data_loader = coordinator.data_loader
        zones_info = await self.hass.async_add_executor_job(data_loader.load_zones_info_file)

        if not zones_info:
            return self.async_abort(reason="no_zones")

        zone_options = [
            {"value": str(z.get("id")), "label": z.get("name", f"Zone {z.get('id')}")}
            for z in live_zones(zones_info, coordinator.data)
            if is_climate_zone(z.get("type", ""))
        ]

        if not zone_options:
            return self.async_abort(reason="no_zones")

        if user_input is not None:
            self._selected_zone_id = user_input["zone_id"]
            return await self.async_step_zone_sensor_config()

        return self.async_show_form(
            step_id="zone_config",
            data_schema=vol.Schema(
                {
                    vol.Required("zone_id"): SelectSelector(
                        SelectSelectorConfig(
                            options=zone_options,  # type: ignore[typeddict-item]
                            mode=SelectSelectorMode.DROPDOWN,
                        ),
                    ),
                },
            ),
        )

    def _process_zone_sensor_input(
        self,
        user_input: dict[str, Any],
        existing_config: dict[str, Any] | None = None,
        *,
        is_heating: bool = False,
    ) -> dict[str, Any]:
        """Flatten the zone form sections, where a cleared field comes out as None so the save loop deletes its override."""
        all_values: dict[str, Any] = {}
        existing = existing_config or {}

        if "heating_section" in user_input:
            s = user_input["heating_section"]
            raw = s.get("heating_type")
            all_values["heating_type"] = _pick_option(raw, _HEATING_TYPE_KEYS, HEATING_TYPE_RADIATOR)
            raw = s.get("ufh_buffer_minutes")
            all_values["ufh_buffer_minutes"] = int(raw) if raw is not None else None
            all_values["adaptive_preheat"] = s.get("adaptive_preheat")

        if "comfort_section" in user_input:
            s = user_input["comfort_section"]
            all_values["window_type"] = s.get("window_type")

        if "sensor_section" in user_input:
            s = user_input["sensor_section"]
            # The schema default fills each toggle in, so the fallbacks below only guard a missing key.
            submitted_temp = (s.get("external_temp_sensor") or "").strip()
            if "use_external_temp" in s:
                use_ext_temp = s["use_external_temp"]
            else:
                use_ext_temp = bool(submitted_temp) or bool(existing.get("external_temp_sensor", ""))
            all_values["external_temp_sensor"] = submitted_temp if use_ext_temp else ""
            submitted_hum = (s.get("external_humidity_sensor") or "").strip()
            if "use_external_humidity" in s:
                use_ext_hum = s["use_external_humidity"]
            else:
                use_ext_hum = bool(submitted_hum) or bool(existing.get("external_humidity_sensor", ""))
            all_values["external_humidity_sensor"] = submitted_hum if use_ext_hum else ""
            all_values["zone_sensors_follow_external"] = bool(
                s.get("zone_sensors_follow_external", existing.get("zone_sensors_follow_external", False)),
            )
            if "svc_mode" in s:
                all_values["svc_mode"] = s["svc_mode"]
            if "svc_offset_min_change" in s:
                raw_min_change = float(s["svc_offset_min_change"])
                all_values["svc_offset_min_change"] = max(
                    SVC_OFFSET_MIN_CHANGE_MIN,
                    min(raw_min_change, SVC_OFFSET_MIN_CHANGE_MAX),
                )

        if "overlay_section" in user_input:
            s = user_input["overlay_section"]
            raw = s.get("overlay_mode")
            picked = _pick_option(raw, OVERLAY_MODE_KEYS, OVERLAY_MODE_DEFAULT.lower())
            # The option keys are the lowercase of the stored API values.
            all_values["overlay_mode"] = picked.upper() if picked is not None else None
            raw = s.get("timer_duration")
            if raw is None:
                all_values["timer_duration"] = None
            else:
                raw_timer = int(raw)
                all_values["timer_duration"] = max(
                    TIMER_DURATION_MIN, min(raw_timer, TIMER_DURATION_MAX),
                )
            # Only the heating form carries this field, so a missing key there means it was cleared.
            if is_heating:
                raw = s.get("write_route")
                all_values["write_route"] = _pick_option(raw, _WRITE_ROUTE_KEYS, WRITE_ROUTE_AUTO)

        if "temperature_section" in user_input:
            s = user_input["temperature_section"]
            raw_min = s.get("min_temp")
            raw_max = s.get("max_temp")
            # Clamped to the absolute bounds so a path that bypasses the UI selector cannot store an out-of-range value.
            clamped_min = (
                max(ZONE_TEMP_MIN_FLOOR, min(float(raw_min), ZONE_TEMP_MAX_CEILING))
                if raw_min is not None else None
            )
            clamped_max = (
                max(ZONE_TEMP_MIN_FLOOR, min(float(raw_max), ZONE_TEMP_MAX_CEILING))
                if raw_max is not None else None
            )
            # Inverted bounds, such as min 25 and max 10 from a hand edit, are swapped so the stored pair is consistent.
            if clamped_min is not None and clamped_max is not None and clamped_min > clamped_max:
                clamped_min, clamped_max = clamped_max, clamped_min
            all_values["min_temp"] = clamped_min
            all_values["max_temp"] = clamped_max
            raw = s.get("surface_temp_offset")
            all_values["surface_temp_offset"] = (
                max(SURFACE_TEMP_OFFSET_MIN, min(float(raw), SURFACE_TEMP_OFFSET_MAX)) if raw is not None else None
            )
            raw = s.get("display_temp_source")
            all_values["display_temp_source"] = _pick_option(raw, _DISPLAY_TEMP_SOURCE_KEYS, "auto")

        return all_values

    async def async_step_zone_sensor_config(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Configure all per-zone settings for a specific zone."""
        zone_id = self._selected_zone_id
        if not zone_id:
            return self.async_abort(reason="no_zones")

        coordinator = getattr(self.config_entry, "runtime_data", None)
        if coordinator is None:
            return self.async_abort(reason="integration_not_ready")
        zone_config_manager = coordinator.zone_config_manager
        errors: dict[str, str] = {}

        # zone_type also decides whether min_temp/max_temp resolve against AC hardware limits below.
        data_loader = coordinator.data_loader
        zones_info = await self.hass.async_add_executor_job(data_loader.load_zones_info_file)
        zone_name = zone_id
        zone_type = ""
        if zones_info:
            for z in zones_info:
                if str(z.get("id")) == zone_id:
                    zone_name = z.get("name", zone_id)
                    zone_type = z.get("type", "")
                    break
        zone_capabilities = (coordinator.data or {}).get("zone_capabilities", {}).get(zone_id, {})

        if user_input is not None:
            all_values = self._process_zone_sensor_input(
                user_input, zone_config_manager.get_zone_config(zone_id),
                is_heating=zone_type == "HEATING",
            )

            # Clearing the external sensor of a zone with an active SVC mode would silently stop the controller, so it is an inline error.
            existing = zone_config_manager.get_zone_config(zone_id)
            prev_sensor = existing.get("external_temp_sensor", "")
            new_sensor = all_values.get("external_temp_sensor", "")
            active_svc_mode = all_values.get(
                "svc_mode", existing.get("svc_mode", "off"),
            )
            if prev_sensor and not new_sensor and active_svc_mode != "off":
                errors["sensor_section"] = "svc_active_sensor_clear"

            if not errors:
                # window_type / AC min_temp / AC max_temp's live default can drift independently
                # of the stored dict, so skip-if-unchanged needs their resolved value, not the raw one.
                existing_display = {
                    **existing,
                    "window_type": zone_config_manager.get_effective_window_type(
                        zone_id, coordinator.config_manager,
                    ),
                    "overlay_mode": zone_config_manager.get_effective_overlay_mode(
                        zone_id, coordinator.overlay_mode,
                    ),
                    "timer_duration": zone_config_manager.get_effective_timer_duration(
                        zone_id, coordinator.timer_duration,
                    ),
                    "write_route": zone_config_manager.get_write_route(zone_id),
                }
                if zone_type == "AIR_CONDITIONING":
                    existing_display["min_temp"] = zone_config_manager.get_effective_min_temp(
                        zone_id, zone_capabilities,
                    )
                    existing_display["max_temp"] = zone_config_manager.get_effective_max_temp(
                        zone_id, zone_capabilities,
                    )
                for key, value in all_values.items():
                    if value is None:
                        await zone_config_manager.async_delete_zone_value(zone_id, key)
                        continue
                    if value == existing_display.get(key):
                        continue
                    await zone_config_manager.async_set_zone_value(zone_id, key, value)

                # Zone values live outside the config entry, so the entry options are returned unchanged.
                return self.async_create_entry(title="", data=self.config_entry.options)

        config = zone_config_manager.get_zone_config(zone_id)

        cur_heating = _pick_option(
            config.get("heating_type", HEATING_TYPE_RADIATOR), _HEATING_TYPE_KEYS, HEATING_TYPE_RADIATOR,
        )
        cur_ufh_buffer = config.get("ufh_buffer_minutes", 30)
        cur_adaptive = config.get("adaptive_preheat", "off")
        if isinstance(cur_adaptive, bool):
            cur_adaptive = "active" if cur_adaptive else "off"
        cur_window_type = zone_config_manager.get_effective_window_type(
            zone_id, coordinator.config_manager,
        )
        cur_temp_sensor = config.get("external_temp_sensor", "")
        cur_humidity_sensor = config.get("external_humidity_sensor", "")
        cur_svc_mode = config.get("svc_mode", "off")
        cur_svc_offset_min_change = config.get("svc_offset_min_change", 0.5)
        cur_use_ext_temp = bool(cur_temp_sensor)
        cur_use_ext_humidity = bool(cur_humidity_sensor)
        cur_follow_external = bool(config.get("zone_sensors_follow_external", False))
        cur_overlay = _pick_option(
            str(zone_config_manager.get_effective_overlay_mode(zone_id, coordinator.overlay_mode)).lower(),
            OVERLAY_MODE_KEYS, OVERLAY_MODE_DEFAULT.lower(),
        )
        cur_write_route = zone_config_manager.get_write_route(zone_id)
        cur_display_temp_source = _pick_option(
            config.get("display_temp_source", "auto"), _DISPLAY_TEMP_SOURCE_KEYS, "auto",
        )
        cur_timer = str(zone_config_manager.get_effective_timer_duration(zone_id, coordinator.timer_duration))
        if zone_type == "AIR_CONDITIONING":
            cur_min_temp = zone_config_manager.get_effective_min_temp(zone_id, zone_capabilities)
            cur_max_temp = zone_config_manager.get_effective_max_temp(zone_id, zone_capabilities)
        else:
            cur_min_temp = config.get("min_temp", 5.0)
            cur_max_temp = config.get("max_temp", 25.0)
        cur_surface_offset = config.get("surface_temp_offset", 0.0)

        # Built apart from the schema dict so mypy does not unify its vol.Required keys with the surrounding vol.Optional ones.
        svc_fields: dict[Any, Any] = {}
        if zone_type == "HEATING" and (cur_temp_sensor or cur_use_ext_temp):
            svc_fields[vol.Required("svc_mode", default=cur_svc_mode)] = SelectSelector(
                SelectSelectorConfig(
                    # Ordering signals recommendation: Offset Sync before Valve Target.
                    options=["off", "offset_sync", "valve_target"],
                    translation_key="svc_mode",
                    mode=SelectSelectorMode.DROPDOWN,
                ),
            )
            if cur_svc_mode == "offset_sync":
                svc_fields[vol.Required("svc_offset_min_change", default=cur_svc_offset_min_change)] = NumberSelector(
                    NumberSelectorConfig(
                        min=0.5, max=3.0, step=0.5,
                        mode=NumberSelectorMode.SLIDER,
                        unit_of_measurement="°C",
                    ),
                )

        route_fields: dict[Any, Any] = {}
        if zone_type == "HEATING":
            route_fields[vol.Optional("write_route", description={"suggested_value": cur_write_route})] = (
                SelectSelector(
                    SelectSelectorConfig(
                        options=list(_WRITE_ROUTE_KEYS),
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key="zone_write_route",
                    ),
                )
            )

        return self.async_show_form(
            step_id="zone_sensor_config",
            data_schema=vol.Schema(
                {
                    vol.Required("temperature_section"): data_entry_flow.section(
                        vol.Schema(
                            {
                                vol.Optional(
                                    "min_temp", description={"suggested_value": cur_min_temp},
                                ): NumberSelector(
                                    NumberSelectorConfig(
                                        min=5.0, max=25.0, step=0.5,
                                        mode=NumberSelectorMode.BOX,
                                        unit_of_measurement="°C",
                                    ),
                                ),
                                vol.Optional(
                                    "max_temp", description={"suggested_value": cur_max_temp},
                                ): NumberSelector(
                                    NumberSelectorConfig(
                                        min=15.0, max=30.0, step=0.5,
                                        mode=NumberSelectorMode.BOX,
                                        unit_of_measurement="°C",
                                    ),
                                ),
                                vol.Optional(
                                    "surface_temp_offset", description={"suggested_value": cur_surface_offset},
                                ): NumberSelector(
                                    NumberSelectorConfig(
                                        min=SURFACE_TEMP_OFFSET_MIN,
                                        max=SURFACE_TEMP_OFFSET_MAX,
                                        step=SURFACE_TEMP_OFFSET_STEP,
                                        mode=NumberSelectorMode.BOX,
                                        unit_of_measurement="°C",
                                    ),
                                ),
                                vol.Optional(
                                    "display_temp_source", description={"suggested_value": cur_display_temp_source},
                                ): SelectSelector(
                                    SelectSelectorConfig(
                                        options=list(_DISPLAY_TEMP_SOURCE_KEYS),
                                        mode=SelectSelectorMode.DROPDOWN,
                                        translation_key="zone_display_temp_source",
                                    ),
                                ),
                            },
                        ),
                        {"collapsed": False},
                    ),
                    vol.Required("heating_section"): data_entry_flow.section(
                        vol.Schema(
                            {
                                vol.Optional(
                                    "heating_type", description={"suggested_value": cur_heating},
                                ): SelectSelector(
                                    SelectSelectorConfig(
                                        options=list(_HEATING_TYPE_KEYS),
                                        mode=SelectSelectorMode.DROPDOWN,
                                        translation_key="zone_heating_type",
                                    ),
                                ),
                                vol.Optional(
                                    "ufh_buffer_minutes", description={"suggested_value": cur_ufh_buffer},
                                ): NumberSelector(
                                    NumberSelectorConfig(
                                        min=0, max=60, step=5,
                                        mode=NumberSelectorMode.BOX,
                                        unit_of_measurement="min",
                                    ),
                                ),
                                vol.Optional(
                                    "adaptive_preheat", description={"suggested_value": cur_adaptive},
                                ): SelectSelector(
                                    SelectSelectorConfig(
                                        options=["off", "active", "passive"],
                                        mode=SelectSelectorMode.DROPDOWN,
                                        translation_key="adaptive_preheat_mode",
                                    ),
                                ),
                            },
                        ),
                        {"collapsed": False},
                    ),
                    vol.Required("sensor_section"): data_entry_flow.section(
                        vol.Schema(
                            {
                                vol.Optional(
                                    "use_external_temp", default=cur_use_ext_temp,
                                ): BooleanSelector(),
                                vol.Optional(
                                    "external_temp_sensor",
                                    description={"suggested_value": cur_temp_sensor}
                                    if cur_temp_sensor else None,
                                ): EntitySelector(
                                    EntitySelectorConfig(
                                        domain="sensor", device_class="temperature",
                                    ),
                                ),
                                vol.Optional(
                                    "use_external_humidity", default=cur_use_ext_humidity,
                                ): BooleanSelector(),
                                vol.Optional(
                                    "external_humidity_sensor",
                                    description={"suggested_value": cur_humidity_sensor}
                                    if cur_humidity_sensor else None,
                                ): EntitySelector(
                                    EntitySelectorConfig(
                                        domain="sensor", device_class="humidity",
                                    ),
                                ),
                                vol.Optional(
                                    "zone_sensors_follow_external", default=cur_follow_external,
                                ): BooleanSelector(),
                                **svc_fields,
                            },
                        ),
                        {"collapsed": True},
                    ),
                    vol.Required("comfort_section"): data_entry_flow.section(
                        vol.Schema(
                            {
                                vol.Optional(
                                    "window_type", description={"suggested_value": cur_window_type},
                                ): SelectSelector(
                                    SelectSelectorConfig(
                                        options=["single_pane", "double_pane", "triple_pane", "passive_house"],
                                        translation_key="mold_risk_window_type",
                                        mode=SelectSelectorMode.DROPDOWN,
                                    ),
                                ),
                            },
                        ),
                        {"collapsed": True},
                    ),
                    vol.Required("overlay_section"): data_entry_flow.section(
                        vol.Schema(
                            {
                                vol.Optional(
                                    "overlay_mode", description={"suggested_value": cur_overlay},
                                ): SelectSelector(
                                    SelectSelectorConfig(
                                        options=list(OVERLAY_MODE_KEYS),
                                        mode=SelectSelectorMode.DROPDOWN,
                                        translation_key="zone_overlay_mode",
                                    ),
                                ),
                                vol.Optional(
                                    "timer_duration", description={"suggested_value": cur_timer},
                                ): SelectSelector(
                                    SelectSelectorConfig(
                                        options=TIMER_DURATION_OPTIONS,
                                        mode=SelectSelectorMode.DROPDOWN,
                                    ),
                                ),
                                **route_fields,
                            },
                        ),
                        {"collapsed": True},
                    ),
                },
            ),
            errors=errors,
            description_placeholders={"zone_name": zone_name},
        )
