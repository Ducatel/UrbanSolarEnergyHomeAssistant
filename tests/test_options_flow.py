"""Tests for the Urban Solar scan interval options."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.urban_solar_energy import _async_update_listener
from custom_components.urban_solar_energy.api import UrbanSolarClient
from custom_components.urban_solar_energy.config_flow import (
    ConfigFlow,
    UrbanSolarOptionsFlow,
)
from custom_components.urban_solar_energy.const import (
    CONF_SCAN_INTERVAL_HOURS,
    DEFAULT_SCAN_INTERVAL_HOURS,
    MAX_SCAN_INTERVAL_HOURS,
    MIN_SCAN_INTERVAL_HOURS,
)
from custom_components.urban_solar_energy.coordinator import (
    UrbanSolarDataUpdateCoordinator,
)


def make_options_flow(options: dict) -> UrbanSolarOptionsFlow:
    """Create an options flow backed by a mock config entry."""
    flow = UrbanSolarOptionsFlow()
    flow.hass = MagicMock()
    flow.handler = "test-entry"
    entry = MagicMock(spec=ConfigEntry)
    entry.entry_id = "test-entry"
    entry.options = options
    flow.hass.config_entries.async_get_known_entry.return_value = entry
    return flow


def make_entry(options: dict | None = None) -> MagicMock:
    """Create a config entry with optional options."""
    entry = MagicMock(spec=ConfigEntry)
    entry.options = options or {}
    return entry


def test_config_flow_returns_options_flow():
    """The config flow must expose the scan interval options flow."""
    assert isinstance(
        ConfigFlow.async_get_options_flow(MagicMock(spec=ConfigEntry)),
        UrbanSolarOptionsFlow,
    )


def test_options_schema_default_conversion_and_bounds():
    """The option must default to 24 hours and accept only 1–168 hours."""
    assert DEFAULT_SCAN_INTERVAL_HOURS == 24
    flow = make_options_flow({CONF_SCAN_INTERVAL_HOURS: 12})
    schema = flow._schema()

    assert schema({}) == {CONF_SCAN_INTERVAL_HOURS: 12}
    assert schema({CONF_SCAN_INTERVAL_HOURS: "24"}) == {
        CONF_SCAN_INTERVAL_HOURS: 24
    }
    with pytest.raises(vol.Invalid):
        schema({CONF_SCAN_INTERVAL_HOURS: MIN_SCAN_INTERVAL_HOURS - 1})
    with pytest.raises(vol.Invalid):
        schema({CONF_SCAN_INTERVAL_HOURS: MAX_SCAN_INTERVAL_HOURS + 1})

    default_flow = make_options_flow({})
    assert default_flow._schema()({}) == {
        CONF_SCAN_INTERVAL_HOURS: DEFAULT_SCAN_INTERVAL_HOURS
    }


@pytest.mark.asyncio
async def test_options_flow_saves_interval_and_preserves_other_options():
    """Saving the form must update the interval without dropping other options."""
    flow = make_options_flow(
        {CONF_SCAN_INTERVAL_HOURS: 12, "another_option": "preserved"}
    )
    result = await flow.async_step_init({CONF_SCAN_INTERVAL_HOURS: 24})

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        CONF_SCAN_INTERVAL_HOURS: 24,
        "another_option": "preserved",
    }


@pytest.mark.parametrize(
    ("options", "expected_hours"),
    [
        ({}, DEFAULT_SCAN_INTERVAL_HOURS),
        ({CONF_SCAN_INTERVAL_HOURS: 2}, 2),
        ({CONF_SCAN_INTERVAL_HOURS: 0}, MIN_SCAN_INTERVAL_HOURS),
        ({CONF_SCAN_INTERVAL_HOURS: 999}, MAX_SCAN_INTERVAL_HOURS),
        ({CONF_SCAN_INTERVAL_HOURS: "invalid"}, DEFAULT_SCAN_INTERVAL_HOURS),
    ],
)
def test_coordinator_uses_configured_scan_interval(options, expected_hours):
    """The coordinator must translate options into a timedelta."""
    coordinator = UrbanSolarDataUpdateCoordinator(
        MagicMock(spec=HomeAssistant),
        make_entry(options),
        MagicMock(spec=UrbanSolarClient),
    )
    assert coordinator.update_interval == timedelta(hours=expected_hours)


@pytest.mark.asyncio
async def test_options_update_listener_reloads_entry():
    """A saved option must trigger a reload so the new interval takes effect."""
    hass = MagicMock(spec=HomeAssistant)
    hass.config_entries.async_reload = AsyncMock()
    entry = MagicMock(spec=ConfigEntry)
    entry.entry_id = "test-entry"

    await _async_update_listener(hass, entry)

    hass.config_entries.async_reload.assert_awaited_once_with("test-entry")
