"""Initialise database, seed retailers, ensure FTS and FX rates."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.database import Base, SessionLocal, engine
from app.retailers.registry import seed_retailers
from app.services.currency import ensure_rates
from app.services.search import ensure_fts, rebuild_fts


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        created = seed_retailers(db)
        ensure_fts(db)
        ensure_rates(db)
        rebuild_fts(db)
        print(f"Database ready. Seeded {len(created)} new retailers.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
