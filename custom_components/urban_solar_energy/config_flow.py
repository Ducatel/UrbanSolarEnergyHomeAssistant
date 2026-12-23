"""Configuration flow for Urban Solar integration.

This module handles the user interface for configuring the Urban Solar integration,
including validation of credentials and PDL (Point of Delivery) during setup.
"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import UrbanSolarApiError, UrbanSolarAuthenticationError, UrbanSolarClient
from .const import (
    CONF_EMAIL,
    CONF_PASSWORD,
    CONF_PDL,
    CONF_SCAN_INTERVAL_HOURS,
    DEFAULT_SCAN_INTERVAL_HOURS,
    DOMAIN,
    MAX_SCAN_INTERVAL_HOURS,
    MIN_SCAN_INTERVAL_HOURS,
)

# Logger for configuration flow operations
_LOGGER = logging.getLogger(__name__)


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configuration flow handler for Urban Solar integration.
    
    This class manages the user interface for adding and configuring
    the Urban Solar integration in Home Assistant.
    
    Attributes:
        VERSION: Configuration flow version (increment when making breaking changes).
    """

    VERSION = 1  # Increment this if you make breaking changes to the config flow

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return the options flow for this integration."""
        return UrbanSolarOptionsFlow()

    def __init__(self) -> None:
        """Initialize the configuration flow."""
        # Entry being re-authenticated (set in async_step_reauth)
        self._reauth_entry: config_entries.ConfigEntry | None = None

    def _schema(self, defaults: dict[str, Any] | None = None) -> vol.Schema:
        """Create a configuration schema for the Urban Solar integration.
        
        Args:
            defaults: Optional dictionary of default values for the form fields.
            
        Returns:
            vol.Schema: A schema defining the configuration form fields.
        """
        defaults = defaults or {}
        return vol.Schema(
            {
                # Email field (required)
                vol.Required(CONF_EMAIL, default=defaults.get(CONF_EMAIL, "")): str,
                # Password field (required, masked input)
                vol.Required(CONF_PASSWORD, default=defaults.get(CONF_PASSWORD, "")): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
                # PDL (Point of Delivery) field (required)
                vol.Required(CONF_PDL, default=defaults.get(CONF_PDL, "")): str,
            }
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial configuration step (user form submission).
        
        This method is called when the user submits the configuration form.
        It validates the credentials and creates a new config entry if successful.
        
        Args:
            user_input: Dictionary containing user-submitted form data (email, password, PDL).
            
        Returns:
            ConfigFlowResult: Result of the configuration step (form or entry creation).
        """
        _LOGGER.debug("Starting async_step_user")
        errors: dict[str, str] = {}
        
        if user_input is not None:
            # Log the input (redact password for security)
            _LOGGER.debug("Validating user input: email=%s, pdl=%s", 
                          user_input.get(CONF_EMAIL, "REDACTED"), 
                          user_input.get(CONF_PDL, "REDACTED"))
            
            try:
                # Validate the credentials by making a test API call
                await self._async_validate_input(user_input)
                _LOGGER.debug("Input validation successful")
            except UrbanSolarAuthenticationError as e:
                _LOGGER.error("Authentication failed: %s", e)
                errors["base"] = "invalid_auth"  # Show "Invalid credentials" error in the form
            except UrbanSolarApiError as e:
                _LOGGER.error("API error during validation: %s", e)
                errors["base"] = "cannot_connect"  # Show "Cannot connect" error in the form
            except Exception as e:  # noqa: BLE001 -- last-resort fallback to show the "unknown" error
                _LOGGER.error("Unexpected error during validation: %s", e)
                errors["base"] = "unknown"  # Show generic error in the form
            else:
                # Set the unique ID to the PDL (to prevent duplicate entries for the same PDL)
                await self.async_set_unique_id(user_input[CONF_PDL])
                self._abort_if_unique_id_configured()  # Abort if this PDL is already configured
                
                _LOGGER.debug("Creating config entry for PDL: %s", user_input[CONF_PDL])
                # Create the config entry with the user's input data
                return self.async_create_entry(
                    title=f"Urban Solar ({user_input[CONF_PDL]})", 
                    data=user_input
                )

        _LOGGER.debug("Showing form with errors: %s", errors)
        # Show the configuration form (with errors if any)
        return self.async_show_form(
            step_id="user",
            data_schema=self._schema(user_input),
            errors=errors
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> config_entries.ConfigFlowResult:
        """Handle a re-authentication request for an existing entry.

        This step is started by Home Assistant when the coordinator raises
        ConfigEntryAuthFailed (e.g. the password was changed on the portal).

        Args:
            entry_data: Data of the config entry that needs re-authentication.

        Returns:
            ConfigFlowResult: Result pointing to the reauth_confirm step.
        """
        self._reauth_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Ask for the new password, validate it and update the entry.

        Args:
            user_input: Dictionary containing the new password submitted by the user.

        Returns:
            ConfigFlowResult: The reauth form (with errors if any), or an abort
            result updating and reloading the entry on success.
        """
        errors: dict[str, str] = {}

        if user_input is not None and self._reauth_entry is not None:
            new_data = {**self._reauth_entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]}
            try:
                await self._async_validate_input(new_data)
            except UrbanSolarAuthenticationError as e:
                _LOGGER.error("Re-authentication failed: %s", e)
                errors["base"] = "invalid_auth"
            except UrbanSolarApiError as e:
                _LOGGER.error("API error during re-authentication: %s", e)
                errors["base"] = "cannot_connect"
            except Exception as e:  # noqa: BLE001 -- last-resort fallback to show the "unknown" error
                _LOGGER.error("Unexpected error during re-authentication: %s", e)
                errors["base"] = "unknown"
            else:
                _LOGGER.debug(
                    "Re-authentication successful, updating entry %s",
                    self._reauth_entry.entry_id,
                )
                return self.async_update_reload_and_abort(
                    self._reauth_entry, data=new_data
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PASSWORD): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
            errors=errors,
        )

    async def _async_validate_input(self, data: dict[str, Any]) -> None:
        """Validate user input by testing the API connection.
        
        Args:
            data: Dictionary containing user input (email, password, PDL).
            
        Raises:
            UrbanSolarAuthenticationError: If credentials are invalid.
            UrbanSolarApiError: If there is an API error (e.g., network issue).
        """
        # The login relies on a session cookie, so use a dedicated session for
        # validation and detach it again afterwards (HA manages its own cleanup).
        session = async_create_clientsession(self.hass, auto_cleanup=False)
        try:
            client = UrbanSolarClient(
                session,
                data[CONF_EMAIL],
                data[CONF_PASSWORD],
                data[CONF_PDL],
            )
            # Fetch data to validate the credentials (will raise an exception if invalid)
            await client.async_fetch()
        finally:
            session.detach()


class UrbanSolarOptionsFlow(config_entries.OptionsFlow):
    """Options flow for the Urban Solar integration."""

    @callback
    def _schema(self) -> vol.Schema:
        """Build the options schema with the current scan interval."""
        current_interval = self.config_entry.options.get(
            CONF_SCAN_INTERVAL_HOURS, DEFAULT_SCAN_INTERVAL_HOURS
        )
        return vol.Schema(
            {
                vol.Optional(
                    CONF_SCAN_INTERVAL_HOURS,
                    default=current_interval,
                ): vol.All(
                    vol.Coerce(int),
                    vol.Range(
                        min=MIN_SCAN_INTERVAL_HOURS,
                        max=MAX_SCAN_INTERVAL_HOURS,
                    ),
                ),
            }
        )

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Manage the Urban Solar options."""
        if user_input is not None:
            options = dict(self.config_entry.options)
            options.update(user_input)
            return self.async_create_entry(title="", data=options)

        return self.async_show_form(
            step_id="init",
            data_schema=self._schema(),
            errors={},
        )
