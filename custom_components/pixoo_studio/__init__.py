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
    for name in ("show_page", "resume_rotation", "start_rotation", "stop_rotation"):
        async def handler(call, name=name):
            await control(hass, name, call.data)
        schema = vol.Schema({vol.Required("page"):str, vol.Optional("duration",default=30):vol.All(vol.Coerce(int),vol.Range(min=0,max=86400))}) if name=="show_page" else vol.Schema({})
        hass.services.async_register(DOMAIN,name,handler,schema=schema)
    return True

async def async_setup_entry(hass, entry):
    state = hass.data[DOMAIN]
    state["entry"] = entry.entry_id
    state["config"] = await state["store"].async_load() or dict(DEFAULT)
    await panel_custom.async_register_panel(hass, frontend_url_path="pixoo-studio", webcomponent_name="pixoo-studio-panel", sidebar_title="Pixoo Studio", sidebar_icon="mdi:led-on", module_url="/pixoo_studio/panel.js?v=0.3.0", require_admin=True)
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
    return bool(state.get("enabled") and state.get("rotation") and not state["rotation"].done())

def eligible(page, states):
    mode=page.get("mode") or ("conditional" if page.get("condition") else "rotation")
    if mode=="rotation": return True
    if mode!="conditional" or not page.get("condition"): return False
    st=states.get(page["condition"])
    return bool(st and st.state==page.get("equals"))

async def stop_rotation(state):
    state["enabled"]=False
    state["override"]=None
    task=state.get("rotation")
    if task and not task.done():
        state["wake"].set()
        await task
    state["rotation"]=None

def ensure_worker(hass,state):
    if not state.get("rotation") or state["rotation"].done():
        state["wake"]=asyncio.Event()
        state["rotation"]=hass.async_create_background_task(rotate(hass,state),"pixoo_studio_rotation")
    else: state["wake"].set()

async def control(hass, name, data):
    state=active(hass)
    if name=="stop_rotation":
        await stop_rotation(state); return
    if not state["config"].get("device"):
        raise HomeAssistantError("Select a Divoom device first")
    if name=="show_page":
        matches=[p for p in state["config"].get("pages",[]) if p.get("name")==data["page"]]
        if len(matches)!=1: raise HomeAssistantError("Page name must identify exactly one saved page")
        if matches[0].get("mode")=="disabled": raise HomeAssistantError("Page is disabled")
        # Single replacement slot, no pending queue. Duration begins after successful send.
        state["override"]={"name":data["page"],"duration":data.get("duration",30),"until":None}
    else:
        state["override"]=None
        state["enabled"]=True
    state["error"]=""
    ensure_worker(hass,state)

async def render(hass,page):
    snapshot={}
    for eid in {e.get("entity") for e in page.get("elements",[]) if e.get("entity")}:
        st=hass.states.get(eid)
        if st: snapshot[eid]={"state":st.state,"attributes":dict(st.attributes)}
    return await hass.async_add_executor_job(render_page,page,snapshot)

async def rotate(hass,state):
    index=0; failures=0
    try:
        while state.get("entry") and (state.get("enabled") or state.get("override")):
            state["wake"].clear()
            cfg=state["config"]; pages=cfg.get("pages",[])
            override=state.get("override")
            now=time.monotonic()
            if override and override["until"] is not None and now>=override["until"]:
                state["override"]=None; override=None
            delay=max(5,min(3600,number(cfg.get("interval"),15)))
            p=None
            if override:
                p=next((p for p in pages if p.get("name")==override["name"] and p.get("mode")!="disabled"),None)
                if p is None:
                    state["override"]=None; continue
            elif state.get("enabled"):
                available=[p for p in pages if eligible(p,hass.states)]
                if available: p=available[index%len(available)]
            else: break
            if p is not None:
                remaining=3-(now-state["last"])
                if state["lock"].locked() or remaining>0:
                    delay=max(.2,min(3,remaining if remaining>0 else 1))
                else:
                    try:
                        pixels=await render(hass,p)
                        if state.get("override") is not override or (not override and not state.get("enabled")): continue
                        await dispatch(hass,pixels)
                        failures=0; state["error"]=""
                        if override and state.get("override") is override:
                            if override["until"] is None and override["duration"]>0:
                                override["until"]=time.monotonic()+override["duration"]
                        elif not override: index+=1
                    except Exception as exc:
                        failures+=1; state["error"]=str(exc) or type(exc).__name__
                        _LOGGER.warning("Pixoo display: %s",state["error"])
                        if failures>=3: break
            if override and override["until"] is not None:
                delay=min(delay,max(.05,override["until"]-time.monotonic()))
            try: await asyncio.wait_for(state["wake"].wait(),timeout=delay)
            except TimeoutError: pass
    finally:
        state["enabled"]=False
        state["override"]=None

@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/status"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_status(hass,connection,msg):
    state=active(hass)
    connection.send_result(msg["id"],{"running":running(state),"override":(state.get("override") or {}).get("name"),"error":state.get("error","")})

@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/rotation",vol.Required("enabled"):bool})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_rotation(hass,connection,msg):
    state=active(hass)
    try: await control(hass,"start_rotation" if msg["enabled"] else "stop_rotation",{})
    except HomeAssistantError as exc:
        connection.send_error(msg["id"],"rotation_failed",str(exc)); return
    connection.send_result(msg["id"],{"running":running(state)})
