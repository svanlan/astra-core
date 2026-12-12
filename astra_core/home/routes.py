from fastapi import Request
from fastapi.responses import JSONResponse

from .client import HomeError
from .cameras import install_camera_routes
from .models import Control, ControlResult, Dashboard, Light


def install_home_routes(app, lighting, identity, read_json):
    install_camera_routes(app, lighting, identity)
    @app.exception_handler(HomeError)
    async def error_response(request, error):
        return JSONResponse({"error": {"code": error.code, "message": error.message}},
                            status_code=error.status, headers={"Cache-Control": "no-store"})

    @app.get("/v1/home", response_model=Dashboard)
    async def dashboard(request: Request):
        terminal = await identity(request)
        current = await lighting.dashboard()
        if not current.stale:
            current.confirmed_request = lighting.reconcile_confirmation(terminal, current)
        return current

    @app.get("/v1/home/lights", response_model=list[Light])
    async def lights(request: Request):
        await identity(request)
        current = await lighting.dashboard()
        return [light for room in current.areas for light in room.lights]

    @app.get("/v1/home/areas")
    async def areas(request: Request):
        await identity(request)
        current = await lighting.dashboard()
        return [{"id": area.id, "name": area.name, "count": area.count, "on": area.on} for area in current.areas]

    @app.get("/v1/home/lights/{entity_id}", response_model=Light)
    async def light(request: Request, entity_id: str):
        await identity(request)
        return await lighting.light(entity_id)

    @app.post("/v1/home/control", response_model=ControlResult)
    async def control(request: Request):
        terminal = await identity(request)
        command = await read_json(request, Control, 65536)
        junior = getattr(app.state, "junior", None)
        if junior and junior.get_mode(terminal) == "kids":
            prof = junior.get_profile()
            child_key = str(prof.get("child_name") or "jensen").strip().casefold()
            permitted = {str(e).casefold() for e in (prof.get("permitted_devices") or []) if str(e).strip()}
            requested = [str(e).casefold() for e in (command.entities or [])]
            if not requested:
                raise HomeError("kids_restricted", "Only approved bedroom lights may be controlled in ASTRA-KIDS.", 403)
            # Also auto-permit lights in the child's own room from the current dashboard
            child_room_entities = set()
            try:
                dash = await lighting.dashboard()
                for area in dash.areas:
                    in_child_area = bool(child_key and child_key in str(area.name or "").casefold())
                    for lt in area.lights:
                        if in_child_area or (child_key and (child_key in str(lt.name or "").casefold() or child_key in str(lt.entity_id or "").casefold())):
                            child_room_entities.add(str(lt.entity_id).casefold())
            except Exception:
                pass
            allowed = permitted | child_room_entities
            if allowed and any(e not in allowed for e in requested):
                raise HomeError("kids_restricted", "This device is not enabled for ASTRA-KIDS.", 403)
        return await lighting.control(terminal, command)
