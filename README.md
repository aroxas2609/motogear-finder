# MotoGear Finder

Search once. Compare prices everywhere. Buy for less.

A local-first motorcycle gear price comparison platform for Australian riders. Built with **Next.js**, **FastAPI**, **SQLite**, and free open-source tooling only — no paid APIs required.

## Features

- Local product database search (SQLite FTS5)
- Live price refresh for supported retailers (background jobs)
- Delivered-price comparison when shipping is known
- Currency conversion via free Frankfurter/ECB rates (cached locally)
- Product matching across retailers (GTIN/MPN/brand/model + fuzzy scoring)
- Best deals, price history charts, saved products, in-app alerts
- Protected admin dashboard for retailer/job management
- Marketplace search-link fallbacks (eBay, Amazon, Gumtree, Facebook)

## Requirements

- Python 3.11+ (tested on 3.13)
- Node.js 20+
- Windows, macOS, or Linux

## Quick start

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python scripts\init_db.py
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Or from the repo root:

```powershell
.\scripts\start-backend.ps1
```

API docs: http://127.0.0.1:8000/docs

### 2. Frontend

```powershell
cd frontend
npm install
copy .env.example .env.local
npx next dev -H 127.0.0.1 -p 3000
```

Or:

```powershell
.\scripts\start-frontend.ps1
```

App: http://127.0.0.1:3000

### Deploy to Vercel

The **frontend** deploys to Vercel; the **API** needs a separate host (Railway/Render/Fly). See [DEPLOY.md](./DEPLOY.md).

Quick Vercel CLI (from `frontend/`):

```powershell
cd frontend
npx vercel login
npx vercel
```

Set `NEXT_PUBLIC_API_URL` to your public API base URL (no trailing slash). Root Directory must be `frontend` if importing the whole monorepo in the Vercel dashboard.

### 3. Default admin credentials

Configured in `backend/.env`:

- Username: `admin`
- Password: `changeme`

**Change these before any public deployment.** The admin API requires a JWT bearer token.

## Initialise the database

```powershell
cd backend
.\.venv\Scripts\python scripts\init_db.py
```

This creates SQLite tables, seeds retailers, ensures the FTS5 index, and caches FX rates.

Alembic is configured under `backend/alembic/` for schema evolution (`alembic upgrade head`). First-run also calls `Base.metadata.create_all` on API startup.

## Configure retailer integrations

Retailers are seeded in `backend/app/retailers/registry.py` with:

| Field | Purpose |
| --- | --- |
| `adapter_key` | `search_link`, `sportsbikeshop`, or `json_feed` |
| `status` | `working` / `limited` / `search_link_only` / `temporarily_unavailable` / `not_configured` |
| `search_url_template` | Fallback retailer search URL |
| `enabled` | Admin can toggle |

Optional local feed importer: place a permitted public JSON feed at:

`backend/data/feeds/local_au_feed.json`

Then enable the `local-au-feed` retailer in Admin.

## Run collection jobs

### Via Admin UI

1. Open http://127.0.0.1:3000/admin
2. Sign in
3. Click **Collect Sportsbikeshop**

### Via script

```powershell
.\scripts\collect-sportsbikeshop.ps1
```

### Via API

```http
POST /api/v1/admin/login
POST /api/v1/admin/collections
{ "retailer_slug": "sportsbikeshop", "query": "helmet", "max_items": 15 }
```

APScheduler also runs a conservative overnight Sportsbikeshop collect and a 12-hourly FX refresh while the API process is running.

## Run tests

### Backend (Pytest)

```powershell
cd backend
.\.venv\Scripts\pytest -q
```

Or `.\scripts\run-tests.ps1`

Tests use **synthetic fixtures** labelled as test data (example.test URLs). They are never presented as live retailer prices in production views.

### Frontend e2e (Playwright)

```powershell
cd frontend
npm install -D @playwright/test
npx playwright install chromium
npx playwright test
```

Requires both servers running.

## Retailer integration status

Honest status as shipped. A retailer is only marked **working** after a successful tested collection in your environment.

| Retailer | Status | Notes |
| --- | --- | --- |
| Sportsbikeshop | **Working** (tested: sitemap + JSON-LD collection) | Product pages under `/motorcycle_parts/content_prod/`. Search paths disallowed by robots.txt — live keyword crawl is not used. Shipping to AU is usually unknown, so delivered totals stay unavailable until shipping is known. |
| Local AU Feed | `not_configured` / disabled | Optional JSON feed importer |
| AMX Superstores | Search-link only | No free public API identified |
| MCAS | Search-link only | |
| MXstore | Search-link only | |
| Bikebiz | Search-link only | |
| MotoHeaven | Search-link only | |
| Peter Stevens | Search-link only | |
| FC-Moto | Search-link only | robots.txt disallows search/detail paths |
| Motocard | Search-link only | |
| Chromeburner | Search-link only | robots.txt disallows Magento search/product view paths |
| RevZilla | Search-link only | |
| eBay Australia | Search-link only | Official APIs need free developer registration (optional, not required) |
| Amazon Australia | Search-link only | PA-API restricted |
| Gumtree Australia | Search-link only | |
| Facebook Marketplace | Search-link only | Login-walled |

## Known limitations

- This is **not** universal web coverage. Many shops only have search-link support.
- Shipping and import charges are **never invented**. Missing costs → “Total delivered price unavailable”.
- Live refresh only updates retailers/adapters that support it; others remain search links.
- Browser notifications work only while the app is open — no background push infrastructure.
- Product matching auto-merges only at high confidence (or strong brand+model identity). Uncertain matches stay separate / go to admin review.
- Used and new conditions are never merged into one variant.
- Collection respects robots.txt, rate limits, and does not bypass CAPTCHAs, login walls, or anti-bot systems.
- Sportsbikeshop collection quality depends on sitemap URL patterns and JSON-LD availability; failures degrade to search-link behaviour without breaking search.
- **Live search is the default** on the search page. It fans out across enabled non-marketplace retailers using permitted methods (HTML search pages, public Searchspring/Algolia storefront indexes, DuckDuckGo `site:` discovery + product JSON-LD). Shops that block automation (and marketplaces) still appear as search links. Matches are cached for comparison/history.
- “Cached only” mode still searches the local database without hitting retailers.
- Sportsbikeshop may return HTTP 429 if collected too quickly; the collector backs off and retries, but large jobs take time.

## Project layout

```
backend/          FastAPI + SQLAlchemy + Alembic + adapters + jobs
frontend/         Next.js App Router + Tailwind UI
scripts/          Local run helpers (PowerShell)
```

## Stack (free / open source)

- Next.js, TypeScript, Tailwind CSS
- FastAPI, SQLAlchemy, Alembic, SQLite FTS5
- HTTPX, BeautifulSoup, Playwright (available for permitted pages)
- APScheduler, RapidFuzz, Frankfurter FX, Recharts
- Pytest + Playwright tests

No paid scraping services, paid search, paid databases, or mandatory third-party accounts are required for local use.
