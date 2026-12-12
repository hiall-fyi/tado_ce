"""Constants shared across the Tado CE integration."""

from __future__ import annotations

from datetime import datetime, timedelta
import os
from pathlib import Path
from typing import Any, Final

DOMAIN = "tado_ce"
MANUFACTURER = "Joe Yiu (@hiall-fyi)"

SIGNAL_HOMEKIT_UPDATE = "tado_ce_homekit_update_{home_id}"

EVENT_READY: Final[str] = "tado_ce_ready"

TADO_BRIDGE_MODELS = ["IB01", "IB02"]

# The Bridge API has its own auth key and does not count toward the cloud quota.
BRIDGE_POLL_INTERVAL_SECONDS: Final[float] = 60.0

_BASE_CONFIG_DIR = os.environ.get("TADO_CE_CONFIG_DIR", "/config")
# Under .storage so a HACS upgrade cannot overwrite the data files.
DATA_DIR = Path(_BASE_CONFIG_DIR) / ".storage" / "tado_ce"

SERVICE_SET_CLIMATE_TIMER = "set_climate_timer"
SERVICE_SET_CLIMATE_SCHEDULE_TEMPERATURE = "set_climate_schedule_temperature"
SERVICE_SET_WATER_HEATER_TIMER = "set_water_heater_timer"
SERVICE_RESUME_CLIMATE_SCHEDULE = "resume_climate_schedule"
SERVICE_RESUME_WATER_HEATER_SCHEDULE = "resume_water_heater_schedule"
SERVICE_SET_CLIMATE_ACTIVE_TIMETABLE = "set_climate_active_timetable"
SERVICE_GET_CLIMATE_SCHEDULE = "get_climate_schedule"
SERVICE_SET_CLIMATE_SCHEDULE_BLOCKS = "set_climate_schedule_blocks"
SERVICE_SET_TEMP_OFFSET = "set_climate_temperature_offset"
SERVICE_GET_CLIMATE_TEMPERATURE_OFFSET = "get_climate_temperature_offset"
SERVICE_GET_FLOW_TEMPERATURE_SETTINGS = "get_flow_temperature_settings"
SERVICE_ADD_METER_READING = "add_meter_reading"
SERVICE_IDENTIFY_DEVICE = "identify_device"
SERVICE_SET_CLIMATE_AWAY_CONFIGURATION = "set_climate_away_configuration"
SERVICE_ACTIVATE_CLIMATE_OPEN_WINDOW = "activate_climate_open_window"
SERVICE_DEACTIVATE_CLIMATE_OPEN_WINDOW = "deactivate_climate_open_window"
SERVICE_SET_CLIMATE_OPEN_WINDOW_MODE = "set_climate_open_window_mode"
SERVICE_RESTORE_CLIMATE_PREVIOUS_STATE = "restore_climate_previous_state"
SERVICE_RESTORE_WATER_HEATER_PREVIOUS_STATE = "restore_water_heater_previous_state"
SERVICE_TURN_OFF_ALL_CLIMATE_ZONES = "turn_off_all_climate_zones"
SERVICE_REFRESH = "refresh"

FORCEABLE_FETCH_MOBILE = "mobile_devices"
FORCEABLE_FETCH_HOME_STATE = "home_state"
FORCEABLE_FETCH_WEATHER = "weather"
FORCEABLE_FETCH_ZONE_STATES = "zone_states"

TADO_API_BASE = "https://my.tado.com/api/v2"
TADO_GRAPHQL_API = "https://ext.api.tado.com/apps/graphql"
TADO_AUTH_URL = "https://login.tado.com/oauth2"
CLIENT_ID = "1bb50063-6b0c-4d11-bd99-387f4a91cc46"

API_ENDPOINT_ME = f"{TADO_API_BASE}/me"
API_ENDPOINT_DEVICES = f"{TADO_API_BASE}/devices"

