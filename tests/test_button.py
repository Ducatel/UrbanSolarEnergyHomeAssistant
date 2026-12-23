"""Tests for the Urban Solar refresh button."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.config_entries import ConfigEntry

from custom_components.urban_solar_energy.button import UrbanSolarRefreshButton
from custom_components.urban_solar_energy.const import CONF_PDL, DOMAIN
from custom_components.urban_solar_energy.coordinator import (
    UrbanSolarDataUpdateCoordinator,
)


@pytest.mark.asyncio
async def test_refresh_button_requests_coordinator_refresh():
    """Pressing the button must request a coordinator refresh."""
    coordinator = MagicMock(spec=UrbanSolarDataUpdateCoordinator)
    coordinator.async_request_refresh = AsyncMock()
    entry = MagicMock(spec=ConfigEntry)
    entry.unique_id = "test_unique_id"
    entry.data = {CONF_PDL: "1234567890"}

    button = UrbanSolarRefreshButton(coordinator, entry)
    await button.async_press()

    coordinator.async_request_refresh.assert_awaited_once_with()
    assert button.unique_id == "test_unique_id_refresh"
    assert button.device_info["identifiers"] == {(DOMAIN, entry.unique_id)}
