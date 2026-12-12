"""Tado CE state reconciler: merges local HomeKit reads with cloud API data."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any, Final

from homeassistant.util import dt as dt_util

from .const import HOMEKIT_STALENESS_THRESHOLD, homekit_change_is_newer_than_fetch

if TYPE_CHECKING:
    from .homekit_provider import HomeKitLocalProvider

_LOGGER = logging.getLogger(__name__)

# After a local write the bridge can still echo the pre-write target, so the cloud or optimistic value wins for this long.
WRITE_PROTECTION_WINDOW: Final[timedelta] = timedelta(minutes=3)


class StateReconciler:
    """Decide whether each merged characteristic comes from HomeKit, cloud, or external."""

    def __init__(self) -> None:
        self._local_provider: HomeKitLocalProvider | None = None
        self._write_timestamps: dict[str, Any] = {}
        self._write_counts: dict[str, int] = {}
        # The last merge source per zone and characteristic, so a change is logged once and not on every poll.
        self._prev_sources: dict[str, str] = {}

    @property
    def local_provider(self) -> HomeKitLocalProvider | None:
        """Return the attached local provider, or None when offline."""
        return self._local_provider

    @local_provider.setter
    def local_provider(self, provider: HomeKitLocalProvider | None) -> None:
        self._local_provider = provider

    def record_local_write(self, zone_id: str) -> None:
        """Stamp a local write for `zone_id` so its target is protected from a stale HomeKit echo until the window expires."""
        self._write_timestamps[zone_id] = dt_util.utcnow()
        self._write_counts[zone_id] = self._write_counts.get(zone_id, 0) + 1

    def write_count(self, zone_id: str) -> int:
        """Return how many writes `record_local_write` has seen for `zone_id`."""
        return self._write_counts.get(zone_id, 0)

    def last_write_stamp(self, zone_id: str) -> datetime | None:
        """Return the time `record_local_write` last stamped `zone_id`, or None."""
        return self._write_timestamps.get(zone_id)

    def forget_zone(self, zone_id: str) -> bool:
        """Drop a deleted zone's write stamp and merge-source transitions; True when it held any."""
        held = self._write_timestamps.pop(zone_id, None) is not None
        held = self._write_counts.pop(zone_id, None) is not None or held
        for characteristic in ("temp", "humidity", "target_temp"):
            held = self._prev_sources.pop(f"{zone_id}_{characteristic}", None) is not None or held
        return held

    def _get_fresh_local_value(
        self,
        zone_id: str,
        getter: str,
    ) -> tuple[float | int | None, bool]:
        if not self._local_provider or not self._local_provider.is_connected:
            return None, False
        method = getattr(self._local_provider, getter)
        result = method(zone_id)
        if not isinstance(result, tuple) or len(result) != 3:
            return None, False
        value, _changed_at, observed_at = result
        if value is None:
            return None, False
        if observed_at is None:
            return None, False
        age = dt_util.utcnow() - observed_at
        if age >= HOMEKIT_STALENESS_THRESHOLD:
            return None, False
        return value, True

    def last_source(self, zone_id: str, characteristic: str) -> str | None:
        """Return the source the last merge reported for `temp`, `humidity` or `target_temp`, or None."""
        return self._prev_sources.get(f"{zone_id}_{characteristic}")

    def _log_source_transition(
        self,
        zone_id: str,
        characteristic: str,
        new_source: str,
        value: float | int | None,
        detail: str = "",
    ) -> None:
        key = f"{zone_id}_{characteristic}"
        prev_source = self._prev_sources.get(key)
        if prev_source != new_source:
            _LOGGER.debug(
                "State Reconciler: zone %s %s source %s → %s (value=%s)%s",
                zone_id, characteristic,
                prev_source or "none", new_source, value, f" {detail}" if detail else "",
            )
            self._prev_sources[key] = new_source

    def merge_zone_temperature(
        self,
        zone_id: str,
        cloud_value: float | None,
        external_value: float | None = None,
        *,
        display_source: str = "auto",
        purpose: str = "display",
    ) -> tuple[float | None, str]:
        """Return the merged room temperature and its source, taking external over fresh HomeKit over cloud; `display_source` "cloud" applies only to purpose "display"."""
        if external_value is not None:
            self._log_source_transition(zone_id, "temp", "external", external_value)
            return external_value, "external"

        if purpose == "display" and display_source == "cloud":
            self._log_source_transition(zone_id, "temp", "cloud", cloud_value)
            return cloud_value, "cloud"

        local_val, is_fresh = self._get_fresh_local_value(zone_id, "get_temperature")
        if is_fresh and local_val is not None:
            self._log_source_transition(zone_id, "temp", "homekit", local_val)
            return local_val, "homekit"

        self._log_source_transition(zone_id, "temp", "cloud", cloud_value)
        return cloud_value, "cloud"

    def merge_zone_humidity(
        self,
        zone_id: str,
        cloud_value: float | None,
        external_value: float | None = None,
    ) -> tuple[float | None, str]:
        """Return the merged humidity and its source, taking external over cloud over HomeKit."""
        if external_value is not None:
            self._log_source_transition(zone_id, "humidity", "external", external_value)
            return external_value, "external"

        # Cloud beats HomeKit for humidity because the bridge caches it and can return a stale reading.
        if cloud_value is not None:
            self._log_source_transition(zone_id, "humidity", "cloud", cloud_value)
            return cloud_value, "cloud"

        local_val, is_fresh = self._get_fresh_local_value(zone_id, "get_humidity")
        if is_fresh and local_val is not None:
            self._log_source_transition(zone_id, "humidity", "homekit", local_val)
            return local_val, "homekit"

        self._log_source_transition(zone_id, "humidity", "cloud", None)
        return None, "cloud"

    def resolve_zone_target(
        self,
        zone_id: str,
        *,
        cloud_celsius: float | None,
        zone_power: str | None,
        lag_seconds: float,
        fetch_epoch: datetime | None,
        display_source: str = "auto",
    ) -> tuple[float | None, str]:
        """Return the target temperature to show and its source, from explicit inputs only."""
        # Write protection first: the bridge can still echo the pre-write target.
        if self.is_local_write_protected(zone_id):
            self._log_source_transition(zone_id, "target_temp", "local-write", cloud_celsius)
            return cloud_celsius, "local-write"

        if display_source == "cloud":
            self._log_source_transition(zone_id, "target_temp", "cloud", cloud_celsius)
            return cloud_celsius, "cloud"

        # No is_connected clause: a cached HomeKit change newer than the fetch still beats the cloud.
        if self._local_provider is not None and zone_power == "ON":
            value, changed_at, observed_at = self._local_provider.get_target_temperature(zone_id)
            if value is not None and homekit_change_is_newer_than_fetch(
                changed_at, observed_at, fetch_epoch, lag_seconds,
            ):
                detail = (
                    f"changed_at={changed_at} fetch_epoch={fetch_epoch}"
                    if self.last_source(zone_id, "target_temp") != "homekit" else ""
                )
                self._log_source_transition(zone_id, "target_temp", "homekit", value, detail)
                return value, "homekit"

        self._log_source_transition(zone_id, "target_temp", "cloud", cloud_celsius)
        return cloud_celsius, "cloud"

    def is_local_write_protected(self, zone_id: str) -> bool:
        """Return True while a local write within the protection window shields this zone from a stale HomeKit echo."""
        last_write = self._write_timestamps.get(zone_id)
        if last_write is None:
            return False
        age = dt_util.utcnow() - last_write
        if age >= WRITE_PROTECTION_WINDOW:
            return False
        _LOGGER.debug(
            "State Reconciler: zone %s write protection active "
            "(%.0fs remaining)",
            zone_id,
            (WRITE_PROTECTION_WINDOW - age).total_seconds(),
        )
        return True