AUTH_ENDPOINT_DEVICE = f"{TADO_AUTH_URL}/device_authorize"
AUTH_ENDPOINT_TOKEN = f"{TADO_AUTH_URL}/token"

# Polling intervals are in minutes. MIN_POLLING_INTERVAL is a uniform adaptive floor: a bigger daily quota does not buy a faster automatic cadence.
MIN_POLLING_INTERVAL = 5
DEFAULT_DAY_INTERVAL = 30
DEFAULT_NIGHT_INTERVAL = 120
RESET_CLAMP_SLACK_MINUTES = 2
LATE_RESET_FLOOR_MINUTES = 15
LATE_RESET_WINDOW_HOURS = 2
SMART_VALVE_NIGHT_FLOOR_MINUTES = 30
MAX_POLLING_INTERVAL = 120
MAX_CUSTOM_INTERVAL = 1440
POLLING_SAFETY_BUFFER = 0.90
# This is the floor of the window that treats a quota rise as the reset; the window widens to the lag stored with the last recorded reset.
QUOTA_RESET_EARLY_WINDOW_MINUTES: Final = MAX_POLLING_INTERVAL

# Polling pauses when remaining calls fall to the larger of the absolute floor and the percentage of the daily limit.
QUOTA_RESERVE_CALLS = 5
QUOTA_RESERVE_PERCENT = 0.05

# Even manual actions are blocked when remaining calls are at or below this.
QUOTA_BOOTSTRAP_CALLS = 3

# Smart Day/Night conserving starts at the larger of the floor and the percentage of the daily limit.
LOW_QUOTA_RESERVE_PERCENT = 0.10
LOW_QUOTA_RESERVE_FLOOR = 100

DAY_TYPES: Final[dict[str, list[str]]] = {
    "ONE_DAY": ["MONDAY_TO_SUNDAY"],
    "THREE_DAY": ["MONDAY_TO_FRIDAY", "SATURDAY", "SUNDAY"],
    "SEVEN_DAY": ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"],
}

# Tado's id for each timetable type, as sent to PUT activeTimetable.
ACTIVE_TIMETABLE_IDS: Final[dict[str, int]] = {"ONE_DAY": 0, "THREE_DAY": 1, "SEVEN_DAY": 2}

MAX_SCHEDULE_FETCH_CALLS: Final[int] = 1 + max(len(days) for days in DAY_TYPES.values())

SCHEDULE_FILL_MAX_QUOTA_FRACTION = 0.25
ASSUMED_DAILY_LIMIT_UNKNOWN_TIER = 100

DEFAULT_WEATHER_MIN_REFRESH_MINUTES: Final[int] = 30
MIN_WEATHER_MIN_REFRESH_MINUTES: Final[int] = 15
MAX_WEATHER_MIN_REFRESH_MINUTES: Final[int] = 120

DEFAULT_PRESENCE_MIN_REFRESH_MINUTES: Final[int] = 5
MIN_PRESENCE_MIN_REFRESH_MINUTES: Final[int] = 1
MAX_PRESENCE_MIN_REFRESH_MINUTES: Final[int] = 60

DEFAULT_MOBILE_DEVICES_MIN_REFRESH_MINUTES: Final[int] = 5
MIN_MOBILE_DEVICES_MIN_REFRESH_MINUTES: Final[int] = 1
MAX_MOBILE_DEVICES_MIN_REFRESH_MINUTES: Final[int] = 60

