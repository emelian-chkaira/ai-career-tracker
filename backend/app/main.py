import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import api
from app.core import observability, ratelimit
from app.core.config import settings
from app.core.db import ping
from app.core.deps import client_ip
from app.core.errors import AppError
from app.schemas.responses import Health, doc
from app.version import __version__

observability.configure_logging()
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(os.path.join(settings.data_dir, "logos"), exist_ok=True)
    from app.core.db import SessionLocal
    from app.repositories import queue as queue_repo

    with SessionLocal() as db:
        queue_repo.fail_interrupted_by_restart(db)
        db.commit()
    if settings.env == "prod" and settings.jwt_secret.startswith("change-me"):
        raise RuntimeError("CAREERS_JWT_SECRET must be set in production")
    yield


app = FastAPI(
    title="AI Career Tracker API",
    version=__version__,
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)
if settings.cors_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Total-Count", "X-Request-ID"],
    )


@app.exception_handler(AppError)
async def app_error(request: Request, exc: AppError):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.url.path.startswith("/api") and not ratelimit.allow(
        "ip:" + client_ip(request), settings.rate_limit_per_min
    ):
        return JSONResponse({"detail": "rate limit exceeded"}, status_code=429, headers={"Retry-After": "30"})
    resp = await call_next(request)
    for k, v in HEADERS.items():
        resp.headers.setdefault(k, v)
    return resp


app.middleware("http")(observability.trace)  # added last, so it wraps everything above


@app.get("/healthz", responses=doc(Health))
def healthz():
    return {"ok": True}


@app.get("/readyz", responses=doc(Health))
def readyz():
    ping()
    return {"ok": True}


app.include_router(api)
logos = os.path.join(settings.data_dir, "logos")
os.makedirs(logos, exist_ok=True)
app.mount("/logos", StaticFiles(directory=logos), name="logos")
# Built React app (frontend/dist) is served by the API in the single-container deployment; SPA fallback to index.html
DIST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist"))
if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = os.path.join(DIST, path)
        return FileResponse(f if path and os.path.isfile(f) else os.path.join(DIST, "index.html"))
