"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, affiliate, deals, history, refresh, retailers, search, user_data
from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.db_migrate import ensure_sqlite_columns
from app.jobs.scheduler import start_scheduler, stop_scheduler
from app.retailers.registry import seed_retailers
from app.services.currency import ensure_rates
from app.services.pricing import backfill_delivered_prices
from app.services.search import ensure_fts

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("motogear")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Create tables (Alembic also supported; this keeps first-run simple)
    Base.metadata.create_all(bind=engine)
    ensure_sqlite_columns(engine)
    db = SessionLocal()
    try:
        seed_retailers(db)
        ensure_fts(db)
        ensure_rates(db)
        updated = backfill_delivered_prices(db)
        if updated:
            logger.info("Backfilled delivered prices on %s listings", updated)
    finally:
        db.close()
    start_scheduler()
    logger.info("MotoGear Finder API ready")
    yield
    stop_scheduler()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

prefix = settings.api_prefix
app.include_router(search.router, prefix=prefix)
app.include_router(affiliate.router, prefix=prefix)
app.include_router(retailers.router, prefix=prefix)
app.include_router(deals.router, prefix=prefix)
app.include_router(history.router, prefix=prefix)
app.include_router(user_data.router, prefix=prefix)
app.include_router(refresh.router, prefix=prefix)
app.include_router(admin.router, prefix=prefix)


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name}


@app.get("/")
def root():
    return {
        "app": settings.app_name,
        "message": "Search once. Compare prices everywhere. Buy for less.",
        "docs": "/docs",
        "api": prefix,
    }
