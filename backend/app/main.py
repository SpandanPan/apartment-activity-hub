import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import admin, ai, auth, batches, children, classes, coaches, comms, payments
from app.config import get_settings

logging.basicConfig(level=logging.INFO)
settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "Single source of truth for children's activities in residential communities: "
        "batches, attendance, a proper fee ledger, UPI-screenshot intake and grounded AI assistants."
    ),
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

for r in (auth.router, admin.router, children.router, children.family, coaches.router, batches.router,
          classes.router, payments.router, comms.router, ai.router):
    app.include_router(r, prefix=settings.api_prefix)


@app.get("/health", tags=["meta"])
def health():
    from app.ai.llm import llm_enabled
    from app.ai.ocr import get_ocr_engine

    return {"status": "ok", "ocr_engine": get_ocr_engine().name, "llm_enabled": llm_enabled()}


# Demo web app (parent + coach). Mounted last so /api, /docs and /health win.
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
