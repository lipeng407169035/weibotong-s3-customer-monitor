"""FastAPI application entrypoint with APScheduler background jobs and static SPA hosting."""
from contextlib import asynccontextmanager
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.models.entities import Project
from app.services.sync_orchestrator import run_full_monitoring_cycle, seed_initial_data
from app.services.wecom_notifier import WeComNotifier

scheduler = BackgroundScheduler(timezone=get_settings().timezone)


def _scheduled_sync_job():
    db = SessionLocal()
    try:
        run_full_monitoring_cycle(db, send_alerts=True)
    finally:
        db.close()


def _scheduled_monday_heartbeat():
    db = SessionLocal()
    try:
        count = db.query(Project).count()
        WeComNotifier().send_monday_heartbeat(db, monitored_count=count, new_alerts_count=0)
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_initial_data(db)
        if db.query(Project).count() == 0:
            run_full_monitoring_cycle(db, send_alerts=True)
    finally:
        db.close()

    settings = get_settings()
    if settings.scheduler_enabled and not scheduler.running:
        scheduler.add_job(_scheduled_sync_job, "cron", hour="8,14", minute="0", id="daily_s3_sync", replace_existing=True)
        scheduler.add_job(
            _scheduled_monday_heartbeat,
            "cron",
            day_of_week="mon",
            hour="8",
            minute="30",
            id="monday_heartbeat",
            replace_existing=True,
        )
        scheduler.start()
    yield
    if scheduler.running:
        scheduler.shutdown(wait=False)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)

    # Serve built React SPA if present (single-port preview or standalone deployment)
    dist_dir = (Path(__file__).resolve().parents[2] / "frontend" / "dist").resolve()
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str):
            candidate = dist_dir / full_path
            if full_path and candidate.exists() and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
