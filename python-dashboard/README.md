# Python FastAPI Backend

Replaces the Next.js API routes. The existing Next.js frontend proxies all `/api/*` calls here.

## Setup

```bash
cd python-dashboard
python -m pip install -r requirements.txt
```

## Run

**Terminal 1 — Python backend:**
```bash
cd python-dashboard
python main.py
# Starts on http://127.0.0.1:8000
```

**Terminal 2 — Next.js frontend:**
```bash
cd ..   (back to task3 root)
npm run dev
# Starts on http://localhost:3000
# All /api/* calls are proxied to Python automatically
```

Open http://localhost:3000 — same frontend, Python backend.

## How the proxy works

`next.config.mjs` reads `PYTHON_API_URL=http://127.0.0.1:8000` from `.env.local`.  
When set, Next.js `beforeFiles` rewrites send every `/api/*` request to the Python server transparently.  
The frontend code is **completely unchanged**.

## API Routes

| Route | Method | Description |
|---|---|---|
| `/api/news` | GET | Aggregates from 6 news sources |
| `/api/translate` | POST | Translates via Lingva/MyMemory |
| `/api/rewrite` | POST | AI rewrite via Groq |
| `/api/twitter` | GET | Twitter/X scraper via twikit |
