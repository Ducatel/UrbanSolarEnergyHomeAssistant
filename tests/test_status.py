"""Tests for the Urban Solar retrieval status sensor."""

from datetime import UTC, datetime
from unittest.mock import MagicMock

from homeassistant.config_entries import ConfigEntry

from custom_components.urban_solar_energy.const import CONF_PDL
from custom_components.urban_solar_energy.sensor import UrbanSolarLastUpdateSensor


def make_status_sensor() -> UrbanSolarLastUpdateSensor:
    """Create a status sensor with a successful refresh timestamp."""
    coordinator = MagicMock()
    coordinator.data = {"generated_at": "2025-01-01T00:00:00Z"}
    coordinator.consecutive_failures = 2
    coordinator.last_update_success = False
    entry = MagicMock(spec=ConfigEntry)
    entry.unique_id = "test_unique_id"
    entry.data = {CONF_PDL: "1234567890"}
    return UrbanSolarLastUpdateSensor(coordinator, entry)


def test_status_sensor_exposes_last_success_and_failures():
    """The status sensor must remain readable after failed refreshes."""
    sensor = make_status_sensor()

    assert sensor.available is True
    assert sensor.native_value == datetime(2025, 1, 1, tzinfo=UTC)
    assert sensor.extra_state_attributes == {
        "consecutive_failures": 2,
        "last_update_success": False,
    }


def test_status_sensor_handles_missing_or_invalid_timestamp():
    """Missing or malformed API timestamps must produce an unknown state."""
    sensor = make_status_sensor()
    sensor.coordinator.data = {}
    assert sensor.native_value is None

    sensor.coordinator.data = {"generated_at": "not-a-date"}
    assert sensor.native_value is None
