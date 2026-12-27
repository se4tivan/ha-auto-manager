"""Config flow for HA Auto Manager."""

from __future__ import annotations

from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_API_KEY,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    CONF_VERIFY_SSL,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MIN_SCAN_INTERVAL,
)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_URL, default="http://homeassistant.local:8650"): str,
        vol.Optional(CONF_API_KEY, default=""): str,
        vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
            int, vol.Range(min=MIN_SCAN_INTERVAL, max=86400)
        ),
        vol.Optional(CONF_VERIFY_SSL, default=True): bool,
    }
)

STEP_OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_API_KEY): str,
        vol.Optional(CONF_SCAN_INTERVAL): vol.All(int, vol.Range(min=MIN_SCAN_INTERVAL, max=86400)),
        vol.Optional(CONF_VERIFY_SSL): bool,
    }
)


async def _validate(hass, url: str, api_key: str, verify_ssl: bool) -> dict[str, Any]:
    session = async_get_clientsession(hass)
    headers = {"X-API-Key": api_key} if api_key else {}
    async with session.get(
        f"{url.rstrip('/')}/api/v1/health",
        headers=headers,
        ssl=None if verify_ssl else False,
    ) as response:
        if response.status == 401:
            raise ValueError("invalid_auth")
        if response.status >= 400:
            raise ValueError("cannot_connect")
        health = await response.json()
    if health.get("status") != "ok":
        raise ValueError("cannot_connect")
    return health


class AutoManagerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].rstrip("/")
            try:
                await _validate(
                    self.hass,
                    url,
                    user_input.get(CONF_API_KEY, ""),
                    bool(user_input.get(CONF_VERIFY_SSL, True)),
                )
            except ValueError as err:
                errors["base"] = str(err)
            except (aiohttp.ClientError, TimeoutError):
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(url)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=DEFAULT_NAME,
                    data={
                        CONF_URL: url,
                        CONF_API_KEY: user_input.get(CONF_API_KEY, ""),
                        CONF_SCAN_INTERVAL: user_input.get(
                            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                        ),
                        CONF_VERIFY_SSL: bool(user_input.get(CONF_VERIFY_SSL, True)),
                    },
                    options={
                        CONF_SCAN_INTERVAL: user_input.get(
                            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                        ),
                        CONF_VERIFY_SSL: bool(user_input.get(CONF_VERIFY_SSL, True)),
                    },
                )
        return self.async_show_form(step_id="user", data_schema=STEP_USER_SCHEMA, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return AutoManagerOptionsFlow(config_entry)


class AutoManagerOptionsFlow(OptionsFlow):
    """Change the API key and polling interval."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self.config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            merged = {**self.config_entry.data, **self.config_entry.options}
            api_key = user_input.get(CONF_API_KEY, merged.get(CONF_API_KEY, ""))
            verify_ssl = bool(user_input.get(CONF_VERIFY_SSL, merged.get(CONF_VERIFY_SSL, True)))
            try:
                await _validate(self.hass, merged[CONF_URL], api_key, verify_ssl)
            except ValueError as err:
                errors["base"] = str(err)
            except (aiohttp.ClientError, TimeoutError):
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"
            else:
                self.hass.config_entries.async_update_entry(
                    self.config_entry,
                    data={**self.config_entry.data, CONF_API_KEY: api_key},
                )
                return self.async_create_entry(title="", data=user_input)
        defaults = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema(
            {
                vol.Optional(CONF_API_KEY, default=defaults.get(CONF_API_KEY, "")): str,
                vol.Optional(
                    CONF_SCAN_INTERVAL,
                    default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(int, vol.Range(min=MIN_SCAN_INTERVAL, max=86400)),
                vol.Optional(CONF_VERIFY_SSL, default=defaults.get(CONF_VERIFY_SSL, True)): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
