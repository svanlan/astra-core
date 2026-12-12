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
            permitted = set(junior.get_profile().get("permitted_devices") or [])
            if permitted:
                requested = list(command.entities or [])
                if not requested or any(e not in permitted for e in requested):
                    raise HomeError("kids_restricted", "This device is not enabled for ASTRA-KIDS.", 403)
        return await lighting.control(terminal, command)
