# Deploying the Bot to Railway

## Why deploy?

Your local network blocks `api.telegram.org`, which is why `/start` doesn't get a
response when you run the bot at home. Railway's network has full access to
Telegram, Groq, and every other API the bot needs — so once deployed, the bot
runs 24/7 without needing a VPN.

---

## Pre-flight checklist

Already configured in this repo:

- ✅ `Procfile` — start command
- ✅ `railway.toml` — health check on `/healthz`, restart policy
- ✅ `nixpacks.toml` — Python 3.12 (Groq SDK breaks on 3.14)
- ✅ `runtime.txt` — secondary version pin
- ✅ `requirements.txt` — all dependencies
- ✅ `.gitignore` — excludes local SQLite, `.env`, debug HTML

---

## Step-by-step deployment

### 1. Commit and push

```powershell
cd C:\Users\USER\OneDrive\Desktop\task3\python-dashboard
git add Procfile railway.toml nixpacks.toml runtime.txt requirements.txt .gitignore main.py DEPLOY.md
git add bot.py scheduler.py alembic.ini alembic src
git commit -m "Bot: Railway deployment config + topic classifier"
git push origin master
```

> If `git push` fails with "remote not configured", create a new GitHub repo and:
> ```powershell
> git remote add origin https://github.com/<your-username>/<repo>.git
> git push -u origin master
> ```

### 2. Create a new Railway service

1. Open https://railway.app/new
2. Select **Deploy from GitHub repo**
3. Pick the repo
4. After it imports, go to **Service → Settings**
5. Under **Source**, set **Root Directory** to `python-dashboard`
6. Save — this triggers the first build

### 3. Set environment variables

Go to **Service → Variables** and add (only `BOT_TOKEN` is strictly required;
the rest are optional but enable more news sources):

| Variable | Required? | Where to get |
|---|---|---|
| `BOT_TOKEN` | **Yes** | From [@BotFather](https://t.me/BotFather) on Telegram |
| `GROQ_API_KEY` | Optional | https://console.groq.com (for AI rewrites) |
| `THE_NEWS_API_KEY` | Optional | https://www.thenewsapi.com |
| `NEWSDATA_API_KEY` | Optional | https://newsdata.io |
| `CURRENTS_API_KEY` | Optional | https://currentsapi.services |
| `GNEWS_API_KEY` | Optional | https://gnews.io |
| `MEDIASTACK_API_KEY` | Optional | https://mediastack.com |
| `TWITTER_BEARER_TOKEN` | Optional | https://developer.x.com (paid tier) |
| `LOG_LEVEL` | Optional | `INFO` (default) or `DEBUG` |

> **You can copy these from your local `.env` file directly.**

### 4. Add a persistent volume (recommended)

The bot uses SQLite at `bot.db`. Without persistence, every redeploy wipes
review history, sources, and channels.

1. **Service → Volumes → New Volume**
2. Mount path: `/data`
3. Add env var: `DB_PATH=/data/bot.db`

Read `@/C:/Users/USER/OneDrive/Desktop/task3/python-dashboard/src/db.py` to
confirm `DB_PATH` is honored.

### 5. Verify

After build finishes (~3 min):

1. Open the Railway-provided URL — it should return:
   ```json
   {"app": "iran-news-bot", "status": "running"}
   ```
2. The healthz endpoint:
   ```
   https://<your-app>.up.railway.app/healthz
   → {"status": "ok"}
   ```
3. Open Telegram, message your bot `/start` — you should get the main menu.

### 6. Tail the logs

In Railway: **Service → Deployments → View Logs**

You should see:
```
Database initialised
Bot started: @YourBotName (DisplayName)
Bot polling started
Scheduler started — fetching every 5 minutes
```

If you see `Failed to initialise bot: HTTP Client says - Request timeout error`,
the `BOT_TOKEN` is wrong. If you see `BOT_TOKEN not set`, set it in Variables.

---

## Troubleshooting

### Build fails with "groq import error"
Verify `nixpacks.toml` is at `python-dashboard/` root. Railway should pick it up
automatically since you set the Root Directory to `python-dashboard`.

### Healthcheck fails
The first boot can take 30-60s as the bot polls Telegram. If healthcheck still
fails after that, increase `healthcheckTimeout` in `railway.toml`:

```toml
healthcheckTimeout = 60
```

### `/start` works but no news arrives
The scheduler runs every 5 min by default. To fetch immediately, restart the
service. To change the interval, use **Settings → Scheduler Interval** in the
bot.

### Twitter scraping returns nothing
Twitter blocks most cloud IPs. If you need Twitter content, set
`TWITTER_BEARER_TOKEN` (paid X API) or rely on the news APIs which already cover
~100 outlets.

---

## Costs

Railway's free tier ($5/mo credit) is enough for this bot. The bot uses ~256MB
RAM and the news fetch is the heaviest operation (~5-10s every 5 min).

---

## Rollback

If a deploy breaks, **Railway → Deployments → previous → Redeploy** restores the
last working build instantly.
