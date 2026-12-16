"""APScheduler setup for periodic collection and FX refresh."""

from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select

from app.database import SessionLocal
from app.models.collection import CollectionJob
from app.models.retailer import Retailer
from app.services.collection import run_collection_job
from app.services.currency import refresh_rates

logger = logging.getLogger(__name__)
scheduler = BackgroundScheduler()

# Popular gear queries used to seed comparison cache overnight.
DEAL_SEED_QUERIES = (
    "arai helmet",
    "shoei nxr2",
    "alpinestars gp plus",
    "dainese jacket",
    "agv pista",
)

# Retailers with working public search/collection paths.
SCHEDULED_COLLECT_SLUGS = (
    "sportsbikeshop",
    "motoheaven",
    "peter-stevens",
    "mcas",
    "adventure-moto",
    "jtr",
    "mxstore",
)


def _scheduled_fx_refresh() -> None:
    db = SessionLocal()
    try:
        refresh_rates(db)
        logger.info("Scheduled FX refresh completed")
    except Exception:  # noqa: BLE001
        logger.exception("Scheduled FX refresh failed")
    finally:
        db.close()


def _scheduled_deal_collect() -> None:
    """Pull priced offers from permitted retailers so Best Deals stays fresh."""
    db = SessionLocal()
    try:
        running = db.scalar(
            select(CollectionJob).where(CollectionJob.status == "running")
        )
        if running:
            logger.info("Skipping scheduled deal collect; job %s running", running.id)
            return

        retailers = list(
            db.scalars(
                select(Retailer).where(
                    Retailer.enabled.is_(True),
                    Retailer.slug.in_(SCHEDULED_COLLECT_SLUGS),
                )
            ).all()
        )
        if not retailers:
            return

        for query in DEAL_SEED_QUERIES:
            for retailer in retailers:
                if retailer.adapter_key == "search_link":
                    continue
                job = CollectionJob(
                    retailer_id=retailer.id,
                    job_type="scheduled_collect",
                    status="pending",
                    query=query,
                )
                db.add(job)
                db.commit()
                db.refresh(job)
                try:
                    run_collection_job(db, job.id, max_items=12)
                except Exception:  # noqa: BLE001
                    logger.exception(
                        "Scheduled collect failed for %s / %s",
                        retailer.slug,
                        query,
                    )
    except Exception:  # noqa: BLE001
        logger.exception("Scheduled deal collect failed")
    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler:
    if scheduler.running:
        return scheduler
    scheduler.add_job(
        _scheduled_fx_refresh,
        CronTrigger(hour="*/12"),
        id="fx_refresh",
        replace_existing=True,
    )
    # Nightly multi-retailer seed so comparison / best deals have priced stock.
    scheduler.add_job(
        _scheduled_deal_collect,
        CronTrigger(hour=3, minute=30),
        id="deal_collect",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("APScheduler started")
    return scheduler


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
