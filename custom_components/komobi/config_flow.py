from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries

from .const import CLIENT_ID, CONF_EMAIL, CONF_PASSWORD, DOMAIN, POOL_ID, REGION


class KomobiConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict | None = None):
        errors: dict[str, str] = {}

        if user_input is not None:
            email = user_input[CONF_EMAIL]
            password = user_input[CONF_PASSWORD]

            try:
                await self.hass.async_add_executor_job(
                    self._test_auth, email, password
                )
            except Exception:
                errors["base"] = "auth_failed"
            else:
                await self.async_set_unique_id(email.lower())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=email,
                    data={CONF_EMAIL: email, CONF_PASSWORD: password},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_EMAIL): str,
                vol.Required(CONF_PASSWORD): str,
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )

    @staticmethod
    def _test_auth(email: str, password: str) -> None:
        from pycognito import Cognito

        user = Cognito(
            user_pool_id=POOL_ID,
            client_id=CLIENT_ID,
            user_pool_region=REGION,
            username=email,
        )
        user.authenticate(password=password)
