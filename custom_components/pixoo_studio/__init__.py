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
from .renderer import save_frame, render_page, number

DOMAIN = "pixoo_studio"
_LOGGER = logging.getLogger(__name__)
DEFAULT = {"device":"", "directory":"pixelart", "pages":[], "interval":15}

async def async_setup(hass, config):
    hass.data[DOMAIN] = {"store":Store(hass,1,DOMAIN), "lock":asyncio.Lock(), "last":0.0, "hash":None, "entry":None}
    for command in (ws_load, ws_save, ws_send, ws_status, ws_rotation):
        websocket_api.async_register_command(hass, command)
    await hass.http.async_register_static_paths([StaticPathConfig("/pixoo_studio/panel.js",str(Path(__file__).with_name("panel.js")),False)])
    return True

async def async_setup_entry(hass, entry):
    state = hass.data[DOMAIN]
    state["entry"] = entry.entry_id
    state["config"] = await state["store"].async_load() or dict(DEFAULT)
    await panel_custom.async_register_panel(hass, frontend_url_path="pixoo-studio", webcomponent_name="pixoo-studio-panel", sidebar_title="Pixoo Studio", sidebar_icon="mdi:led-on", module_url="/pixoo_studio/panel.js?v=0.2.0", require_admin=True)
    return True

async def async_unload_entry(hass, entry):
    await stop_rotation(hass.data[DOMAIN])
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
    if len(json.dumps(config)) > 500000 or not isinstance(config.get("pages"),list) or len(config["pages"])>100 or any(not isinstance(p,dict) or not isinstance(p.get("elements"),list) or len(p["elements"])>128 or any(not isinstance(e,dict) for e in p["elements"]) for p in config["pages"]):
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

async def dispatch(hass, pixels, force=False):
    state=active(hass)
    if state["lock"].locked() or time.monotonic()-state["last"]<3:
        raise HomeAssistantError("Wait at least 3 seconds between sends")
    async with state["lock"]:
        try:
            cfg=state["config"]
            device=cfg.get("device")
            if not device: raise HomeAssistantError("Select a Divoom device and save settings first")
            if len(pixels)!=1024 or any(type(p) is not int or not 0<=p<=0xffffff for p in pixels): raise ValueError("Invalid frame")
            digest=hashlib.sha256(str((device,cfg.get("directory"),pixels)).encode()).hexdigest()
            if digest==state["hash"] and not force: return {"status":"unchanged"}
            directory=cfg.get("directory","pixelart")
            path=hass.config.path(directory,"pixoo_studio_frame.gif")
            await hass.async_add_executor_job(save_frame,pixels,path)
            async with asyncio.timeout(30):
                await hass.services.async_call("divoom","image",{"device":device,"file":"pixoo_studio_frame.gif"},blocking=True)
            state["hash"]=digest
            return {"status":"sent"}
        finally:
            state["last"]=time.monotonic()

@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/send",vol.Required("pixels"): [int],vol.Optional("force",default=False):bool})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_send(hass, connection, msg):
    try: connection.send_result(msg["id"],await dispatch(hass,msg["pixels"],msg["force"]))
    except Exception as exc: connection.send_error(msg["id"],"send_failed",str(exc) or type(exc).__name__)

def running(state):
    task=state.get("rotation")
    return bool(task and not task.done() and state.get("enabled"))

async def stop_rotation(state):
    state["enabled"]=False
    task=state.get("rotation")
    if task and not task.done():
        # Wake sleeping rotation; do not cancel a Divoom send in progress.
        state["wake"].set()
        await task
    state["rotation"]=None

async def rotate(hass,state):
    index=0; failures=0
    try:
        while state.get("enabled") and state.get("entry"):
            cfg=state["config"]; pages=cfg.get("pages",[])
            eligible=[]
            for p in pages:
                condition=p.get("condition")
                st=hass.states.get(condition) if condition else None
                if not condition or (st and st.state==p.get("equals")): eligible.append(p)
            if eligible and not state["lock"].locked() and time.monotonic()-state["last"]>=3:
                p=eligible[index%len(eligible)]; index+=1
                ids={e.get("entity") for e in p.get("elements",[]) if e.get("entity")}
                snapshot={}
                for eid in ids:
                    st=hass.states.get(eid)
                    if st: snapshot[eid]={"state":st.state,"attributes":dict(st.attributes)}
                try:
                    pixels=await hass.async_add_executor_job(render_page,p,snapshot)
                    if not state.get("enabled"): break
                    await dispatch(hass,pixels)
                    failures=0; state["error"]=""
                except Exception as exc:
                    failures+=1; state["error"]=str(exc) or type(exc).__name__
                    _LOGGER.warning("Pixoo rotation: %s",state["error"])
                    if failures>=3: break
            try: await asyncio.wait_for(state["wake"].wait(),timeout=max(5,min(3600,number(cfg.get("interval"),15))))
            except TimeoutError: pass
    finally: state["enabled"]=False

@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/status"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_status(hass,connection,msg):
    state=active(hass)
    connection.send_result(msg["id"],{"running":running(state),"error":state.get("error","")})

@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/rotation",vol.Required("enabled"):bool})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_rotation(hass,connection,msg):
    state=active(hass)
    if msg["enabled"]:
        if not running(state):
            if state.get("rotation") and not state["rotation"].done():
                connection.send_error(msg["id"],"busy","Rotation is stopping"); return
            if not state["config"].get("device"):
                connection.send_error(msg["id"],"missing_device","Select device first"); return
            state["enabled"]=True; state["wake"]=asyncio.Event(); state["error"]=""
            state["rotation"]=hass.async_create_background_task(rotate(hass,state),"pixoo_studio_rotation")
    else: await stop_rotation(state)
    connection.send_result(msg["id"],{"running":running(state)})
