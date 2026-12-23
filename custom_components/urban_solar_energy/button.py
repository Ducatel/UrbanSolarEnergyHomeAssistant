"""Button entities for Urban Solar."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_PDL, DOMAIN
from .coordinator import UrbanSolarDataUpdateCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Urban Solar button entities."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([UrbanSolarRefreshButton(coordinator, entry)])


class UrbanSolarRefreshButton(ButtonEntity):
    """Button that requests an immediate Urban Solar data refresh."""

    _attr_name = "Forcer la mise à jour"
    _attr_has_entity_name = True
    _attr_icon = "mdi:refresh"

    def __init__(
        self,
        coordinator: UrbanSolarDataUpdateCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the refresh button."""
        self.coordinator = coordinator
        self._attr_unique_id = f"{entry.unique_id}_refresh"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=f"Urban Solar {entry.data[CONF_PDL]}",
            manufacturer="Urban Solar Energy",
            model="Customer portal",
        )

    async def async_press(self) -> None:
        """Request a refresh without waiting for the next scheduled interval."""
        await self.coordinator.async_request_refresh()
