# 🚀 Deployment Plan — Zomato AI Restaurant Recommendation System

> **Backend** → [Railway](https://railway.app) (FastAPI + Python 3.11)
> **Frontend** → [Vercel](https://vercel.com) (Next.js 16)

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Pre-Deployment Checklist](#2-pre-deployment-checklist)
3. [Backend Deployment — Railway](#3-backend-deployment--railway)
4. [Frontend Deployment — Vercel](#4-frontend-deployment--vercel)
5. [Environment Variables Reference](#5-environment-variables-reference)
6. [Post-Deployment Verification](#6-post-deployment-verification)
7. [Troubleshooting](#7-troubleshooting)
8. [Cost Estimates](#8-cost-estimates)

---

## 1. Architecture Overview

```
┌─────────────────────┐        HTTPS         ┌─────────────────────┐
│                     │  ──────────────────▶  │                     │
│   Vercel (Frontend) │                       │  Railway (Backend)  │
│   Next.js 16        │  ◀──────────────────  │  FastAPI + Uvicorn  │
│                     │      JSON API         │  Python 3.11        │
└─────────────────────┘                       └─────────────────────┘
        │                                              │
        │                                              │
   NEXT_PUBLIC_API_URL                          GROQ_API_KEY
   (env variable)                               restaurants.parquet
                                                (bundled in repo)
```

**API Endpoints exposed by backend:**

| Method | Path                   | Description                        |
|--------|------------------------|------------------------------------|
| POST   | `/api/recommendations` | Generate AI restaurant picks       |
| GET    | `/api/health`          | Health check & dataset status      |
| GET    | `/api/locations`       | Distinct locations for autocomplete|
| GET    | `/api/cuisines`        | Distinct cuisines for dropdowns    |
| GET    | `/docs`                | Swagger UI (auto-generated)        |

---

## 2. Pre-Deployment Checklist

- [ ] Push the latest code to a **GitHub repository** (Railway & Vercel both deploy from Git)
- [ ] Ensure `data/processed/restaurants.parquet` is **tracked in Git** (remove it from `.gitignore` — see [Section 3.1](#31-prepare-the-data-file))
- [ ] Have your **Groq API key** ready (`gsk_...`)
- [ ] Create accounts on [Railway](https://railway.app) and [Vercel](https://vercel.com) (both have free tiers)

---

## 3. Backend Deployment — Railway

### 3.1. Prepare the Data File

The `.gitignore` currently excludes `data/processed/*`. Since Railway deploys from your Git repo, the parquet file **must be committed**.

**Option A — Commit the file (Recommended for files < 5 MB):**

Your `restaurants.parquet` is ~1.5 MB, so this is fine.

```bash
# Remove the gitignore rule for processed data
# In .gitignore, comment out or remove these lines:
#   data/processed/*
#   !data/processed/.gitkeep

# Then force-add and commit
git add -f data/processed/restaurants.parquet
git commit -m "chore: include parquet file for deployment"
```

**Option B — Run ETL on startup (for larger datasets):**

Add a `railway.json` that runs ETL before starting the server. See the build command in Step 3.3.

---

### 3.2. Create Required Config Files

#### `Procfile` (project root)

```
web: uvicorn src.main:app --host 0.0.0.0 --port $PORT
```

> Railway injects the `$PORT` env variable automatically. You **must** bind to `0.0.0.0`.

#### `runtime.txt` (project root)

```
python-3.11.12
```

#### `nixpacks.toml` (project root — alternative to Procfile)

Railway uses Nixpacks by default. This file gives you more control:

```toml
[phases.setup]
nixPkgs = ["python311"]

[phases.install]
cmds = ["pip install -r requirements.txt"]

[start]
cmd = "uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-8000}"
```

> **Choose either** `Procfile` or `nixpacks.toml` — not both. `nixpacks.toml` is recommended for Railway.

---

### 3.3. Deploy to Railway

1. Go to [railway.app](https://railway.app) and sign in with GitHub.
2. Click **"New Project"** → **"Deploy from GitHub Repo"**.
3. Select your Zomato repository.
4. Railway will auto-detect Python and install dependencies from `requirements.txt`.
5. **Set the root directory** to `/` (project root) since `requirements.txt` and `src/` are at the root level.

#### Configure Environment Variables

In the Railway dashboard → **Variables** tab, add:

| Variable          | Value                           |
|-------------------|---------------------------------|
| `GROQ_API_KEY`    | `gsk_your_actual_key_here`      |
| `GROQ_MODEL`      | `llama-3.3-70b-versatile`       |
| `DATA_PATH`       | `data/processed/restaurants.parquet` |
| `MAX_CANDIDATES`  | `20`                            |
| `TOP_N_DEFAULT`   | `5`                             |
| `LOG_LEVEL`       | `INFO`                          |

> ⚠️ **Do NOT commit your `.env` file**. Railway injects environment variables at runtime.

6. Click **Deploy**. Railway will build and start the server.
7. Go to **Settings** → **Networking** → **Generate Domain** to get your public URL (e.g., `https://zomato-api-production.up.railway.app`).

---

### 3.4. Update CORS (if needed)

Your backend currently allows all origins (`allow_origins=["*"]`), which works for development. For production, consider restricting it to your Vercel domain:

```python
# src/main.py — update the CORS middleware
application.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://your-app.vercel.app",
        "http://localhost:3000",  # local dev
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## 4. Frontend Deployment — Vercel

### 4.1. Update the API Base URL

The frontend currently hardcodes `http://localhost:8000` in `frontend/src/lib/api.js`. Update it to use an environment variable:

```javascript
// frontend/src/lib/api.js — Line 2
const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
```

> `NEXT_PUBLIC_` prefix is **required** by Next.js to expose env vars to the browser.

---

### 4.2. Update `next.config.mjs` (Optional — API Rewrites)

To avoid CORS issues entirely, you can proxy API calls through Vercel:

```javascript
/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: `${process.env.NEXT_PUBLIC_API_URL}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
```

With rewrites, the frontend calls `/api/recommendations` (same origin), and Vercel proxies it to Railway. This eliminates CORS entirely.

---

### 4.3. Deploy to Vercel

1. Go to [vercel.com](https://vercel.com) and sign in with GitHub.
2. Click **"Add New Project"** → Import your Zomato repository.
3. **Configure the project:**

   | Setting               | Value                          |
   |-----------------------|--------------------------------|
   | **Framework Preset**  | Next.js (auto-detected)        |
   | **Root Directory**    | `frontend`                     |
   | **Build Command**     | `next build` (default)         |
   | **Output Directory**  | `.next` (default)              |
   | **Install Command**   | `npm install` (default)        |

4. **Set Environment Variables:**

   | Variable               | Value                                              |
   |------------------------|----------------------------------------------------|
   | `NEXT_PUBLIC_API_URL`  | `https://your-railway-app.up.railway.app`           |

   > Replace with your actual Railway domain from Step 3.3.

5. Click **Deploy**.

---

### 4.4. Custom Domain (Optional)

In the Vercel dashboard → **Settings** → **Domains**:

1. Add your custom domain (e.g., `zomato-ai.yourdomain.com`).
2. Vercel will provide DNS records to add at your registrar.
3. SSL is automatic via Let's Encrypt.

---

## 5. Environment Variables Reference

### Backend (Railway)

| Variable         | Required | Default                                | Description                     |
|------------------|----------|----------------------------------------|---------------------------------|
| `GROQ_API_KEY`   | ✅ Yes   | —                                      | Groq API key for LLM calls     |
| `GROQ_MODEL`     | No       | `llama-3.3-70b-versatile`              | Groq model identifier          |
| `DATA_PATH`      | No       | `data/processed/restaurants.parquet`   | Path to the Parquet dataset     |
| `MAX_CANDIDATES` | No       | `20`                                   | Max filter results for LLM     |
| `TOP_N_DEFAULT`  | No       | `5`                                    | Default number of results       |
| `LOG_LEVEL`      | No       | `INFO`                                 | Logging verbosity               |
| `PORT`           | Auto     | Injected by Railway                    | Server port (do not set manually)|

### Frontend (Vercel)

| Variable              | Required | Default                  | Description                     |
|-----------------------|----------|--------------------------|---------------------------------|
| `NEXT_PUBLIC_API_URL` | ✅ Yes   | `http://localhost:8000`  | Backend API base URL            |

---

## 6. Post-Deployment Verification

### 6.1. Backend Health Check

```bash
# Replace with your Railway URL
curl https://your-railway-app.up.railway.app/api/health
```

**Expected response:**

```json
{
  "status": "ok",
  "dataset_loaded": true,
  "restaurant_count": 51717,
  "version": "0.1.0"
}
```

### 6.2. Test the Recommendation Endpoint

```bash
curl -X POST https://your-railway-app.up.railway.app/api/recommendations \
  -H "Content-Type: application/json" \
  -d '{
    "location": "Bangalore",
    "budget": "medium",
    "cuisine": "North Indian",
    "top_n": 3
  }'
```

### 6.3. Swagger Docs

Visit `https://your-railway-app.up.railway.app/docs` to access the interactive API documentation.

### 6.4. Frontend

1. Visit your Vercel URL (e.g., `https://your-app.vercel.app`).
2. Enter a location, select cuisine & budget.
3. Confirm that recommendations load from the **live backend** (not mock data).
4. Open browser DevTools → Network tab to verify API calls go to Railway.

---

## 7. Troubleshooting

### Backend (Railway)

| Issue | Cause | Fix |
|-------|-------|-----|
| `ModuleNotFoundError` | Missing dependency | Ensure all deps are in `requirements.txt` |
| `FileNotFoundError: restaurants.parquet` | Data file not committed | See [Section 3.1](#31-prepare-the-data-file) |
| App crashes on startup | Port binding issue | Ensure `--host 0.0.0.0 --port $PORT` |
| `503 Service Unavailable` | Dataset not loaded | Check Railway logs; run ETL if needed |
| Slow cold starts | Free tier spin-down | Upgrade to paid plan or add health check ping |

### Frontend (Vercel)

| Issue | Cause | Fix |
|-------|-------|-----|
| Mock data showing instead of real | `NEXT_PUBLIC_API_URL` not set | Add env var in Vercel dashboard & redeploy |
| CORS errors in console | Backend restricts origins | Update `allow_origins` in `main.py` or use rewrites |
| Build fails | Root directory wrong | Set root directory to `frontend` in Vercel |
| API calls timing out | Railway cold start | First request after idle takes ~10s; add retry logic |

---

## 8. Cost Estimates

### Railway (Backend)

| Plan       | Included                       | Price            |
|------------|--------------------------------|------------------|
| **Trial**  | $5 free credit, no card needed | Free             |
| **Hobby**  | $5/month + usage-based         | ~$5–10/month     |
| **Pro**    | Team features, priority        | $20/month + usage|

> For this project (~1.5 MB data, lightweight API), the **Hobby plan** is sufficient.

### Vercel (Frontend)

| Plan       | Included                                 | Price     |
|------------|------------------------------------------|-----------|
| **Hobby**  | 100 GB bandwidth, serverless functions   | Free      |
| **Pro**    | More bandwidth, analytics, team features | $20/month |

> The **Hobby (Free) plan** is more than enough for this project.

---

## Summary of Files to Create / Modify

| File | Action | Purpose |
|------|--------|---------|
| `Procfile` or `nixpacks.toml` | **CREATE** | Railway start command |
| `runtime.txt` | **CREATE** | Pin Python version |
| `.gitignore` | **MODIFY** | Allow `restaurants.parquet` to be committed |
| `frontend/src/lib/api.js` | **MODIFY** | Use `NEXT_PUBLIC_API_URL` env var |
| `frontend/next.config.mjs` | **MODIFY** (optional) | Add API rewrites to avoid CORS |
| `src/main.py` | **MODIFY** (optional) | Restrict CORS origins for production |

---

> **Next Steps:** Once you're ready to proceed, I can create all the config files (`Procfile`, `runtime.txt`, `nixpacks.toml`) and apply the code changes to `api.js` and `next.config.mjs` for you. Just say the word! 🎯
