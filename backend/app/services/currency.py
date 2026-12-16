"""Free currency conversion using Frankfurter (ECB rates, no API key)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.exchange_rate import ExchangeRate

logger = logging.getLogger(__name__)
settings = get_settings()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_rate(db: Session, base: str, quote: str = "AUD") -> ExchangeRate | None:
    base = base.upper()
    quote = quote.upper()
    if base == quote:
        return ExchangeRate(
            base_currency=base,
            quote_currency=quote,
            rate=Decimal("1"),
            source="identity",
            rate_date=_utcnow().date().isoformat(),
            fetched_at=_utcnow(),
            is_stale=False,
        )
    return db.scalar(
        select(ExchangeRate).where(
            ExchangeRate.base_currency == base,
            ExchangeRate.quote_currency == quote,
        )
    )


def convert_to_aud(db: Session, amount: Decimal | None, currency: str) -> tuple[Decimal | None, ExchangeRate | None]:
    if amount is None:
        return None, None
    currency = (currency or "AUD").upper()
    if currency == "AUD":
        return amount, get_rate(db, "AUD", "AUD")
    rate_row = get_rate(db, currency, "AUD")
    if rate_row is None:
        return None, None
    return (amount * rate_row.rate).quantize(Decimal("0.01")), rate_row


def refresh_rates(db: Session, bases: list[str] | None = None) -> list[ExchangeRate]:
    """Fetch latest rates into AUD from Frankfurter. Falls back to cached/stale."""
    bases = bases or ["USD", "EUR", "GBP", "NZD", "JPY"]
    updated: list[ExchangeRate] = []
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            for base in bases:
                if base.upper() == "AUD":
                    continue
                url = f"{settings.exchange_rate_url}?from={base.upper()}&to=AUD"
                response = client.get(url)
                response.raise_for_status()
                payload = response.json()
                rate = Decimal(str(payload["rates"]["AUD"]))
                row = get_rate(db, base, "AUD")
                if row is None:
                    row = ExchangeRate(
                        base_currency=base.upper(),
                        quote_currency="AUD",
                        rate=rate,
                        source="frankfurter",
                        rate_date=str(payload.get("date")),
                        fetched_at=_utcnow(),
                        is_stale=False,
                    )
                    db.add(row)
                else:
                    row.rate = rate
                    row.source = "frankfurter"
                    row.rate_date = str(payload.get("date"))
                    row.fetched_at = _utcnow()
                    row.is_stale = False
                updated.append(row)
        # identity
        aud = get_rate(db, "AUD", "AUD")
        if aud is None or getattr(aud, "id", None) is None:
            existing = db.scalar(
                select(ExchangeRate).where(
                    ExchangeRate.base_currency == "AUD",
                    ExchangeRate.quote_currency == "AUD",
                )
            )
            if existing is None:
                aud_row = ExchangeRate(
                    base_currency="AUD",
                    quote_currency="AUD",
                    rate=Decimal("1"),
                    source="identity",
                    rate_date=_utcnow().date().isoformat(),
                    fetched_at=_utcnow(),
                    is_stale=False,
                )
                db.add(aud_row)
                updated.append(aud_row)
        db.commit()
        for row in updated:
            db.refresh(row)
        return updated
    except Exception as exc:  # noqa: BLE001
        logger.warning("Exchange rate refresh failed: %s", exc)
        db.rollback()
        # mark existing as stale
        rows = list(db.scalars(select(ExchangeRate)).all())
        for row in rows:
            age = _utcnow() - (row.fetched_at.replace(tzinfo=timezone.utc) if row.fetched_at.tzinfo is None else row.fetched_at)
            if age > timedelta(hours=settings.exchange_rate_cache_hours):
                row.is_stale = True
        db.commit()
        return rows


def ensure_rates(db: Session) -> None:
    rows = list(db.scalars(select(ExchangeRate)).all())
    if not rows:
        refresh_rates(db)
        return
    newest = max(rows, key=lambda r: r.fetched_at)
    fetched = newest.fetched_at
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=timezone.utc)
    if _utcnow() - fetched > timedelta(hours=settings.exchange_rate_cache_hours):
        refresh_rates(db)
