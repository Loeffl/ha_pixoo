"""Display power."""

from homeassistant.components.switch import SwitchEntity
from .display import DOMAIN, DisplayEntity, change


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([DisplaySwitch(entry, "display")])


class DisplaySwitch(DisplayEntity, SwitchEntity):
    _attr_name = "Display"
    _attr_icon = "mdi:led-on"

    @property
    def is_on(self):
        return self.hass.data[DOMAIN]["display"]["power"]

    async def async_turn_on(self, **kwargs):
        await change(self.hass, "turn_on")

    async def async_turn_off(self, **kwargs):
        await change(self.hass, "turn_off")