# Counts under any id outside MECHANISM_IDS are dropped.
MECH_POLL_SKIP: Final[str] = "poll_skip"
MECH_POLL_PAUSE: Final[str] = "poll_pause"
MECH_HK_PUT_AGREE: Final[str] = "homekit_put_agree"
MECH_HK_PUT_70402: Final[str] = "homekit_put_70402"
MECH_PREHEAT_PUT: Final[str] = "preheat_put"
MECH_SVC_CLOUD_WRITE: Final[str] = "svc_cloud_write"
MECH_BRIDGE_API_CALL: Final[str] = "bridge_api_call"
MECH_REFRESH_PROBE: Final[str] = "refresh_probe"
MECHANISM_IDS: Final[frozenset[str]] = frozenset(
    {
        MECH_POLL_SKIP,
        MECH_POLL_PAUSE,
        MECH_HK_PUT_AGREE,
        MECH_HK_PUT_70402,
        MECH_PREHEAT_PUT,
        MECH_SVC_CLOUD_WRITE,
        MECH_BRIDGE_API_CALL,
        MECH_REFRESH_PROBE,
    }
)
# Upper edges in minutes; any age above the last edge lands in the gt_<last> bucket.
FRESHNESS_BUCKET_MINUTES: Final[tuple[int, ...]] = (5, 15, 30, 60, 120, 240)
# Upper edges in seconds; any age above the last edge lands in the gt_<last> bucket.
PUT_AGREE_BUCKET_SECONDS: Final[tuple[int, ...]] = (20, 40, 60, 90, 120)
# A put with no agreeing fetch within this many seconds is counted as unagreed.
HOMEKIT_PUT_PENDING_MAX_SECONDS: Final[float] = 900.0

# Window U-values are in W/m²K.
WINDOW_U_VALUES = {
    "single_pane": 5.0,
    "double_pane": 2.7,
    "triple_pane": 1.0,
    "passive_house": 0.8,
}
DEFAULT_WINDOW_TYPE = "double_pane"
INTERIOR_SURFACE_HEAT_TRANSFER_COEFFICIENT = 8.0  # W/m²K

OVERLAY_MODE_TADO_MODE = "TADO_MODE"
OVERLAY_MODE_TIMER = "TIMER"
OVERLAY_MODE_MANUAL = "MANUAL"

# MANUAL is what a HomeKit local write produces.
OVERLAY_MODE_DEFAULT = OVERLAY_MODE_MANUAL

OVERLAY_MODE_KEYS = ("manual", "tado_mode", "timer")

# The display names are the Tado app's own wording.
OVERLAY_MODE_MAP = {
    "Until you resume schedule": OVERLAY_MODE_MANUAL,
    "Until next automatic change": OVERLAY_MODE_TADO_MODE,
    "Timer": OVERLAY_MODE_TIMER,
}
OVERLAY_MODE_REVERSE_MAP = {v: k for k, v in OVERLAY_MODE_MAP.items()}

# "auto" lets MANUAL writes go over HomeKit, "cloud" always uses the API.
WRITE_ROUTE_AUTO = "auto"
WRITE_ROUTE_CLOUD = "cloud"

TIMER_DURATION_DEFAULT = 60

DEFAULT_ZONE_CONFIG = {
    "heating_type": "radiator",
    "ufh_buffer_minutes": 30,
    "adaptive_preheat": "off",
    "window_type": "double_pane",
    "external_temp_sensor": "",
    "external_humidity_sensor": "",
    "zone_sensors_follow_external": False,
    "overlay_mode": OVERLAY_MODE_DEFAULT,
    "write_route": WRITE_ROUTE_AUTO,
    "display_temp_source": "auto",
    "timer_duration": TIMER_DURATION_DEFAULT,  # minutes
    "min_temp": 5.0,  # °C
    "max_temp": 25.0,  # °C
    "surface_temp_offset": 0.0,  # °C
    "svc_mode": "off",
    "svc_offset_min_change": 0.5,  # °C
}

# A reading outside this Celsius range is treated as a bad sensor.
EXTERNAL_TEMPERATURE_MIN_C: Final = -60.0
EXTERNAL_TEMPERATURE_MAX_C: Final = 130.0

SURFACE_TEMP_OFFSET_MIN = -5.0
SURFACE_TEMP_OFFSET_MAX = 5.0
SURFACE_TEMP_OFFSET_STEP = 0.1

ZONE_TEMP_MIN_FLOOR = 5.0
ZONE_TEMP_MAX_CEILING = 30.0  # Tado hardware limit

