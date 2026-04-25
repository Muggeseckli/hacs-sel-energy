from __future__ import annotations

import aiohttp
import voluptuous as vol

from homeassistant import config_entries

from .const import API_BASE, CONF_ACCESS_TOKEN, CONF_COMMUNITY_ID, CONF_EMAIL, CONF_PASSWORD, CONF_REFRESH_TOKEN, DOMAIN

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_PASSWORD): str,
        vol.Required(CONF_COMMUNITY_ID): int,
    }
)


async def _do_login(email: str, password: str) -> dict:
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{API_BASE}/auth/login/",
            json={"email": email, "password": password},
        ) as resp:
            if resp.status == 401:
                raise ValueError("invalid_auth")
            if resp.status != 200:
                raise ValueError("cannot_connect")
            return await resp.json()


class SELEnergyConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            try:
                login_data = await _do_login(
                    user_input[CONF_EMAIL],
                    user_input[CONF_PASSWORD],
                )
            except ValueError as e:
                errors["base"] = str(e)
            except Exception:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(user_input[CONF_EMAIL])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"SEL ({login_data.get('username', user_input[CONF_EMAIL])})",
                    data={
                        CONF_EMAIL: user_input[CONF_EMAIL],
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                        CONF_COMMUNITY_ID: user_input[CONF_COMMUNITY_ID],
                        CONF_ACCESS_TOKEN: login_data["access"],
                        CONF_REFRESH_TOKEN: login_data["refresh"],
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_SCHEMA,
            errors=errors,
        )
