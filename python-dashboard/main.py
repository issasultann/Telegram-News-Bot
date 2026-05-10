"""Iran News Dashboard — Python/FastAPI backend (API only, proxied from Next.js)."""
import os
import asyncio
import logging
import re
import json
from contextlib import asynccontextmanager
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
import httpx
import groq as groq_sdk

load_dotenv()

logging_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, logging_level, logging.INFO),
                    format="%(asctime)s %(name)s %(levelname)s %(message)s")

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: init DB, start bot, start scheduler. Shutdown: stop both."""
    from src.db import init_db
    from bot import start_bot, stop_bot
    from scheduler import start_scheduler_async, stop_scheduler

    await init_db()
    logger.info("Database initialised")

    await start_bot()
    await start_scheduler_async()

    yield

    await stop_bot()
    stop_scheduler()
    logger.info("Shutdown complete")


app = FastAPI(title="Iran News Dashboard API", lifespan=lifespan)

# Allow Next.js (local dev + Railway deployment) to call this backend
FRONTEND_URL = os.getenv("FRONTEND_URL", "")
_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
if FRONTEND_URL:
    _origins.append(FRONTEND_URL)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Routes: Health check ─────────────────────────────────────────────────────
@app.get("/healthz")
async def healthz():
    """Fast liveness probe for Railway/Render. Returns instantly."""
    return {"status": "ok"}


@app.get("/")
async def root():
    """Root path returns minimal status. Useful for browser smoke-tests."""
    return {"app": "iran-news-bot", "status": "running"}


# ── Routes: API — News ───────────────────────────────────────────────────────
@app.get("/api/news")
async def api_news(
    topic: str = Query(default="Iran"),
    keywords: str = Query(default=""),
):
    from src.news import fetch_all_news
    try:
        data = await fetch_all_news(topic=topic, keywords=keywords)
        return JSONResponse(
            content=data,
            # Browser must revalidate every load — Python's in-memory cache (15min)
            # serves repeat hits in <50ms anyway, so failed responses never stick.
            headers={"Cache-Control": "no-store"},
        )
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


# ── Routes: API — Cache clear ───────────────────────────────────────────────
@app.get("/api/cache/clear")
async def api_cache_clear():
    from src.news import _cache
    from src.twitter_scraper import _scraper_cache
    _cache.clear()
    _scraper_cache.clear()
    return {"cleared": True}


# ── Routes: API — Twitter ────────────────────────────────────────────────────
@app.get("/api/twitter")
async def api_twitter(
    q: str = Query(default="Iran,Tehran,IRGC"),
    bearer_token: str = Query(default=""),
):
    from src.twitter_scraper import fetch_hashtags
    hashtags = [h.strip() for h in q.split(",") if h.strip()]
    try:
        data = await fetch_hashtags(hashtags, bearer_token=bearer_token.strip() or None)
        return JSONResponse(content=data)
    except Exception as e:
        return JSONResponse(content={"results": [], "error": str(e)}, status_code=500)


# ── Routes: API — Translate ──────────────────────────────────────────────────
LINGVA_INSTANCES = [
    "https://lingva.ml",
    "https://translate.plausibility.cloud",
    "https://lingva.tiekoetter.com",
    "https://lingva.pussthecat.org",
]

LANG_CODES: dict[str, str] = {
    "persian (farsi)": "fa", "persian/farsi": "fa", "persian": "fa", "farsi": "fa",
    "arabic": "ar", "english": "en", "french": "fr", "spanish": "es",
    "german": "de", "russian": "ru", "chinese": "zh", "turkish": "tr",
    "urdu": "ur", "hindi": "hi", "hebrew": "he", "japanese": "ja",
    "korean": "ko", "italian": "it", "portuguese": "pt",
}


def get_lang_code(name: str) -> str:
    return LANG_CODES.get(name.lower().strip(), name.lower()[:2])


async def translate_text_server(text: str, target_code: str) -> str:
    if not text.strip() or target_code == "en":
        return text
    chunk = text[:490]
    async with httpx.AsyncClient(timeout=10) as client:
        for instance in LINGVA_INSTANCES:
            try:
                url = f"{instance}/api/v1/en/{target_code}/{chunk}"
                r = await client.get(url)
                if r.status_code == 200:
                    data = r.json()
                    if data.get("translation") and data["translation"] != text:
                        return data["translation"]
            except Exception:
                continue
        # MyMemory fallback
        try:
            r = await client.get(
                "https://api.mymemory.translated.net/get",
                params={"q": chunk, "langpair": f"en|{target_code}"},
            )
            data = r.json()
            if str(data.get("responseStatus")) == "200":
                result = data.get("responseData", {}).get("translatedText", "")
                if result and not (result == result.upper() and len(result.replace(" ", "")) > 8):
                    return result
        except Exception:
            pass
    return text


class TranslateRequest(BaseModel):
    title: str = ""
    description: str = ""
    targetLanguage: str = "Persian (Farsi)"
    model: str = "llama-3.1-8b-instant"


@app.post("/api/translate")
async def api_translate(body: TranslateRequest):
    code = get_lang_code(body.targetLanguage)
    if code == "en":
        return {"title": body.title, "description": body.description}
    try:
        title_t, desc_t = await asyncio.gather(
            translate_text_server(body.title, code),
            translate_text_server(body.description, code),
        )
        return {"title": title_t or body.title, "description": desc_t or body.description}
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


# ── Routes: API — AI Rewrite ─────────────────────────────────────────────────
BUILTIN_REWRITE_PROMPT = (
    'You are a professional news editor AI. You will receive a JSON object with "title" and '
    '"description" fields, along with user instructions. Apply the user\'s instructions to rewrite '
    'both fields. Return ONLY a valid JSON object with exactly the same keys ("title" and '
    '"description"). No explanation or extra text outside the JSON.'
)

DEFAULT_AI_PROMPT = (
    "Rewrite this news article in a clear, concise, and neutral tone. "
    "Keep the key facts but make it easier to read."
)


class RewriteRequest(BaseModel):
    title: str = ""
    description: str = ""
    userPrompt: str = ""
    model: str = "llama-3.1-8b-instant"


@app.post("/api/rewrite")
async def api_rewrite(body: RewriteRequest):
    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key:
        return JSONResponse(content={"error": "GROQ_API_KEY not set"}, status_code=500)

    user_prompt = body.userPrompt.strip() or DEFAULT_AI_PROMPT
    input_json = f'{{"title": {body.title!r}, "description": {body.description!r}}}'

    try:
        client = groq_sdk.AsyncGroq(api_key=api_key)
        response = await client.chat.completions.create(
            model=body.model or "llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": BUILTIN_REWRITE_PROMPT},
                {"role": "user", "content": f'User instructions: "{user_prompt}"\n\nArticle:\n{input_json}'},
            ],
            max_tokens=1500,
            temperature=0.3,
        )
        raw = response.choices[0].message.content or "{}"
        match = re.search(r"\{[\s\S]*\}", raw)
        parsed = json.loads(match.group(0) if match else raw)
        return {
            "title": parsed.get("title", body.title),
            "description": parsed.get("description", body.description),
        }
    except Exception as e:
        msg = str(e)
        if "403" in msg or "Access denied" in msg:
            return JSONResponse(
                content={"error": "Groq API blocked on this network. Use a VPN for AI Rewrite."},
                status_code=403,
            )
        return JSONResponse(content={"error": msg}, status_code=500)


# ── Routes: API — Telegram publisher ─────────────────────────────────────────
class TelegramVerifyRequest(BaseModel):
    botToken: str = ""


class TelegramSendRequest(BaseModel):
    botToken: str = ""
    chatId: str = ""
    kind: str = "article"  # "article" | "tweet"
    item: dict = {}


class TelegramBatchRequest(BaseModel):
    botToken: str = ""
    chatId: str = ""
    kind: str = "article"
    items: list[dict] = []


@app.post("/api/telegram/me")
async def api_telegram_me(body: TelegramVerifyRequest):
    """Verify a bot token by calling Telegram's /getMe."""
    from src.telegram_publisher import get_me, TelegramError
    if not body.botToken.strip():
        return JSONResponse(content={"error": "bot token is required"}, status_code=400)
    try:
        bot = await get_me(body.botToken)
        return {"ok": True, "bot": bot}
    except TelegramError as e:
        return JSONResponse(content={"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse(content={"ok": False, "error": str(e)}, status_code=500)


class TelegramChatRequest(BaseModel):
    botToken: str = ""
    chatId: str = ""


@app.post("/api/telegram/get-chat")
async def api_telegram_get_chat(body: TelegramChatRequest):
    """Verify the bot can access a chat/channel and return its metadata."""
    from src.telegram_publisher import get_chat, TelegramError
    if not body.botToken.strip() or not body.chatId.strip():
        return JSONResponse(
            content={"ok": False, "error": "botToken and chatId are required"},
            status_code=400,
        )
    try:
        chat = await get_chat(body.botToken, body.chatId)
        return {"ok": True, "chat": chat}
    except TelegramError as e:
        return JSONResponse(content={"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse(content={"ok": False, "error": str(e)}, status_code=500)


@app.post("/api/telegram/send-test")
async def api_telegram_send_test(body: TelegramChatRequest):
    """Send a friendly test message to verify full setup."""
    from src.telegram_publisher import send_test_message, TelegramError
    if not body.botToken.strip() or not body.chatId.strip():
        return JSONResponse(
            content={"ok": False, "error": "botToken and chatId are required"},
            status_code=400,
        )
    try:
        result = await send_test_message(body.botToken, body.chatId)
        return {"ok": True, "result": {"messageId": result.get("message_id")}}
    except TelegramError as e:
        return JSONResponse(content={"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse(content={"ok": False, "error": str(e)}, status_code=500)


@app.post("/api/telegram/send")
async def api_telegram_send(body: TelegramSendRequest):
    """Publish a single article or tweet to a Telegram chat/channel."""
    from src.telegram_publisher import publish_article, publish_tweet, TelegramError
    if not body.botToken.strip() or not body.chatId.strip():
        return JSONResponse(
            content={"ok": False, "error": "botToken and chatId are required"},
            status_code=400,
        )
    if not body.item:
        return JSONResponse(content={"ok": False, "error": "item is required"}, status_code=400)
    try:
        if body.kind == "tweet":
            result = await publish_tweet(body.botToken, body.chatId, body.item)
        else:
            result = await publish_article(body.botToken, body.chatId, body.item)
        return {"ok": True, "result": {"messageId": result.get("message_id")}}
    except TelegramError as e:
        return JSONResponse(content={"ok": False, "error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse(content={"ok": False, "error": str(e)}, status_code=500)


@app.post("/api/telegram/send-batch")
async def api_telegram_send_batch(body: TelegramBatchRequest):
    """Publish multiple items sequentially with a 1.2s delay (rate-limit safe)."""
    from src.telegram_publisher import publish_batch
    if not body.botToken.strip() or not body.chatId.strip():
        return JSONResponse(
            content={"ok": False, "error": "botToken and chatId are required"},
            status_code=400,
        )
    if not body.items:
        return JSONResponse(content={"ok": False, "error": "items is required"}, status_code=400)
    try:
        summary = await publish_batch(body.botToken, body.chatId, body.items, kind=body.kind)
        return {"ok": True, **summary}
    except Exception as e:
        return JSONResponse(content={"ok": False, "error": str(e)}, status_code=500)


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