HEATING_TYPE_RADIATOR = "radiator"

OPEN_WINDOW_DEFAULT_TEMP = 5.0  # °C
OPEN_WINDOW_DEFAULT_TIMEOUT = 900  # seconds

TIMER_DURATION_MIN = 1
TIMER_DURATION_MAX = 720  # minutes, the Tado app's 12-hour cap

TIMER_DURATION_OPTIONS = [
    "15", "30", "45", "60", "90", "120", "180",
    "240", "360", "480", "600", "720",
]

WINDOW_TYPE_MAP = {
    "Single Pane": "single_pane",
    "Double Pane": "double_pane",
    "Triple Pane": "triple_pane",
    "Passive House": "passive_house",
}
WINDOW_TYPE_REVERSE_MAP = {v: k for k, v in WINDOW_TYPE_MAP.items()}

# Tado's API rejects exactly -10.0 (its real floor is -9.99), so -9.9 stays clear of it after 1-decimal rounding.
DEVICE_OFFSET_MIN: float = -9.9
DEVICE_OFFSET_MAX: float = 10.0


INSIGHT_RUNTIME_STATE_KEY = "insight_runtime_state"

ZONE_IDENTITY_KEY = "zone_identity"

ZONE_TYPE_BASELINE_KEY = "zone_type_baseline"


def is_valid_device_offset(value: float | None) -> bool:
    """Return True if value is a finite number within the valid offset range."""
    if value is None:
        return False
    try:
        f = float(value)
    except (TypeError, ValueError):
        return False
    return DEVICE_OFFSET_MIN <= f <= DEVICE_OFFSET_MAX

# Temperatures are in °C and durations in seconds.
SMART_VALVE_HYSTERESIS: Final[float] = 0.3
SMART_VALVE_MIN_CHANGE: Final[float] = 0.5
SMART_VALVE_CLOUD_RATE_LIMIT: Final[float] = 300.0
SMART_VALVE_DEBOUNCE_WINDOW: Final[float] = 3.0
ABSOLUTE_MAX_VALVE_TARGET: Final[float] = 30.0
HOMEKIT_WRITE_GRACE_SECONDS: Final[float] = 60.0  # manual override detection is suppressed this long after a write
SVC_RESUME_RETRY_SECONDS: Final[float] = 300.0
SVC_RESUME_RETRY_MAX_SECONDS: Final[float] = 21600.0

SVC_MODE_VALVE_TARGET: Final[str] = "valve_target"
SVC_MODE_OFFSET_SYNC: Final[str] = "offset_sync"

SVC_OFFSET_MIN_CHANGE: Final[float] = 0.5  # °C
SVC_OFFSET_MIN_CHANGE_MIN: Final[float] = 0.5  # °C
SVC_OFFSET_MIN_CHANGE_MAX: Final[float] = 3.0  # °C

# Caps one write because inside_temperature can be momentarily unreliable while a zone is off.
SVC_OFFSET_MAX_STEP: Final[float] = 1.0  # °C

# The API reports temperature to 0.1°C, so a smaller difference is no change.
SVC_OFFSET_TRV_EPSILON: Final[float] = 0.05  # °C

SMART_ACTIONS_DEBOUNCE_DEFAULT = 3  # seconds
SMART_ACTIONS_DEBOUNCE_MIN = 0  # 0 = disabled
SMART_ACTIONS_DEBOUNCE_MAX = 10  # seconds

DEVICE_SYNC_DELAY_DEFAULT = 1.0  # seconds
DEVICE_SYNC_DELAY_MIN = 0.5  # seconds
DEVICE_SYNC_DELAY_MAX = 5.0  # seconds
DEVICE_SYNC_QUEUE_MAX_DEPTH = 20

MAX_RETRY_ATTEMPTS: Final = 3
# 2 is a cautious guess, no captured blip confirms it.
ZONE_STATES_EMPTY_CONFIRMATIONS: Final = 2
RETRY_BASE_DELAY: Final = 2  # seconds
MAX_RETRY_DELAY: Final = 30  # seconds

