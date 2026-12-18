"""Serialized display control shared by entities, actions and the editor."""

import asyncio

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import (
    async_dispatcher_send,
    async_dispatcher_connect,
)

DOMAIN = "pixoo_studio"
UPDATED = "pixoo_studio_display"
DEFAULT_DISPLAY = {"power": True, "brightness": 100}


def notify(hass, state):
    async_dispatcher_send(hass, UPDATED)
    if wake := state.get("wake"):
        wake.set()


async def _call(hass, device, action, **data):
    async with asyncio.timeout(30):
        await hass.services.async_call(
            "divoom", action, {"device": device, **data}, blocking=True
        )


async def change(hass, action, value=None):
    state = hass.data[DOMAIN]
    async with state["lock"]:
        device = state["config"].get("device")
        if not state["entry"] or not device:
            raise HomeAssistantError("Zuerst ein Divoom-Gerät speichern.")
        display = state["display"]
        if action == "set_brightness":
            if type(value) is not int or not 1 <= value <= 100:
                raise HomeAssistantError("Helligkeit muss zwischen 1 und 100 liegen.")
            if display["power"]:
                await _call(hass, device, "brightness", brightness=value)
            display["brightness"] = value
        elif action in ("turn_on", "turn_off"):
            on = action == "turn_on"
            await _call(hass, device, "on" if on else "off")
            display["power"] = on
            state["hash"] = None
            state["redraw"] = True
        else:
            raise HomeAssistantError("Unbekannter Befehl")
        try:
            await state["display_store"].async_save({"device": device, **display})
            if action == "turn_on":
                await _call(
                    hass, device, "brightness", brightness=display["brightness"]
                )
                if state.get("last_pixels") and not (
                    state.get("enabled") or state.get("override")
                ):
                    from . import transmit

                    await transmit(hass, state, state["last_pixels"], True)
        finally:
            notify(hass, state)


class DisplayEntity:
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_assumed_state = True

    def __init__(self, entry, key):
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "Pixoo Studio",
        }

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, UPDATED, self.async_write_ha_state)
        )

    @property
    def available(self):
        state = self.hass.data[DOMAIN]
        return bool(state.get("entry") and state["config"].get("device"))
