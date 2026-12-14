"""Unit tests for the Urban Solar configuration flow."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.urban_solar_energy.api import (
    UrbanSolarApiError,
    UrbanSolarAuthenticationError,
)
from custom_components.urban_solar_energy.config_flow import ConfigFlow
from custom_components.urban_solar_energy.const import (
    CONF_EMAIL,
    CONF_PASSWORD,
    CONF_PDL,
)

MODULE = "custom_components.urban_solar_energy.config_flow"

def _mock_session():
    """Create a mock aiohttp session with a detach method (HA manages cleanup)."""
    session = MagicMock()
    session.detach = MagicMock()
    return session


USER_INPUT = {
    CONF_EMAIL: "test@example.com",
    CONF_PASSWORD: "test_password",
    CONF_PDL: "1234567890",
}


@pytest.fixture
def mock_hass():
    """Create a mock Home Assistant instance."""
    hass = MagicMock(spec=HomeAssistant)
    hass.config_entries = MagicMock()
    return hass


@pytest.fixture
def flow(mock_hass):
    """Create a config flow instance wired to the mock hass."""
    flow = ConfigFlow()
    flow.hass = mock_hass
    return flow


def _mock_client_class(validation_error: Exception | None = None) -> MagicMock:
    """Create a patched UrbanSolarClient class."""
    client_instance = MagicMock()
    client_instance.async_fetch = AsyncMock()
    if validation_error is not None:
        client_instance.async_fetch.side_effect = validation_error
    client_class = MagicMock(return_value=client_instance)
    return client_class


class TestUserFlow:
    """Tests for the initial user configuration step."""

    async def test_user_flow_creates_entry(self, mock_hass, flow):
        """Test that valid input creates a config entry."""
        flow.async_set_unique_id = AsyncMock()
        flow._abort_if_unique_id_configured = MagicMock()
        client_class = _mock_client_class()

        with (
            patch(
                f"{MODULE}.async_create_clientsession", return_value=_mock_session()
            ) as mock_create_session,
            patch(f"{MODULE}.UrbanSolarClient", client_class),
        ):
            result = await flow.async_step_user(USER_INPUT)

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["title"] == f"Urban Solar ({USER_INPUT[CONF_PDL]})"
        assert result["data"] == USER_INPUT

        # A dedicated temporary session must be created and detached again
        mock_create_session.assert_called_once_with(mock_hass, auto_cleanup=False)
        client_class.return_value.async_fetch.assert_awaited_once()
        mock_create_session.return_value.detach.assert_called_once()

    async def test_user_flow_invalid_auth_shows_form(self, mock_hass, flow):
        """Test that invalid credentials redisplays the form with an error."""
        client_class = _mock_client_class(UrbanSolarAuthenticationError("bad"))

        with (
            patch(
                f"{MODULE}.async_create_clientsession", return_value=_mock_session()
            ),
            patch(f"{MODULE}.UrbanSolarClient", client_class),
        ):
            result = await flow.async_step_user(USER_INPUT)

        assert result["type"] == FlowResultType.FORM
        assert result["errors"] == {"base": "invalid_auth"}

    async def test_user_flow_api_error_shows_form(self, mock_hass, flow):
        """Test that an API error redisplays the form with an error."""
        client_class = _mock_client_class(UrbanSolarApiError("down"))

        with (
            patch(
                f"{MODULE}.async_create_clientsession", return_value=_mock_session()
            ),
            patch(f"{MODULE}.UrbanSolarClient", client_class),
        ):
            result = await flow.async_step_user(USER_INPUT)

        assert result["type"] == FlowResultType.FORM
        assert result["errors"] == {"base": "cannot_connect"}

    async def test_user_flow_detaches_session_on_error(self, mock_hass, flow):
        """Test that the temporary session is detached even when validation fails."""
        client_class = _mock_client_class(UrbanSolarAuthenticationError("bad"))

        with (
            patch(
                f"{MODULE}.async_create_clientsession", return_value=_mock_session()
            ) as mock_create_session,
            patch(f"{MODULE}.UrbanSolarClient", client_class),
        ):
            await flow.async_step_user(USER_INPUT)

        mock_create_session.return_value.detach.assert_called_once()


class TestReauthFlow:
    """Tests for the re-authentication flow."""

    def _make_reauth_entry(self):
        entry = MagicMock(spec=config_entries.ConfigEntry)
        entry.entry_id = "test_entry_id"
        entry.data = dict(USER_INPUT)
        return entry

    def _start_reauth(self, mock_hass, flow):
        entry = self._make_reauth_entry()
        mock_hass.config_entries.async_get_entry = MagicMock(return_value=entry)
        flow.context = {"entry_id": entry.entry_id, "source": "reauth"}
        return entry

    async def test_reauth_shows_password_form(self, mock_hass, flow):
        """Test that async_step_reauth shows the reauth_confirm step."""
        self._start_reauth(mock_hass, flow)

        entry = self._start_reauth(mock_hass, flow)

        result = await flow.async_step_reauth(entry.data)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "reauth_confirm"

    async def test_reauth_success_updates_entry(self, mock_hass, flow):
        """Test that a valid new password updates and reloads the entry."""
        entry = self._start_reauth(mock_hass, flow)
        # async_update_reload_and_abort is a regular callback, not a coroutine:
        # it must be mocked with MagicMock and called (not awaited).
        update_reload_abort = MagicMock(
            return_value=config_entries.ConfigFlowResult(
                type=FlowResultType.ABORT,
                flow_id="test",
                handler="urban_solar_energy",
                reason="reauth_successful",
            )
        )
        flow.async_update_reload_and_abort = update_reload_abort
        client_class = _mock_client_class()

        with (
            patch(
                f"{MODULE}.async_create_clientsession", return_value=_mock_session()
            ) as mock_create_session,
            patch(f"{MODULE}.UrbanSolarClient", client_class),
        ):
            result = await flow.async_step_reauth(entry.data)
            result = await flow.async_step_reauth_confirm({CONF_PASSWORD: "new_pass"})

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "reauth_successful"
        update_reload_abort.assert_called_once_with(
            entry, data={**entry.data, CONF_PASSWORD: "new_pass"}
        )
        # The temporary session must be detached after validation
        mock_create_session.return_value.detach.assert_called_once()

    async def test_reauth_invalid_auth_shows_form(self, mock_hass, flow):
        """Test that an invalid new password redisplays the form with an error."""
        entry = self._start_reauth(mock_hass, flow)
        client_class = _mock_client_class(UrbanSolarAuthenticationError("bad"))

        with (
            patch(
                f"{MODULE}.async_create_clientsession", return_value=_mock_session()
            ),
            patch(f"{MODULE}.UrbanSolarClient", client_class),
        ):
            await flow.async_step_reauth(entry.data)
            result = await flow.async_step_reauth_confirm({CONF_PASSWORD: "wrong"})

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "reauth_confirm"
        assert result["errors"] == {"base": "invalid_auth"}

    async def test_reauth_api_error_shows_form(self, mock_hass, flow):
        """Test that an API error during re-auth redisplays the form."""
        entry = self._start_reauth(mock_hass, flow)
        client_class = _mock_client_class(UrbanSolarApiError("down"))

        with (
            patch(
                f"{MODULE}.async_create_clientsession", return_value=_mock_session()
            ),
            patch(f"{MODULE}.UrbanSolarClient", client_class),
        ):
            await flow.async_step_reauth(entry.data)
            result = await flow.async_step_reauth_confirm({CONF_PASSWORD: "new_pass"})

        assert result["type"] == FlowResultType.FORM
        assert result["errors"] == {"base": "cannot_connect"}
