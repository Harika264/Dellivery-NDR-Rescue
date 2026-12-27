from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.pii import install_pii_log_filter
from app.services.dataset_seed import seed_from_pack
from app.services.reminders import reminder_loop
from app.routers import brands
from app.routers import auth, chat, eval as eval_router, ops, webhooks
from app.services.seed import seed_demo_shipments, seed_users

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
install_pii_log_filter()
logger = logging.getLogger("app.main")

if settings.APP_ENV == "production" and (
    len(settings.APP_SECRET_KEY) < 32 or settings.APP_SECRET_KEY.startswith(("dev-only", "change-this"))
):
    raise RuntimeError("Set APP_SECRET_KEY to a random value of at least 32 characters in production")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_users(db)
        if settings.SEED_DEMO_DATA and not await seed_from_pack(db):
            seed_demo_shipments(db)
    finally:
        db.close()
    logger.info(
        "Started %s (env=%s, eval_endpoints=%s, tms_key_configured=%s, gemini_configured=%s)",
        settings.APP_NAME,
        settings.APP_ENV,
        settings.ENABLE_EVAL_ENDPOINTS,
        bool(settings.TMS_API_KEY),
        bool(settings.GEMINI_API_KEY),
    )
    reminders = asyncio.create_task(reminder_loop())
    yield
    reminders.cancel()


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="AI-powered multilingual COD NDR rescue platform with idempotent Dellivery TMS integration.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(brands.router)
app.include_router(ops.router)
app.include_router(chat.router)
app.include_router(webhooks.router)
app.include_router(eval_router.router)


@app.get("/api/health")
def health() -> dict:
    s = get_settings()
    return {
        "status": "ok",
        "app": s.APP_NAME,
        "env": s.APP_ENV,
        "eval_endpoints_enabled": s.ENABLE_EVAL_ENDPOINTS,
        "tms_configured": bool(s.TMS_API_KEY),
        "gemini_configured": bool(s.GEMINI_API_KEY),
    }
