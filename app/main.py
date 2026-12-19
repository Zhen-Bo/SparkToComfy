"""Mount /v1 separately so unknown API paths return JSON 404, never the SPA."""

import asyncio
from contextlib import asynccontextmanager, suppress

import structlog
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.body_limit import RequestBodyLimitMiddleware

from app import config, errors, log, runtime
from app.config import WorkflowCatalog
from app.forms.router import router as forms_router
from app.history.router import router as history_router
from app.images.config import IMAGES
from app.images.jpgs import JpgStore
from app.images.router import router as images_router
from app.jobs.config import RECONCILE
from app.jobs.router import router as jobs_router
from app.lora.router import router as lora_router
from app.settings import ROOT
from app.ws.router import router as ws_router
from app.ws.schemas import PingMessage
from app.ws.service import WsHub

logger = structlog.stdlib.get_logger(__name__)

RELOAD_SECONDS = 30
# Request bodies are JSON parameters, a few KB at most.
MAX_BODY_BYTES = 64 * 1024
UI_DIR = ROOT / "frontend" / "dist"


async def _reload_loop(catalog: WorkflowCatalog) -> None:
    while True:
        await asyncio.sleep(RELOAD_SECONDS)
        try:
            await asyncio.to_thread(catalog.reload)
        except Exception:
            logger.exception("Workflow reload failed, keeping the previous declaration")


async def _reconcile_loop(rt: runtime.Runtime) -> None:
    """Recover missed events; a failed pass must not stop future reconciliation."""
    while True:
        await asyncio.sleep(RECONCILE.interval_seconds)
        try:
            await rt.events.refresh_positions()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Reconcile pass failed, retrying on the next beat")


SWEEP_SECONDS = 24 * 60 * 60


async def _sweep_loop(jpgs: JpgStore) -> None:
    """Delete old display JPEGs at startup and then daily; a later request remakes any it needs."""
    while True:
        try:
            removed = await asyncio.to_thread(jpgs.sweep, IMAGES.jpg_cache_keep_days)
            if removed:
                logger.info("jpg cache swept", removed=removed)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("JPG sweep failed, retrying tomorrow")
        await asyncio.sleep(SWEEP_SECONDS)


# Must stay below PING_TIMEOUT_MS in frontend/src/api/comfy.js.
PING_SECONDS = 25


async def _heartbeat_loop(hub: WsHub) -> None:
    """Browser watchdogs cannot observe uvicorn's protocol-level pings."""
    while True:
        await asyncio.sleep(PING_SECONDS)
        await hub.send_to_all(PingMessage())


@asynccontextmanager
async def lifespan(_app: FastAPI):
    rt = await runtime.build()
    # Routes live on the sub-app and Starlette sets scope["app"] to it, so state goes here.
    api.state.runtime = rt
    tasks = [
        asyncio.create_task(rt.comfy.listen(rt.events.handle)),
        asyncio.create_task(_reload_loop(rt.catalog)),
        asyncio.create_task(_reconcile_loop(rt)),
        asyncio.create_task(_heartbeat_loop(rt.hub)),
        asyncio.create_task(_sweep_loop(rt.jpgs)),
    ]
    yield
    for task in tasks:
        task.cancel()
    for task in tasks:
        with suppress(asyncio.CancelledError):
            await task
    await rt.aclose()


log.setup(config.SETTINGS.log_format, config.SETTINGS.log_level)
api = FastAPI(
    title="comfyPanel backend",
    openapi_url="/openapi.json" if config.SETTINGS.docs else None,
)
errors.install(api)
api.include_router(forms_router)
api.include_router(lora_router)
api.include_router(jobs_router)
api.include_router(history_router)
api.include_router(images_router)
api.include_router(ws_router)

app = FastAPI(lifespan=lifespan, openapi_url=None)
app.add_middleware(RequestBodyLimitMiddleware, max_body_size=MAX_BODY_BYTES)
app.mount("/v1", api)

if UI_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=UI_DIR / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str) -> FileResponse:
        candidate = (UI_DIR / path).resolve()
        if path and candidate.is_file() and UI_DIR.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(UI_DIR / "index.html")
