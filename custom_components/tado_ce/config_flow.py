"""Config flow for Tado CE with device authorisation, manual token, reauth and reconfigure."""

from __future__ import annotations

import asyncio
from http import HTTPStatus
import logging
from typing import TYPE_CHECKING, Any

import aiohttp
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import probatio as vol

from .config_flow_options import TadoCEOptionsFlow
from .const import (
    API_ENDPOINT_ME,
    AUTH_ENDPOINT_DEVICE,
    AUTH_ENDPOINT_TOKEN,
    CLIENT_ID,
    DOMAIN,
    MAX_RETRY_ATTEMPTS,
    RETRY_BASE_DELAY,
)
from .exceptions import TadoRateLimitError
from .helpers import mask_home_id, retry_delay

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry, ConfigFlowResult

_LOGGER = logging.getLogger(__name__)

_MAY_STILL_RUN = (
    config_entries.ConfigEntryState.LOADED,
    config_entries.ConfigEntryState.UNLOAD_IN_PROGRESS,
    config_entries.ConfigEntryState.FAILED_UNLOAD,
)


class TadoCEConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Tado CE."""

    VERSION = 13
    MINOR_VERSION = 2

    def __init__(self) -> None:
        self._device_code: str | None = None
        self._user_code: str | None = None
        self._verify_url: str | None = None
        self._interval: int = 5
        self._expires_in: int = 300
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._homes: list[dict[str, Any]] = []
        self._check_count: int = 0
        self._wait_task: asyncio.Task[str] | None = None
        self._wait_outcome: str = "error"

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> TadoCEOptionsFlow:
        """Get the options flow for this handler."""
        return TadoCEOptionsFlow(config_entry)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle the initial step by showing the sign-in method menu."""
        return self.async_show_menu(
            step_id="user",
            menu_options=["device_auth", "manual_token"],
        )

    async def async_step_device_auth(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle device authorization flow (standard method)."""
        errors = {}

        if user_input is not None:
            try:
                await self._request_device_code()
                return await self.async_step_authorize()
            except Exception:
                # Broad on purpose: any failure of the sign-in request shows an error on the form and the user can retry.
                _LOGGER.warning(
                    "Config Flow: device-code request failed, the "
                    "user will see 'cannot_connect' and can retry",
                    exc_info=True,
                )
                errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="device_auth",
            data_schema=vol.Schema({}),
            errors=errors,
        )

    async def async_step_manual_token(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle manual token input (fallback when device auth is broken)."""
        errors = {}

        if user_input is not None:
            refresh_token = user_input.get("refresh_token", "").strip()
            if not refresh_token:
                errors["base"] = "invalid_token"
            else:
                session = async_get_clientsession(self.hass)
                try:
                    async with session.post(
                        AUTH_ENDPOINT_TOKEN,
                        data={
                            "client_id": CLIENT_ID,
                            "grant_type": "refresh_token",
                            "refresh_token": refresh_token,
                        },
                    ) as resp:
                        if resp.status == HTTPStatus.OK:
                            data = await resp.json()
                            self._access_token = data.get("access_token")
                            self._refresh_token = data.get("refresh_token", refresh_token)

                            if self._access_token:
                                await self._fetch_homes()
                                return await self.async_step_select_home()
                            errors["base"] = "invalid_token"
                        else:
                            _LOGGER.warning(
                                "Config Flow: manual-token refresh "
                                "failed. Tado returned HTTP %s, "
                                "user will see 'invalid_token'",
                                resp.status,
                            )
                            errors["base"] = "invalid_token"
                except TadoRateLimitError:
                    _LOGGER.warning(
                        "Config Flow: manual-token validation hit "
                        "Tado's rate limit, user will see "
                        "'rate_limited' and can retry",
                    )
                    errors["base"] = "rate_limited"
                except Exception:
                    # Broad on purpose: any failure of the token check shows an error on the form and the user can retry.
                    _LOGGER.warning(
                        "Config Flow: manual-token validation "
                        "failed unexpectedly, user will see "
                        "'cannot_connect' and can retry",
                        exc_info=True,
                    )
                    errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="manual_token",
            data_schema=vol.Schema(
                {
                    vol.Required("refresh_token"): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD),
                    ),
                },
            ),
            errors=errors,
            description_placeholders={
                "tado_web_app": "app.tado.com",
                "tado_web_app_url": "https://app.tado.com",
            },
        )

    async def _request_device_code(self) -> None:
        session = async_get_clientsession(self.hass)

        async with session.post(
            AUTH_ENDPOINT_DEVICE,
            data={
                "client_id": CLIENT_ID,
                "scope": "home.user offline_access",
            },
        ) as resp:
            if resp.status != HTTPStatus.OK:
                raise Exception(f"Failed to get device code: {resp.status}")

            data = await resp.json()
            self._device_code = data.get("device_code")
            self._access_token = None
            self._refresh_token = None
            self._homes = []
            self._check_count = 0
            self._user_code = data.get("user_code")
            self._verify_url = data.get("verification_uri_complete")
            # Tado sometimes returns the URL without the /authorize path, so the path is patched in to open the device page.
            if self._verify_url and "/device?" in self._verify_url and "/oauth2/" not in self._verify_url:
                self._verify_url = self._verify_url.replace(
                    "/device?",
                    "/device/authorize?",
                )
            self._interval = data.get("interval", 5)
            self._expires_in = data.get("expires_in", 300)

            if not self._device_code:
                raise Exception("No device code in response")

    async def async_step_authorize(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Wait on a progress screen until Tado confirms the new sign-in."""
        return await self._async_wait_step("authorize")

    async def _async_wait_for_grant(self) -> str:
        for _ in range(-(-self._expires_in // self._interval)):
            self._check_count += 1
            _LOGGER.debug("Config Flow: checking device-code authorisation status (attempt %s)", self._check_count)
            result = await self._check_authorization()
            if result != "pending":
                return result
            await asyncio.sleep(self._interval)
        return "expired"

    async def _async_wait_step(self, step_id: str) -> ConfigFlowResult:
        if self._wait_task is None:
            self._wait_task = self.hass.async_create_task(self._async_wait_for_grant(), "tado_ce device-code wait")
        if not self._wait_task.done():
            return self.async_show_progress(
                step_id=step_id,
                progress_action="wait_for_tado",
                description_placeholders={"url": self._verify_url},  # type: ignore[dict-item]
                progress_task=self._wait_task,
            )
        self._wait_outcome = self._wait_task.result()
        self._wait_task = None
        return self.async_show_progress_done(next_step_id="authorize_done")

    async def async_step_authorize_done(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Route the finished wait to the next step by its outcome."""
        if self._wait_outcome == "success":
            if self.source == config_entries.SOURCE_REAUTH:
                _LOGGER.debug("Config Flow: reauth authorisation succeeded")
                return await self._async_finish_reauth()
            if self.source == config_entries.SOURCE_RECONFIGURE:
                _LOGGER.debug("Config Flow: reconfigure authorisation succeeded")
                return await self.async_step_reconfigure_confirm()
            _LOGGER.debug("Config Flow: device-code authorisation succeeded")
            return await self.async_step_select_home()
        if self._wait_outcome == "expired":
            return self.async_abort(reason="timeout")
        reason = "rate_limited" if self._wait_outcome == "rate_limited" else "authorization_failed"
        return self.async_show_form(step_id="authorize_failed", data_schema=vol.Schema({}), errors={"base": reason})

    async def async_step_authorize_failed(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the failed sign-in and wait again on Submit."""
        if user_input is None:
            return self.async_show_form(step_id="authorize_failed", data_schema=vol.Schema({}))
        if self.source == config_entries.SOURCE_REAUTH:
            step_id = "reauth_authorize"
        elif self.source == config_entries.SOURCE_RECONFIGURE:
            step_id = "reconfigure_authorize"
        else:
            step_id = "authorize"
        if not (self._access_token and self._refresh_token):
            try:
                await self._request_device_code()
            except Exception:
                # Broad on purpose: any failure of the sign-in request shows an error form and the user can retry.
                _LOGGER.warning(
                    "Config Flow: device-code request failed, user will see 'cannot_connect' and can retry",
                    exc_info=True,
                )
                return self.async_show_form(
                    step_id="authorize_failed",
                    data_schema=vol.Schema({}),
                    errors={"base": "cannot_connect"},
                )
        return await self._async_wait_step(step_id)

    async def _check_authorization(self) -> str:
        session = async_get_clientsession(self.hass)

        try:
            if self._access_token and self._refresh_token and not self._homes:
                await self._fetch_homes()
                return "success"

            async with session.post(
                AUTH_ENDPOINT_TOKEN,
                data={
                    "client_id": CLIENT_ID,
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                    "device_code": self._device_code,
                },
            ) as resp:
                _LOGGER.debug(
                    "Config Flow: device-code poll returned HTTP %s",
                    resp.status,
                )

                if resp.status == HTTPStatus.OK:
                    data = await resp.json()
                    self._access_token = data.get("access_token")
                    self._refresh_token = data.get("refresh_token")

                    if self._access_token and self._refresh_token:
                        await self._fetch_homes()
                        return "success"
                    return "error"

                if resp.status == HTTPStatus.BAD_REQUEST:
                    data = await resp.json()
                    error = data.get("error", "")
                    _LOGGER.debug(
                        "Config Flow: device-code poll BAD_REQUEST "
                        "error code %r",
                        error,
                    )

                    if error == "authorization_pending":
                        return "pending"
                    if error == "slow_down":
                        # RFC 8628 section 3.5 asks for a back off, so Tado does not escalate to a hard rate limit.
                        await asyncio.sleep(5)
                        return "pending"
                    if error == "expired_token":
                        return "expired"
                    _LOGGER.warning(
                        "Config Flow: device-code authorisation "
                        "rejected by Tado (%s), user will see "
                        "'authorization_failed' and can retry",
                        error,
                    )
                    return "error"
                return "error"

        except TadoRateLimitError:
            _LOGGER.warning(
                "Config Flow: device-code poll hit Tado's rate "
                "limit, user will see 'rate_limited'",
            )
            return "rate_limited"

        except Exception:
            # Broad on purpose: any failure of one poll is reported to the form as an authorization failure.
            _LOGGER.warning(
                "Config Flow: device-code poll failed unexpectedly "
                ", user will see 'authorization_failed'",
                exc_info=True,
            )
            return "error"

    async def _fetch_homes(self) -> None:
        session = async_get_clientsession(self.hass)

        for attempt in range(1, MAX_RETRY_ATTEMPTS + 1):
            try:
                async with session.get(
                    API_ENDPOINT_ME,
                    headers={"Authorization": f"Bearer {self._access_token}"},
                ) as resp:
                    if resp.status == HTTPStatus.OK:
                        data = await resp.json()
                        self._homes = data.get("homes", [])
                        return

                    if resp.status == HTTPStatus.TOO_MANY_REQUESTS or 500 <= resp.status < 600:
                        if attempt < MAX_RETRY_ATTEMPTS:
                            delay = retry_delay(attempt, RETRY_BASE_DELAY)
                            _LOGGER.debug(
                                "Config Flow: fetch_homes HTTP %s "
                                "(attempt %s/%s), retrying in %.1fs",
                                resp.status,
                                attempt,
                                MAX_RETRY_ATTEMPTS,
                                delay,
                            )
                            await asyncio.sleep(delay)
                            continue

                        if resp.status == HTTPStatus.TOO_MANY_REQUESTS:
                            raise TadoRateLimitError(
                                f"Tado API rate limited after {MAX_RETRY_ATTEMPTS} attempts"
                            )
                        raise Exception(f"Failed to fetch homes: {resp.status}")

                    raise Exception(f"Failed to fetch homes: {resp.status}")

            except TadoRateLimitError:
                raise
            except (TimeoutError, aiohttp.ClientConnectionError) as err:
                if attempt < MAX_RETRY_ATTEMPTS:
                    delay = retry_delay(attempt, RETRY_BASE_DELAY)
                    _LOGGER.debug(
                        "Config Flow: fetch_homes network error "
                        "(attempt %s/%s, %s), retrying in %.1fs",
                        attempt,
                        MAX_RETRY_ATTEMPTS,
                        err,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise

    async def async_step_select_home(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle home selection."""
        if not self._homes:
            return self.async_abort(reason="no_homes")

        if len(self._homes) == 1:
            home = self._homes[0]
            return await self._create_entry(home["id"], home.get("name", "Tado Home"))

        if user_input is not None:
            home_id = user_input["home"]
            home_name = next(
                (h.get("name", "Tado Home") for h in self._homes if str(h["id"]) == home_id),
                "Tado Home",
            )
            return await self._create_entry(home_id, home_name)

        home_options = {str(home["id"]): home.get("name", f"Home {home['id']}") for home in self._homes}

        return self.async_show_form(
            step_id="select_home",
            data_schema=vol.Schema(
                {
                    vol.Required("home"): vol.In(home_options),
                },
            ),
        )

    async def _create_entry(self, home_id: str, home_name: str) -> ConfigFlowResult:
        await self.async_set_unique_id(f"tado_ce_{home_id}")
        self._abort_if_unique_id_configured()

        # home_name is user-set in the Tado app so it is logged as it is, home_id goes through mask_home_id.
        _LOGGER.info(
            "Config Flow: saved credentials for home %s (id %s)",
            home_name, mask_home_id(home_id),
        )

        return self.async_create_entry(
            title=f"Tado CE ({home_name})",
            data={
                "home_id": str(home_id),
                "refresh_token": self._refresh_token,
            },
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Handle HA-triggered reauthentication (ConfigEntryAuthFailed)."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show reauth confirmation and start device authorization."""
        errors = {}

        if user_input is not None:
            try:
                await self._request_device_code()
                return await self.async_step_reauth_authorize()
            except Exception:
                # Broad on purpose: any failure of the sign-in request shows an error on the form and the user can retry.
                _LOGGER.warning(
                    "Config Flow: reauth device-code request "
                    "failed, user will see 'cannot_connect' and "
                    "can retry",
                    exc_info=True,
                )
                errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({}),
            errors=errors,
        )

    async def async_step_reauth_authorize(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Wait on a progress screen until Tado confirms the sign-in again."""
        return await self._async_wait_step("reauth_authorize")

    async def _async_finish_reauth(self) -> ConfigFlowResult:
        reauth_entry = self._get_reauth_entry()
        home_id = reauth_entry.data.get("home_id")

        if home_id and self._homes and not any(str(h["id"]) == str(home_id) for h in self._homes):
            _LOGGER.warning(
                "Config Flow: reauth aborted, the new login does not include home id %s",
                mask_home_id(home_id),
            )
            return self.async_abort(reason="wrong_home")

        _LOGGER.info(
            "Config Flow: reauth complete, refreshed credentials "
            "for home id %s",
            mask_home_id(home_id),
        )

        from .repair_helpers import async_dismiss_auth_issue, repair_home_id

        async_dismiss_auth_issue(self.hass, repair_home_id(home_id))

        new_data = {**reauth_entry.data, "refresh_token": self._refresh_token}
        self.hass.config_entries.async_update_entry(reauth_entry, data=new_data)

        await self.hass.config_entries.async_reload(reauth_entry.entry_id)
        return self.async_abort(reason="reauth_successful")

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle reconfiguration - allows re-authentication."""
        errors = {}

        if user_input is not None:
            try:
                await self._request_device_code()
                return await self.async_step_reconfigure_authorize()
            except Exception:
                # Broad on purpose: any failure of the sign-in request shows an error on the form and the user can retry.
                _LOGGER.warning(
                    "Config Flow: reconfigure device-code request "
                    "failed, user will see 'cannot_connect' and "
                    "can retry",
                    exc_info=True,
                )
                errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({}),
            errors=errors,
        )

    async def async_step_reconfigure_authorize(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Wait on a progress screen until Tado confirms the new sign-in for Reconfigure."""
        return await self._async_wait_step("reconfigure_authorize")

    async def async_step_reconfigure_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Save new credentials and finish reconfigure."""
        reconfigure_entry = self._get_reconfigure_entry()
        home_id = reconfigure_entry.data.get("home_id")

        if self._homes:
            home_exists = any(str(h["id"]) == str(home_id) for h in self._homes)
            if not home_exists:
                return await self.async_step_reconfigure_select_home()

        _LOGGER.info(
            "Config Flow: reconfigure complete, refreshed "
            "credentials for home id %s",
            mask_home_id(home_id),
        )

        from .repair_helpers import async_dismiss_auth_issue, repair_home_id

        async_dismiss_auth_issue(self.hass, repair_home_id(home_id))

        new_data = {**reconfigure_entry.data, "refresh_token": self._refresh_token}
        self.hass.config_entries.async_update_entry(reconfigure_entry, data=new_data)

        # The update listener skips a reload when options are unchanged, so reload here to clear a latched auth failure.
        await self.hass.config_entries.async_reload(reconfigure_entry.entry_id)
        return self.async_abort(reason="reconfigure_successful")

    async def async_step_reconfigure_select_home(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle home selection during reconfigure (if original home no longer exists)."""
        if not self._homes:
            return self.async_abort(reason="no_homes")

        if user_input is not None:
            home_id = str(user_input["home"])
            unique_id = f"tado_ce_{home_id}"
            reconfigure_entry = self._get_reconfigure_entry()
            for other in self.hass.config_entries.async_entries(DOMAIN):
                if other.entry_id != reconfigure_entry.entry_id and (
                    other.unique_id == unique_id or str(other.data.get("home_id")) == home_id
                ):
                    return self.async_abort(reason="already_configured")

            _LOGGER.info(
                "Config Flow: reconfigure complete, switched to "
                "new home id %s",
                mask_home_id(home_id),
            )

            from .repair_helpers import async_dismiss_home_issues

            # The old home's repairs would otherwise stay once the entry points at the new home.
            async_dismiss_home_issues(self.hass, reconfigure_entry.data.get("home_id"))
            old_home_id = reconfigure_entry.data.get("home_id")
            if old_home_id and str(old_home_id) != home_id:
                from .entity_cleanup import remove_home_registry_rows

                remove_home_registry_rows(self.hass, reconfigure_entry, str(old_home_id))
            new_data = {**reconfigure_entry.data, "home_id": home_id, "refresh_token": self._refresh_token}
            self.hass.config_entries.async_update_entry(reconfigure_entry, data=new_data, unique_id=unique_id)

            reloaded = await self.hass.config_entries.async_reload(reconfigure_entry.entry_id)
            if (
                old_home_id
                and str(old_home_id) != home_id
                and not reloaded
                and reconfigure_entry.state in _MAY_STILL_RUN
            ):
                # An entry that may still run saves the old home's files again, so deleting them now would only be undone.
                _LOGGER.warning("Config Flow: the reload did not complete, the old home's stored data is kept")
            elif old_home_id and str(old_home_id) != home_id:
                others = [other for other in self.hass.config_entries.async_entries(DOMAIN) if other.entry_id != reconfigure_entry.entry_id]
                if not any(str(other.data.get("home_id") or "default") == str(old_home_id) for other in others):
                    from . import async_remove_home_files

                    try:
                        await async_remove_home_files(self.hass, str(old_home_id), others_exist=bool(others))
                    except OSError as err:
                        # The new home is already saved and reloaded, so a leftover file is only disk.
                        _LOGGER.warning("Config Flow: could not delete all stored data of the old home (%s)", type(err).__name__)
            return self.async_abort(reason="reconfigure_successful")

        home_options = {str(home["id"]): home.get("name", f"Home {home['id']}") for home in self._homes}

        return self.async_show_form(
            step_id="reconfigure_select_home",
            data_schema=vol.Schema(
                {
                    vol.Required("home"): vol.In(home_options),
                },
            ),
        )

