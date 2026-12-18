"""Display brightness."""

from homeassistant.components.number import NumberEntity, NumberMode
from .display import DOMAIN, DisplayEntity, change


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Brightness(entry, "brightness")])


class Brightness(DisplayEntity, NumberEntity):
    _attr_name = "Helligkeit"
    _attr_icon = "mdi:brightness-6"
    _attr_native_min_value = 1
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "%"
    _attr_mode = NumberMode.SLIDER

    @property
    def native_value(self):
        return self.hass.data[DOMAIN]["display"]["brightness"]

    async def async_set_native_value(self, value):
        await change(self.hass, "set_brightness", round(value))
