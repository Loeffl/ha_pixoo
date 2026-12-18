"""Pixoo Studio: admin panel and serialized image dispatch."""
import asyncio
import hashlib
import logging
from pathlib import Path
import time
import uuid
from homeassistant.util import dt as dt_util
import voluptuous as vol
from homeassistant.components import panel_custom, frontend, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers.storage import Store
from homeassistant.exceptions import HomeAssistantError
from .renderer import save_frame, diagnostic_frames, number as parse_number, save_animation, render_animation

from .display import DOMAIN, DEFAULT_DISPLAY, change, notify
from .artwork import source
PLATFORMS = ["switch", "number"]
MODULE = "/pixoo_studio/panel.js?v=0.5.2"
_LOGGER = logging.getLogger(__name__)
DEFAULT = {"device":"", "directory":"pixelart", "pages":[], "interval":15}

async def async_setup(hass, config):
    hass.data[DOMAIN] = {"store":Store(hass,1,DOMAIN), "lock":asyncio.Lock(), "last":0.0, "hash":None, "entry":None}
    for command in (ws_load, ws_save, ws_send, ws_status, ws_rotation, ws_page_send, ws_next, ws_test_gif):
        websocket_api.async_register_command(hass, command)
    await hass.http.async_register_static_paths([StaticPathConfig("/pixoo_studio/panel.js",str(Path(__file__).with_name("panel.js")),False)])
    for action in ("turn_on","turn_off","set_brightness"):
        async def display_handler(call, action=action):
            await change(hass, action, call.data.get("brightness"))
        fields = {vol.Required("brightness"):vol.All(vol.Coerce(int),vol.Range(min=1,max=100))} if action=="set_brightness" else {}
        hass.services.async_register(DOMAIN,action,display_handler,schema=vol.Schema(fields))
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
    state["display_store"]=Store(hass,1,DOMAIN+".display")
    saved=await state["display_store"].async_load() or {}
    state.update(display=dict(DEFAULT_DISPLAY),last_pixels=None,preview=None,hash=None,current=None,redraw=True)
    if saved.get("device")==state["config"].get("device"):
        state["display"].update({key:saved[key] for key in DEFAULT_DISPLAY if key in saved})
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    frontend.add_extra_js_url(hass, MODULE)
    for page in state["config"].get("pages",[]): page.setdefault("id",uuid.uuid4().hex)
    await panel_custom.async_register_panel(hass, frontend_url_path="pixoo-studio", webcomponent_name="pixoo-studio-panel", sidebar_title="Pixoo Studio", sidebar_icon="mdi:led-on", module_url=MODULE, require_admin=True)
    return True

async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    frontend.remove_extra_js_url(hass, MODULE)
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
    for page in config["pages"]: page.setdefault("id",uuid.uuid4().hex)
    directory=Path(config.get("directory","pixelart"))
    if directory.is_absolute() or ".." in directory.parts:
        connection.send_error(msg["id"],"invalid_path","Use a relative media directory")
        return
    state=active(hass)
    async with state["lock"]:
        await state["store"].async_save(config)
        if state["config"].get("device") != config.get("device"):
            state.update(display=dict(DEFAULT_DISPLAY),last_pixels=None,preview=None,hash=None,current=None,override=None)
        state["config"]=config
        state["redraw"]=True
        notify(hass,state)
    connection.send_result(msg["id"])

async def dispatch(hass, pixels, force=False):
    state=active(hass)
    if state["lock"].locked() or time.monotonic()-state["last"]<3:
        raise HomeAssistantError("Wait at least 3 seconds between sends")
    async with state["lock"]:
        return await transmit(hass,state,pixels,force)

