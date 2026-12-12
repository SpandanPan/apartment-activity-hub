import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import admin, ai, auth, batches, children, classes, coaches, comms, payments
from app.config import get_settings

logging.basicConfig(level=logging.INFO)
settings = get_settings()

async def _reminder_loop(minutes: int):
    from app.database import SessionLocal
    from app.services.reminders import run

    while True:
        await asyncio.sleep(minutes * 60)
        try:
            with SessionLocal() as db:
                result = await asyncio.to_thread(run, db)
            logging.getLogger("reminders").info("Reminder sweep: %s", result)
        except Exception:  # noqa: BLE001 - keep the loop alive
            logging.getLogger("reminders").exception("Reminder sweep failed")


@asynccontextmanager
async def lifespan(_app):
    task = asyncio.create_task(_reminder_loop(settings.reminder_interval_minutes)) if settings.reminder_interval_minutes > 0 else None
    yield
    if task:
        task.cancel()


app = FastAPI(
    lifespan=lifespan,
    title=settings.app_name,
    version="0.1.0",
    description=(
        "Single source of truth for children's activities in residential communities: "
        "batches, attendance, a proper fee ledger, UPI-screenshot intake and grounded AI assistants."
    ),
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

for r in (batches.invites, auth.router, admin.router, children.router, children.family, coaches.router, batches.router,
          classes.router, payments.router, comms.router, ai.router):
    app.include_router(r, prefix=settings.api_prefix)


@app.get(f"{settings.api_prefix}/meta", tags=["meta"])
def meta():
    """Public app settings the web app needs (support contact)."""
    return {"support_email": settings.support_email, "app_name": settings.app_name}


@app.get("/health", tags=["meta"])
def health():
    from app.ai.llm import llm_enabled
    from app.ai.ocr import get_ocr_engine

    return {"status": "ok", "ocr_engine": get_ocr_engine().name, "llm_enabled": llm_enabled()}


# Demo web app (parent + coach). Mounted last so /api, /docs and /health win.
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
