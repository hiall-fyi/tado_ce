"""Tado CE custom exceptions for auth, sync, bridge and rate-limit failures."""

from __future__ import annotations

from homeassistant.exceptions import HomeAssistantError


class TadoAuthError(HomeAssistantError):
    """Raised when authentication fails, for example an invalid_grant or an expired refresh token."""


class TadoSyncError(HomeAssistantError):
    """Raised when sync fails due to a network or server error that is not auth related."""


class TadoBridgeApiError(HomeAssistantError):
    """Raised when a Bridge API call fails with a network, HTTP or parse error."""


class TadoBridgeUnreachableError(TadoBridgeApiError):
    """Raised when the Bridge API cannot be reached at all (transport error or timeout), as opposed to an answer that refused the call."""


class TadoRateLimitError(HomeAssistantError):
    """Raised when the Tado API returns HTTP 429 and retries are exhausted."""

    def __init__(self, *args: object, retry_after: int = 0) -> None:
        super().__init__(*args)
        self.retry_after = retry_after


class TadoBlockedError(HomeAssistantError):
    """Tado's CDN keeps answering 403 after the retries, so the credentials are not at fault."""
