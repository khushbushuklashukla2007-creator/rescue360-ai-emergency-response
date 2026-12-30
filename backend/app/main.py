"""RESCUE360 FastAPI application entrypoint — Full platform API + Web Command App."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api import admin, ai, auth, emergencies, family, responders, system, ws
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.first_aid_rag import sync_first_aid_sources_to_db

WEB_DIR = Path(__file__).resolve().parents[2] / "web"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Sync approved first-aid corpus metadata on startup (non-fatal if DB not migrated yet)
    try:
        with SessionLocal() as db:
            sync_first_aid_sources_to_db(db)
    except Exception:
        pass
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "RESCUE360 — Intelligent Emergency Response & Rescue Platform. "
            "REST + WebSocket API covering Auth/RBAC, SOS with idempotency, atomic responder dispatch, "
            "live tracking, family contacts, transparent rule-based classification, grounded first-aid AI, "
            "and admin analytics/audit logs."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(system.router)
    app.include_router(auth.router)
    app.include_router(emergencies.router)
    app.include_router(responders.router)
    app.include_router(family.router)
    app.include_router(ai.router)
    app.include_router(admin.router)
    app.include_router(ws.router)

    if WEB_DIR.exists():
        app.mount("/app", StaticFiles(directory=str(WEB_DIR), html=True), name="web-app")

    @app.get("/", include_in_schema=False)
    def root():
        if WEB_DIR.exists():
            return RedirectResponse(url="/app/")
        return {
            "service": settings.APP_NAME,
            "tagline": "Every Second Matters. Every Life Counts.",
            "version": "1.0.0",
            "docs": "/docs",
            "health": "/health",
        }

    @app.get("/api", tags=["System"])
    def api_info() -> dict:
        return {
            "service": settings.APP_NAME,
            "tagline": "Every Second Matters. Every Life Counts.",
            "version": "1.0.0",
            "docs": "/docs",
            "health": "/health",
            "web_app": "/app/",
        }

    return app


app = create_app()