async def transmit(hass,state,pixels,force):
    if not state["display"]["power"]:
        raise HomeAssistantError("Display ausgeschaltet")
    try:
        cfg=state["config"]
        device=cfg.get("device")
        if not device: raise HomeAssistantError("Select a Divoom device and save settings first")
        animated=bool(pixels and isinstance(pixels[0],list))
        frames=pixels if animated else [pixels]
        if len(frames)>60 or any(len(f)!=1024 or any(type(p) is not int or not 0<=p<=0xffffff for p in f) for f in frames): raise ValueError("Invalid frame")
        digest=hashlib.sha256(str((device,cfg.get("directory"),pixels)).encode()).hexdigest()
        if digest==state["hash"] and not force: return {"status":"unchanged"}
        directory=cfg.get("directory","pixelart")
        path=hass.config.path(directory,"pixoo_studio_frame.gif")
        await hass.async_add_executor_job(save_animation if animated else save_frame,pixels,path)
        async with asyncio.timeout(30):
            await hass.services.async_call("divoom","image",{"device":device,"file":"pixoo_studio_frame.gif"},blocking=True)
        state["hash"]=digest
        state["preview"]=frames[0]
        state["last_pixels"]=pixels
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
        matches=[p for p in state["config"].get("pages",[]) if p.get("name")==data["page"] or p.get("id")==data["page"]]
        if len(matches)!=1: raise HomeAssistantError("Page name must identify exactly one saved page")
        if matches[0].get("mode")=="disabled": raise HomeAssistantError("Page is disabled")
        # Single replacement slot, no pending queue. Duration begins after successful send.
        state["override"]={"name":matches[0].get("name"),"id":matches[0].get("id"),"duration":data.get("duration",30),"until":None}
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
    pictures={}
    hass.data[DOMAIN]["image_error"]=""
    from homeassistant.helpers.aiohttp_client import async_get_clientsession
    from io import BytesIO
    from PIL import Image
    cache=hass.data[DOMAIN].setdefault("pictures",{})
    for e in [e for e in page.get("elements",[]) if e.get("type")=="image" and not e.get("hidden")][:4]:
        eid=e.get("entity"); attrs=snapshot.get(eid,{}).get("attributes",{})
        artwork=source(attrs,e.get("attribute"))
        if not artwork:
            hass.data[DOMAIN]["image_error"]="Nicht unterstützte Bildquelle: "+str(eid)
            continue
        url=artwork[0]
        key=eid+"|"+(e.get("attribute") or "")
        if artwork in cache and time.monotonic()-cache[artwork][0]<60: pictures[key]=cache[artwork][1]; continue
        try:
            base=hass.config.internal_url or f"http://127.0.0.1:{hass.http.server_port}"
            async with asyncio.timeout(5):
                async with async_get_clientsession(hass).get(base.rstrip("/")+url,allow_redirects=False) as response:
                    if response.status!=200: raise ValueError(f"Image proxy HTTP {response.status}")
                    data=bytearray()
                    async for chunk in response.content.iter_chunked(65536):
                        data.extend(chunk)
                        if len(data)>2_000_000: raise ValueError("Image too large")
            def decode():
                with Image.open(BytesIO(data)) as im:
                    if im.width*im.height>4_000_000: raise ValueError("Image too large")
                    return im.convert("RGB").resize((32,32),Image.Resampling.LANCZOS)
            pic=await hass.async_add_executor_job(decode)
            if len(cache)>=16: cache.pop(next(iter(cache)))
            cache[artwork]=(time.monotonic(),pic); pictures[key]=pic
        except Exception as exc:
            _LOGGER.debug("Image proxy failed for %s: %s",eid,type(exc).__name__)
            hass.data[DOMAIN]["image_error"]="Bildabruf fehlgeschlagen: "+str(eid)
    return await hass.async_add_executor_job(render_animation,page,snapshot,dt_util.now(),pictures)

def dynamic_page(page):
    return any(e.get("type") in ("sensor", "bar", "clock", "image") and not e.get("hidden") for e in page.get("elements", []))

