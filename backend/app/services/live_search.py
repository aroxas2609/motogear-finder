"""Live search orchestration — fast parallel retailer queries."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.collection import CollectionJob, CollectionLog
from app.models.retailer import Retailer
from app.retailers.registry import build_search_links, get_adapter
from app.services.collection import persist_collection_result
from app.services.currency import ensure_rates
from app.services.search import rebuild_fts, search_products

logger = logging.getLogger(__name__)

# Live scrape set — more shops = more results; timeouts keep the slow ones from blocking.
LIVE_SCRAPE_SLUGS = (
    "sportsbikeshop",
    "motoheaven",
    "peter-stevens",
    "mcas",
    "adventure-moto",
    "jtr",
)

# Shops that hard-block automated clients (Cloudflare/CAPTCHA) — search links only.
SKIP_LIVE_SLUGS = frozenset(
    {
        "amx-superstores",  # Cloudflare 403
        "mxstore",
        "bikebiz",
        "motocard",
        "revzilla",
    }
)

LIVE_TIMEOUT_SECONDS = 10
MAX_LIVE_WORKERS = 6
MAX_LIVE_RETAILERS = 6


def start_live_search(
    db: Session,
    query: str,
    *,
    max_items_per_retailer: int = 12,
    retailer_slugs: list[str] | None = None,
) -> CollectionJob:
    query = (query or "").strip()
    if not query:
        raise ValueError("query is required for live search")

    job = CollectionJob(
        retailer_id=None,
        job_type="live_search",
        status="pending",
        query=query,
        progress_current=0,
        progress_total=0,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _log(db: Session, job_id: int, message: str, level: str = "info") -> None:
    db.add(CollectionLog(job_id=job_id, level=level, message=message))
    db.commit()


def _query_one_retailer(
    retailer_id: int,
    query: str,
    max_items: int,
) -> tuple[int, str, str, int, str]:
    """Returns (retailer_id, name, status, offer_count, message)."""
    db = SessionLocal()
    try:
        retailer = db.get(Retailer, retailer_id)
        if not retailer:
            return retailer_id, "unknown", "failed", 0, "Retailer missing"
        adapter = get_adapter(retailer)
        try:
            result = adapter.collect(query=query, max_items=max_items, fast=True)  # type: ignore[call-arg]
        except TypeError:
            result = adapter.collect(query=query, max_items=max_items)
        count = persist_collection_result(db, retailer, result)
        return retailer.id, retailer.name, result.status, count, result.message or ""
    except Exception as exc:  # noqa: BLE001
        logger.exception("Live retailer query failed id=%s", retailer_id)
        return retailer_id, str(retailer_id), "failed", 0, str(exc)
    finally:
        db.close()


def run_live_search_job(job_id: int, max_items_per_retailer: int = 12) -> None:
    db = SessionLocal()
    try:
        job = db.get(CollectionJob, job_id)
        if not job:
            return
        job.status = "running"
        job.started_at = datetime.now(timezone.utc)
        db.commit()
        _log(db, job_id, f"Live search started for '{job.query}'")
        ensure_rates(db)

        retailers = list(
            db.scalars(select(Retailer).where(Retailer.enabled.is_(True))).all()
        )

        by_slug = {r.slug: r for r in retailers}
        live_targets = []
        for slug in LIVE_SCRAPE_SLUGS:
            retailer = by_slug.get(slug)
            if not retailer or not retailer.enabled:
                continue
            if retailer.is_marketplace or retailer.slug in SKIP_LIVE_SLUGS:
                continue
            if retailer.adapter_key == "search_link":
                continue
            adapter = get_adapter(retailer)
            if adapter.supports_live_search or retailer.adapter_key in {
                "html_search",
                "sportsbikeshop",
            }:
                live_targets.append(retailer)
            if len(live_targets) >= MAX_LIVE_RETAILERS:
                break

        job.progress_total = max(len(live_targets), 1)
        db.commit()
        names = ", ".join(r.name for r in live_targets) or "none"
        _log(
            db,
            job_id,
            f"Live scrape capped to {len(live_targets)} shops ({names}); "
            f"others stay as search links.",
        )

        collected_total = 0
        completed = 0
        with ThreadPoolExecutor(max_workers=MAX_LIVE_WORKERS) as pool:
            futures = {
                pool.submit(
                    _query_one_retailer,
                    retailer.id,
                    job.query or "",
                    max_items_per_retailer,
                ): retailer
                for retailer in live_targets
            }
            try:
                for future in as_completed(futures, timeout=LIVE_TIMEOUT_SECONDS + 8):
                    retailer = futures[future]
                    try:
                        _rid, name, status, count, message = future.result(timeout=1)
                    except Exception as exc:  # noqa: BLE001
                        name = retailer.name
                        status = "timed_out"
                        count = 0
                        message = str(exc)
                    completed += 1
                    collected_total += count
                    short = (message[:100] + "…") if len(message) > 100 else message
                    _log(
                        db,
                        job_id,
                        f"{name}: {status} ({count} offers)"
                        + (f" — {short}" if short else ""),
                    )
                    job = db.get(CollectionJob, job_id)
                    if job:
                        job.progress_current = completed
                        job.items_collected = collected_total
                        db.commit()
            except TimeoutError:
                for future, retailer in futures.items():
                    if future.done():
                        continue
                    future.cancel()
                    completed += 1
                    _log(
                        db,
                        job_id,
                        f"{retailer.name}: timed_out (0 offers) — skipped to keep search fast",
                        level="warning",
                    )
                job = db.get(CollectionJob, job_id)
                if job:
                    job.progress_current = completed
                    job.items_collected = collected_total
                    db.commit()

        # Refresh FTS so newly scraped titles are searchable immediately.
        try:
            rebuild_fts(db)
        except Exception:  # noqa: BLE001
            logger.exception("FTS rebuild after live search failed")
        job = db.get(CollectionJob, job_id)
        if job:
            job.status = "completed"
            job.finished_at = datetime.now(timezone.utc)
            job.items_collected = collected_total
            job.progress_current = job.progress_total
            db.commit()
            _log(
                db,
                job_id,
                f"Live search finished. Collected {collected_total} offers from "
                f"{len(live_targets)} retailers in ≤{LIVE_TIMEOUT_SECONDS}s each.",
            )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Live search job %s failed", job_id)
        job = db.get(CollectionJob, job_id)
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
            _log(db, job_id, f"Failed: {exc}", level="error")
    finally:
        db.close()


def cached_search_snapshot(
    db: Session,
    query: str,
    *,
    sort: str = "relevance",
    page_size: int = 80,
) -> dict:
    """Last-good index results for a query — shown instantly before live refresh."""
    q = (query or "").strip()
    results = search_products(
        db,
        q=q,
        sort=sort or "relevance",
        page=1,
        page_size=page_size,
    )
    links = build_search_links(db, q) if q else []
    return {
        "results": results,
        "search_links": links,
        "live_retailers": list(LIVE_SCRAPE_SLUGS[:MAX_LIVE_RETAILERS]),
        "from_cache": True,
    }


def live_search_status(db: Session, job_id: int, *, sort: str = "relevance") -> dict:
    job = db.get(CollectionJob, job_id)
    if not job:
        return {"error": "not_found"}

    refreshing = job.status in {"pending", "running"}
    # Skip heavy search_links + logs while still scraping — poll stays cheap.
    links = [] if refreshing else (
        build_search_links(db, job.query or "") if job.query else []
    )
    results = (
        search_products(
            db,
            q=job.query or "",
            sort=sort or "relevance",
            page=1,
            page_size=80,
        )
        if job.query
        else None
    )

    logs = []
    if not refreshing:
        logs = list(
            db.scalars(
                select(CollectionLog)
                .where(CollectionLog.job_id == job_id)
                .order_by(CollectionLog.created_at.asc())
            ).all()
        )

    return {
        "id": job.id,
        "status": job.status,
        "query": job.query,
        "progress_current": job.progress_current,
        "progress_total": job.progress_total,
        "items_collected": job.items_collected,
        "error_message": job.error_message,
        "started_at": job.started_at,
        "finished_at": job.finished_at,
        "search_links": links,
        "results": results,
        "refreshing": refreshing,
        "live_retailers": list(LIVE_SCRAPE_SLUGS[:MAX_LIVE_RETAILERS]),
        "from_cache": False,
        "logs": [
            {"level": l.level, "message": l.message, "created_at": l.created_at}
            for l in logs
        ],
        "note": (
            "Cached matches show first. Live scrape refreshes a few fast shops; "
            "the rest stay as search links."
        ),
    }
