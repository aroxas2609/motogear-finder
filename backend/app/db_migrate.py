"""Lightweight SQLite column ensures for iterative local deploys."""

from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)


def ensure_sqlite_columns(engine: Engine) -> None:
    if engine.dialect.name != "sqlite":
        return

    alters = [
        (
            "retailer_listings",
            "shipping_estimated",
            "ALTER TABLE retailer_listings ADD COLUMN shipping_estimated BOOLEAN NOT NULL DEFAULT 0",
        ),
        (
            "retailer_listings",
            "shipping_note",
            "ALTER TABLE retailer_listings ADD COLUMN shipping_note VARCHAR(256)",
        ),
    ]

    with engine.begin() as conn:
        for table, column, ddl in alters:
            rows = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
            existing = {r[1] for r in rows}
            if column in existing:
                continue
            conn.execute(text(ddl))
            logger.info("Added column %s.%s", table, column)