QUOTA_WARNING_PERCENTAGE: Final[int] = 80

_RATE_LIMIT_MIN_S: Final = 10  # seconds
_RATE_LIMIT_MAX_S: Final = 300  # seconds
_RATE_LIMIT_DEFAULT_S: Final = 60  # seconds

HOMEKIT_STALENESS_THRESHOLD: Final[timedelta] = timedelta(minutes=5)

# Healthy device readings lag up to about 65 minutes and the HomeKit cloud sync adds up to 120, so a shorter limit would hide live readings.
CLOUD_READING_STALE_AFTER: Final[timedelta] = timedelta(hours=4)
# The 2 hours rests on a single observed sample and is not yet verified.
CLOUD_READING_REPORT_SLACK: Final[timedelta] = timedelta(hours=2)

# Must stay below the staleness threshold.
HOMEKIT_CACHE_REFRESH_SECONDS: Final[float] = HOMEKIT_STALENESS_THRESHOLD.total_seconds() * 0.4

DEFAULT_HOMEKIT_CLOUD_SYNC_MINUTES: Final[int] = 30
MIN_HOMEKIT_CLOUD_SYNC_MINUTES: Final[int] = 5
MAX_HOMEKIT_CLOUD_SYNC_MINUTES: Final[int] = 120

HOMEKIT_DROP_FETCH_MIN_GAP_SECONDS: Final[float] = 600.0

COLD_START_RETRY_SECONDS: Final[float] = 60.0
# A refused catch-up tries again after 2x then 4x the first delay, three attempts in total.
COLD_START_RETRY_MAX_ATTEMPTS: Final[int] = 3

HOMEKIT_WRITE_TIMEOUT_SECONDS: Final[float] = 3.0

# Puts each within this many seconds of the previous one form one burst.
HOMEKIT_BURST_GAP_SECONDS: Final[float] = 5.0

# Radiator valves (VA02) and the wall thermostat (RU02) are the devices whose HomeKit target heating state means power; any other device in a zone keeps the cloud power.
HOMEKIT_POWER_DEVICE_TYPES: Final = frozenset({"VA02", "RU02"})

# How long the Tado cloud takes to show a HomeKit put, before its poll can be trusted to confirm or refute it.
HOMEKIT_CLOUD_LAG_SECONDS: Final[float] = 90.0

# Whether a HomeKit put of each kind schedules a verification fetch; False leaves the regular poll to verify it.
VERIFY_FETCH_BY_KIND: Final[dict[str, bool]] = {
    "temperature": True,
    "power_on": True,
    "power_off": True,
    "timer": True,
    "mode": True,
    "fan": True,
    "swing": True,
    "operation": True,
}

# True asks for one spaced zone fetch when a valve zone's target or power changes over HomeKit and the change is not ours; False leaves it to the regular poll.
DEMAND_FETCH_ON_FOREIGN_CHANGE: Final = False

# Extra seconds after a HomeKit-originated OFF before a zone fetch may release the app-off hold; 0.0 adds no delay.
HOMEKIT_OFF_RELEASE_LAG_SECONDS: Final[float] = 0.0


def homekit_change_is_newer_than_fetch(
    changed_at: datetime | None,
    observed_at: datetime | None,
    fetch_epoch: datetime | None,
    lag_seconds: float = 0.0,
) -> bool:
    """Return True when a HomeKit change is newer than the published cloud fetch, less the lag the cloud needs to show it."""
    # With no fetch published any reading counts; a poll-seeded entry has no change time, so once a fetch exists it never counts.
    if fetch_epoch is None:
        return observed_at is not None
    return changed_at is not None and changed_at > fetch_epoch - timedelta(seconds=lag_seconds)

# After the lag, how long an unconfirmed HomeKit put may still be resent over the cloud.
HOMEKIT_EXPIRE_WINDOW_SECONDS: Final[float] = 120.0

