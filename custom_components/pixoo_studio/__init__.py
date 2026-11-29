"""Pixoo Studio: admin panel and serialized image dispatch."""
import asyncio
import hashlib
import logging
from pathlib import Path
import time
import voluptuous as vol
from homeassistant.components import panel_custom, frontend, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers.storage import Store
from homeassistant.exceptions import HomeAssistantError
from .renderer import save_frame

DOMAIN = "pixoo_studio"
_LOGGER = logging.getLogger(__name__)
DEFAULT = {"device":"", "directory":"pixelart", "pages":[], "interval":15}

async def async_setup(hass, config):
    hass.data[DOMAIN] = {"store":Store(hass,1,DOMAIN), "lock":asyncio.Lock(), "last":0.0, "hash":None, "entry":None}
    for command in (ws_load, ws_save, ws_send):
        websocket_api.async_register_command(hass, command)
    await hass.http.async_register_static_paths([StaticPathConfig("/pixoo_studio/panel.js",str(Path(__file__).with_name("panel.js")),False)])
    return True

async def async_setup_entry(hass, entry):
    state = hass.data[DOMAIN]
    state["entry"] = entry.entry_id
    state["config"] = await state["store"].async_load() or dict(DEFAULT)
    await panel_custom.async_register_panel(hass, frontend_url_path="pixoo-studio", webcomponent_name="pixoo-studio-panel", sidebar_title="Pixoo Studio", sidebar_icon="mdi:led-on", module_url="/pixoo_studio/panel.js?v=0.1.0", require_admin=True)
    return True

async def async_unload_entry(hass, entry):
    frontend.async_remove_panel(hass, "pixoo-studio")
    hass.data[DOMAIN]["entry"] = None
    return True

def active(hass):
    state=hass.data[DOMAIN]
    if not state["entry"]: raise HomeAssistantError("Pixoo Studio not configured")
    return state

@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/load"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_load(hass, connection, msg):
    connection.send_result(msg["id"],active(hass)["config"])

@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/save",vol.Required("config"):dict})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save(hass, connection, msg):
    import json
    config=msg["config"]
    if len(json.dumps(config)) > 500000 or not isinstance(config.get("pages"),list):
        connection.send_error(msg["id"],"invalid_config","Configuration too large or invalid")
        return
    directory=Path(config.get("directory","pixelart"))
    if directory.is_absolute() or ".." in directory.parts:
        connection.send_error(msg["id"],"invalid_path","Use a relative media directory")
        return
    state=active(hass)
    await state["store"].async_save(config)
    state["config"]=config
    connection.send_result(msg["id"])

@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/send",vol.Required("pixels"): [int],vol.Optional("force",default=False):bool})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_send(hass, connection, msg):
    state=active(hass)
    if state["lock"].locked() or time.monotonic()-state["last"]<3:
        connection.send_error(msg["id"],"busy","Wait at least 3 seconds between sends")
        return
    async with state["lock"]:
        try:
            cfg=state["config"]
            device=cfg.get("device")
            if not device: raise ValueError("Select a Divoom device and save settings first")
            pixels=msg["pixels"]
            if len(pixels)!=1024 or any(not 0<=p<=0xffffff for p in pixels): raise ValueError("Invalid frame")
            digest=hashlib.sha256(str((device,cfg.get("directory"),pixels)).encode()).hexdigest()
            if digest==state["hash"] and not msg["force"]:
                connection.send_result(msg["id"],{"status":"unchanged"}); return
            directory=cfg.get("directory","pixelart")
            path=hass.config.path(directory,"pixoo_studio_frame.gif")
            await hass.async_add_executor_job(save_frame,pixels,path)
            state["last"]=time.monotonic()
            await hass.services.async_call("divoom","image",{"device":device,"file":"pixoo_studio_frame.gif"},blocking=True)
            state["hash"]=digest
            connection.send_result(msg["id"],{"status":"sent"})
        except Exception as exc:
            _LOGGER.warning("Pixoo send failed: %s",exc)
            connection.send_error(msg["id"],"send_failed",str(exc))
        finally:
            state["last"]=time.monotonic()
