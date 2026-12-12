"""Tado CE API auth mixin: OAuth refresh-token flow with idempotent retry."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from http import HTTPStatus
import logging
from typing import TYPE_CHECKING, Any, Protocol

import aiohttp
from homeassistant.util import dt as dt_util

from .cloud_health import BACKOFF_CAP_SECONDS, CloudEvent
from .const import CLIENT_ID, MAX_RETRY_ATTEMPTS, TADO_AUTH_URL
from .exceptions import TadoAuthError, TadoBlockedError, TadoRateLimitError
from .helpers import retry_delay

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .cloud_health import CloudHealth
    from .data_loader import DataLoader

_LOGGER = logging.getLogger(__name__)

_TOKEN_REFRESH_TIMEOUT = aiohttp.ClientTimeout(total=15)


def _retry_after_seconds(header: str | None) -> int:
    try:
        seconds = int(float(header)) if header else 0
    except (ValueError, TypeError, OverflowError):
        return 0
    return min(max(seconds, 0), BACKOFF_CAP_SECONDS)


class _AuthHost(Protocol):
    _session: aiohttp.ClientSession
    _hass: HomeAssistant | None
    _access_token: str | None
    _token_expiry: datetime | None
    _refresh_lock: asyncio.Lock
    _home_id: str | None
    _injected_refresh_token: str | None
    _data_loader: DataLoader | None
    _config_entry: ConfigEntry | None
    _last_noted_event: CloudEvent | None
    _refresh_failure_streak: int
    _rotation_logged: bool

    @property
    def _cloud_health(self) -> CloudHealth | None: ...

    TOKEN_CACHE_DURATION: int

    async def _load_config(self) -> dict[str, Any]: ...
    async def _save_config(self, config: dict[str, Any]) -> None: ...
    async def _refresh_token(self) -> str | None: ...
    def _log_refresh_failure(self, msg: str, *args: object, exc_info: bool = False) -> None: ...


class TadoAuthMixin:
    """OAuth refresh-token plumbing for `TadoApiClient`, with the config entry as the source of the refresh token."""

    _token_expiry: datetime | None

    TOKEN_CACHE_DURATION = 300

    _last_noted_event: CloudEvent | None = None

    _refresh_failure_streak: int = 0

    _rotation_logged: bool = False

    @property
    def has_valid_credentials(self: _AuthHost) -> bool:
        """Return True when either a refresh token or a cached access token is on hand."""
        return bool(self._injected_refresh_token or self._access_token)

    def note_cloud(
        self: _AuthHost,
        event: CloudEvent,
        *,
        retry_after: float = 0.0,
        exhausted: bool = False,
        reset_cap_seconds: float | None = None,
    ) -> None:
        """Record a classified cloud outcome on the shared CloudHealth."""
        self._last_noted_event = event
        health = getattr(self, "_cloud_health", None)
        if health is not None:
            health.record(event, retry_after=retry_after, exhausted=exhausted, reset_cap_seconds=reset_cap_seconds)

    async def _load_config(self: _AuthHost) -> dict[str, Any]:
        return {
            "home_id": self._home_id,
            "refresh_token": self._injected_refresh_token,
        }

    async def _save_config(self: _AuthHost, config: dict[str, Any]) -> None:
        if self._hass and self._config_entry:
            new_data = {**self._config_entry.data, **config}
            self._hass.config_entries.async_update_entry(
                self._config_entry, data=new_data,
            )

        if self._data_loader is not None:
            # Memory only: the rotated token must not also be written to the Store.
            self._data_loader.update_cache("config", config)

    async def get_access_token(self: _AuthHost) -> str | None:
        """Return a valid access token, refreshing under lock when expired."""
        async with self._refresh_lock:
            if self._access_token and self._token_expiry:
                if dt_util.utcnow() < (self._token_expiry - timedelta(seconds=10)):
                    return self._access_token

            return await self._refresh_token()

    def _log_refresh_failure(self: _AuthHost, msg: str, *args: object, exc_info: bool = False) -> None:
        first = self._refresh_failure_streak == 0
        self._refresh_failure_streak += 1
        if first:
            _LOGGER.warning(msg, *args, exc_info=exc_info)
        else:
            _LOGGER.debug(msg, *args, exc_info=exc_info)

    async def _handle_successful_token_response(
        self: _AuthHost, data: dict[str, Any], config: dict[str, Any], refresh_token: str,
    ) -> str | None:
        self._access_token = data.get("access_token")
        new_refresh_token = data.get("refresh_token")

        if not self._access_token:
            self._log_refresh_failure(
                "Auth: token refresh response had no access_token field, "
                "next API call will trigger another refresh attempt",
            )
            return None

        if self._refresh_failure_streak:
            _LOGGER.info(
                "Auth: Tado token refresh works again after %d failed attempts",
                self._refresh_failure_streak,
            )
            self._refresh_failure_streak = 0

        if new_refresh_token and new_refresh_token != refresh_token:
            config["refresh_token"] = new_refresh_token
            self._injected_refresh_token = new_refresh_token
            await self._save_config(config)
            if not self._rotation_logged:
                self._rotation_logged = True
                _LOGGER.info(
                    "Auth: Tado rotated the refresh token and it was saved to the config entry, "
                    "later rotations are logged at DEBUG",
                )
            else:
                _LOGGER.debug(
                    "Auth: refresh token rotated by Tado, new token saved "
                    "to ConfigEntry",
                )

        expires_in_raw = data.get("expires_in")
        try:
            expires_in = int(expires_in_raw) if expires_in_raw is not None else self.TOKEN_CACHE_DURATION
        except (ValueError, TypeError):
            expires_in = self.TOKEN_CACHE_DURATION
        if expires_in < 60:
            expires_in = self.TOKEN_CACHE_DURATION

        self._token_expiry = dt_util.utcnow() + timedelta(seconds=expires_in)
        _LOGGER.debug(
            "Auth: access token refreshed, valid for %ds",
            expires_in,
        )
        return self._access_token

    async def _attempt_token_refresh(
        self: _AuthHost,
        config: dict[str, Any],
        refresh_token: str,
        attempt: int,
    ) -> str | CloudEvent | None:
        async with self._session.post(
            f"{TADO_AUTH_URL}/token",
            data={
                "client_id": CLIENT_ID,
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
            timeout=_TOKEN_REFRESH_TIMEOUT,
        ) as resp:
            if resp.status == HTTPStatus.OK:
                data = await resp.json()
                return await self._handle_successful_token_response(data, config, refresh_token)  # type: ignore[attr-defined, no-any-return]

            error_text = await resp.text()

            if resp.status == HTTPStatus.TOO_MANY_REQUESTS:
                retry_after = _retry_after_seconds(resp.headers.get("Retry-After"))
                _LOGGER.warning(
                    "Auth: token endpoint rate limited (HTTP 429), backing off for at least %ss",
                    max(retry_after, 60),
                )
                self.note_cloud(CloudEvent.TOKEN_429, retry_after=retry_after)  # type: ignore[attr-defined]
                raise TadoRateLimitError("Token endpoint rate limited (429)", retry_after=retry_after)

            if resp.status == HTTPStatus.FORBIDDEN:
                if attempt < MAX_RETRY_ATTEMPTS:
                    _LOGGER.debug(
                        "Auth: refresh got HTTP 403 (likely CDN/WAF), "
                        "retry %s/%s",
                        attempt, MAX_RETRY_ATTEMPTS,
                    )
                    return None
                _LOGGER.warning(
                    "Auth: refresh kept returning HTTP 403 after %s "
                    "attempts. Tado is refusing this connection (not a "
                    "login problem), will retry on the next poll",
                    MAX_RETRY_ATTEMPTS,
                )
                self.note_cloud(CloudEvent.TOKEN_403_PERSISTENT)  # type: ignore[attr-defined]
                raise TadoBlockedError(f"Token refresh failed after {MAX_RETRY_ATTEMPTS} attempts (403)")

            # WHY: a CDN or proxy error body that mentions invalid_grant is an outage, not a rejected credential.
            if resp.status >= HTTPStatus.INTERNAL_SERVER_ERROR:
                self._log_refresh_failure(
                    "Auth: refresh failed with HTTP %s: %s",
                    resp.status, error_text[:200],
                )
                return CloudEvent.TOKEN_5XX_EXHAUSTED

            if resp.status == HTTPStatus.UNAUTHORIZED or (resp.status < 500 and "invalid_grant" in error_text):
                _LOGGER.warning(
                    "Auth: refresh token rejected by Tado (HTTP %s). "
                    "HA will request re-authentication",
                    resp.status,
                )
                # The refresh token is not cleared here, so a transient 401 cannot invalidate a working token.
                self.note_cloud(CloudEvent.TOKEN_INVALID_GRANT)  # type: ignore[attr-defined]
                raise TadoAuthError("Refresh token invalid (auth failure)")

            if 400 <= resp.status < 500:
                _LOGGER.warning(
                    "Auth: refresh request rejected (HTTP %s): %s",
                    resp.status, error_text[:200],
                )
                # Any other 4xx means the request itself is wrong, so retrying cannot help.
                self.note_cloud(CloudEvent.TOKEN_OTHER_4XX)  # type: ignore[attr-defined]
                raise TadoAuthError(
                    f"Token refresh rejected (HTTP {resp.status}): {error_text[:80]}",
                )
            self._log_refresh_failure(
                "Auth: refresh failed with HTTP %s: %s",
                resp.status, error_text[:200],
            )
            return None

    async def _refresh_token(self: _AuthHost) -> str | None:
        config = await self._load_config()
        refresh_token = config.get("refresh_token")

        if not refresh_token:
            _LOGGER.warning(
                "Auth: no refresh token available, re-authenticate the "
                "Tado integration in Settings → Devices & Services",
            )
            return None

        _LOGGER.debug("Auth: refreshing access token")

        last_event: CloudEvent | None = None
        for attempt in range(1, MAX_RETRY_ATTEMPTS + 1):
            last_event = None
            try:
                result = await self._attempt_token_refresh(config, refresh_token, attempt)  # type: ignore[attr-defined]
                if isinstance(result, CloudEvent):
                    last_event = result
                elif result is not None:
                    return result  # type: ignore[no-any-return]
            except (TadoAuthError, TadoRateLimitError, TadoBlockedError):
                raise
            except aiohttp.ClientError:
                if attempt >= MAX_RETRY_ATTEMPTS:
                    self._log_refresh_failure(
                        "Auth: network error during token refresh, "
                        "exhausted %s retries, will retry on next poll",
                        MAX_RETRY_ATTEMPTS,
                        exc_info=True,
                    )
                    self.note_cloud(CloudEvent.TOKEN_NETWORK_EXHAUSTED)  # type: ignore[attr-defined]
                    return None
            except TimeoutError:
                # The token timeout is not retried, so the one attempt is the exhaustion.
                self._log_refresh_failure(
                    "Auth: token refresh timed out, will retry on next poll",
                    exc_info=True,
                )
                self.note_cloud(CloudEvent.TOKEN_TIMEOUT)  # type: ignore[attr-defined]
                return None
            except Exception:
                # Broad on purpose: any failure of one refresh attempt is logged and the next poll retries it.
                self._log_refresh_failure(
                    "Auth: unexpected error during token refresh, "
                    "will retry on next poll",
                    exc_info=True,
                )
                return None

            delay = retry_delay(attempt)
            _LOGGER.debug(
                "Auth: refresh attempt %s/%s failed, retrying in %.1fs",
                attempt, MAX_RETRY_ATTEMPTS, delay,
            )
            await asyncio.sleep(delay)

        if last_event is not None:
            self.note_cloud(last_event)  # type: ignore[attr-defined]
        return None