# Longest a zone fetch that follows a chained write is expected to run.
HOMEKIT_CHAINED_FETCH_MAX_SECONDS: Final[float] = 110.0

WRITE_FAILURE_THRESHOLD: Final[int] = 3
WRITE_CIRCUIT_OPEN_SECONDS: Final[float] = 300.0

CACHE_REFRESH_FAILURE_THRESHOLD: Final[int] = 3
# A read loop that keeps failing backs its reconnects off to one per this many seconds.
HOMEKIT_LOOP_RECONNECT_MIN_GAP_SECONDS: Final[float] = 3600.0

# Retrying stops after this many polls with no newly mapped zone, because the remaining zones have no matching bridge accessory.
MAPPING_RETRY_STALL_LIMIT: Final[int] = 3

# The drift refresh reads one room's device offset each time this interval passes, because the per-write readback only proves our own writes landed, not later server-side drift.
OFFSET_DRIFT_REFRESH_SECONDS: Final[int] = 30 * 60

# Without a periodic refresh, connectionState, currentFwVersion and batteryState freeze at boot because they only arrive in zone-info.
ZONES_INFO_REFRESH_SECONDS_PAID: Final[int] = 60 * 60
ZONES_INFO_REFRESH_SECONDS_FREE: Final[int] = 4 * 60 * 60
# The 100-call free tier reports limit=100, so limit <= 200 detects it with padding for a small Tado-side change.
ZONES_INFO_FREE_TIER_THRESHOLD: Final[int] = 200

CLIMATE_ZONE_TYPES: Final[frozenset[str]] = frozenset({"HEATING", "AIR_CONDITIONING"})

CAPABILITY_ZONE_TYPES: Final[frozenset[str]] = frozenset(
    {"AIR_CONDITIONING", "HOT_WATER"},
)

# 14 days of 24 hourly readings.
OUTDOOR_TEMP_HISTORY_MAX: Final = 336

ENTITY_FRESHNESS_EXPIRY_SECONDS: Final[int] = 60

OPTIMISTIC_WINDOW_BUFFER_SECONDS: Final[float] = 2.0

# Equals DEFAULT_REFRESH_DEBOUNCE_SECONDS (15) plus OPTIMISTIC_WINDOW_BUFFER_SECONDS (2).
DEFAULT_OPTIMISTIC_WINDOW_SECONDS: Final[float] = 17.0

SECONDS_PER_DAY: Final[int] = 86400

INSIGHT_ESCALATION_DAYS: Final[int] = 14

# Comfort deviation thresholds are in °C from the comfort target.
_COMFORT_FREEZING_THRESHOLD: Final[int] = -6
_COMFORT_COLD_THRESHOLD: Final[int] = -4
_COMFORT_COOL_THRESHOLD: Final[int] = -2
_COMFORT_WARM_THRESHOLD: Final[int] = 2
_COMFORT_HOT_THRESHOLD: Final[int] = 4
_COMFORT_SWELTERING_THRESHOLD: Final[int] = 6

_HUMIDITY_DRY_THRESHOLD: Final[int] = 35  # %
_HUMIDITY_HUMID_THRESHOLD: Final[int] = 70  # %

ENTITY_DATA_CONDENSATION_RISK: Final[str] = "condensation_risk"
ENTITY_DATA_PREHEAT_NOW: Final[str] = "preheat_now"
ENTITY_DATA_PREHEAT_ADVISOR: Final[str] = "preheat_advisor"


def is_climate_zone(zone_type: str) -> bool:
    """Return True if zone_type is a climate-controlled zone (heating or AC)."""
    return zone_type in CLIMATE_ZONE_TYPES


def get_climate_zone_ids(zones_info: list[dict[str, Any]]) -> set[str]:
    """Build a set of zone IDs for climate zones only."""
    return {str(z.get("id")) for z in zones_info if z.get("type") in CLIMATE_ZONE_TYPES}