async def rotate(hass,state):
    index=0; failures=0; current_id=None; deadline=0; refresh_at=0; previous_override=None
    try:
        while state.get("entry") and (state.get("enabled") or state.get("override")):
            state["wake"].clear()
            if not state["display"]["power"]:
                await state["wake"].wait()
                continue
            if state.pop("redraw",False):
                current_id=None
                deadline=0
            cfg=state["config"]; pages=cfg.get("pages",[])
            override=state.get("override"); now=time.monotonic()
            if override and override["until"] is not None and now>=override["until"]:
                state["override"]=None; override=None
            changed=override is not previous_override
            previous_override=override
            if changed or state.pop("advance",False): current_id=None; deadline=0
            interval=max(3,min(3600,parse_number(cfg.get("interval"),15)))
            p=None; new=False
            if override:
                p=next((p for p in pages if (p.get("id")==override.get("id") if override.get("id") else p.get("name")==override["name"]) and p.get("mode")!="disabled"),None)
                if p is None: state["override"]=None; continue
                new=current_id!=p.get("id") or changed
            elif state.get("enabled"):
                available=[p for p in pages if eligible(p,hass.states)]
                p=next((p for p in available if p.get("id")==current_id),None)
                if p is None or now>=deadline:
                    p=available[index%len(available)] if available else None
                    new=True
            else: break
            delay=5
            if p is not None:
                due=new or (dynamic_page(p) and now>=refresh_at)
                if due:
                    remaining=3-(now-state["last"])
                    if state["lock"].locked() or remaining>0:
                        delay=max(.2,min(3,remaining if remaining>0 else 1))
                    else:
                        try:
                            pixels=await render(hass,p)
                            if cfg is not state["config"] or not state["display"]["power"] or state.get("override") is not override or (not override and not state.get("enabled")): continue
                            await dispatch(hass,pixels)
                            failures=0; state["error"]=""; state["current"]=p.get("name")
                            now=time.monotonic(); refresh_at=now+5
                            if new:
                                current_id=p.get("id")
                                if override:
                                    if override["until"] is None and override["duration"]>0: override["until"]=now+override["duration"]
                                    deadline=override["until"] or 0
                                else:
                                    deadline=now+interval; index+=1
                                state["deadline"]=deadline
                            delay=5
                        except Exception as exc:
                            failures+=1; state["error"]=str(exc) or type(exc).__name__
                            _LOGGER.warning("Pixoo display: %s",state["error"])
                            if failures>=3: break
                            delay=5
                else:
                    delay=max(.05,refresh_at-now) if dynamic_page(p) else 3600
                if not new and not due and not override: delay=min(delay,max(.05,deadline-time.monotonic()))
                elif not override and current_id==p.get("id") and deadline>time.monotonic(): delay=min(delay,max(.05,deadline-time.monotonic()))
            if override and override["until"] is not None: delay=min(delay,max(.05,override["until"]-time.monotonic()))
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
    connection.send_result(msg["id"],{**state["display"],"device":state["config"].get("device"),"running":running(state),"override":(state.get("override") or {}).get("name"),"error":state.get("error","") or state.get("image_error",""),"current":state.get("current"),"preview":state.get("preview"),"remaining":max(0,round(state.get("deadline",0)-time.monotonic()))})

@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/rotation",vol.Required("enabled"):bool})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_rotation(hass,connection,msg):
    state=active(hass)
    try: await control(hass,"start_rotation" if msg["enabled"] else "stop_rotation",{})
    except HomeAssistantError as exc:
        connection.send_error(msg["id"],"rotation_failed",str(exc)); return
    connection.send_result(msg["id"],{"running":running(state)})


@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/page_send",vol.Required("page"):dict})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_page_send(hass,connection,msg):
    try:
        page=msg["page"]
        if not isinstance(page.get("elements"),list) or len(page["elements"])>128: raise ValueError("Invalid page")
        await dispatch(hass,await render(hass,page),True)
        state=active(hass); state["current"]=page.get("name")
        connection.send_result(msg["id"],{"status":"sent"})
    except Exception as exc: connection.send_error(msg["id"],"send_failed",str(exc))

@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/next"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_next(hass,connection,msg):
    state=active(hass)
    if running(state) and not state.get("override"):
        state["advance"]=True; state["wake"].set()
    connection.send_result(msg["id"])

@websocket_api.websocket_command({vol.Required("type"):"pixoo_studio/test_gif", vol.Required("frames"):vol.In([2,10,60])})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_test_gif(hass,connection,msg):
    state=active(hass)
    try:
        if running(state) or state.get("override"):
            raise HomeAssistantError("Bitte zuerst die Rotation oder Sonderanzeige stoppen.")
        result=await dispatch(hass,diagnostic_frames(msg["frames"]),True)
        state["current"]="GIF-Test"
        connection.send_result(msg["id"],result)
    except Exception as exc:
        connection.send_error(msg["id"],"send_failed",str(exc) or type(exc).__name__)
