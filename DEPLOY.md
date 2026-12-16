# Deploy MotoGear Finder

## Architecture

| Piece | Host | Why |
| --- | --- | --- |
| Next.js frontend | **Vercel** | Fits Vercel perfectly |
| FastAPI + SQLite + scheduler | **Railway / Render / Fly** | Needs a long-running server + disk; not a good Vercel fit |

The Vercel site will call your public API via `NEXT_PUBLIC_API_URL`.

## 1. Deploy the API on Render (recommended path)

### Prerequisites

1. Push this project to **GitHub** (Render deploys from Git).
2. Create a free account at [render.com](https://render.com).

### Option A — Web Service (manual)

1. Render dashboard → **New** → **Web Service** → connect the GitHub repo.
2. Settings:
   - **Root Directory:** `backend`
   - **Runtime:** Docker
   - **Dockerfile path:** `./Dockerfile`
   - **Health Check Path:** `/health`
3. Add a **Disk** (needed so SQLite survives restarts):
   - Name: `motogear-data`
   - Mount path: `/var/data`
   - Size: 1 GB (Starter plan or higher — free instances are ephemeral)
4. Environment variables:

| Key | Value |
| --- | --- |
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `DATABASE_URL` | `sqlite:////var/data/motogear.db` |
| `CORS_ORIGINS` | `https://motogear-finder.vercel.app,http://localhost:3000` |
| `ADMIN_USERNAME` | `admin` |
| `ADMIN_PASSWORD` | *(strong password)* |
| `ADMIN_SECRET_KEY` | *(long random string)* |

5. Deploy. Your API URL will look like:  
   `https://motogear-api.onrender.com`
6. Open `/health` — should return `{"status":"ok",...}`.

### Option B — Blueprint

Use `backend/render.yaml`: New → **Blueprint** → select the repo (rootDir is set to `backend`).

### Point Vercel at Render

```powershell
cd frontend
npx vercel env rm NEXT_PUBLIC_API_URL production
npx vercel env add NEXT_PUBLIC_API_URL production
# paste: https://YOUR-SERVICE.onrender.com  (no trailing slash)
npx vercel --prod
```

### Railway alternative

1. Create a Railway project from `backend/` (Dockerfile included).
2. Same env vars as above; volume mount `/var/data` (or `/app/data` with matching `DATABASE_URL`).
3. Public URL e.g. `https://motogear-api.up.railway.app`.

## 2. Deploy the frontend (Vercel)

### Option A — Vercel dashboard

1. Push this repo to GitHub.
2. [vercel.com/new](https://vercel.com/new) → import the repo.
3. **Root Directory:** `frontend`
4. Environment variable:
   - `NEXT_PUBLIC_API_URL` = `https://your-api-host` (no trailing slash)
5. Deploy.

### Option B — CLI

```powershell
cd frontend
npx vercel login
npx vercel
# set NEXT_PUBLIC_API_URL in the prompt / dashboard, then:
npx vercel --prod
```

## 3. Wire CORS

After you know the Vercel URL, update the API:

```
CORS_ORIGINS=https://your-app.vercel.app,https://your-app-git-main.vercel.app
```

Redeploy / restart the API.

## Notes

- Live scrape from a cloud IP may get blocked more often than from home.
- Change admin credentials before the API is public.
- Affiliate tags can be set on the API host via env.
