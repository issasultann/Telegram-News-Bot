"""Twitter/X scraper — multi-strategy with optional official API.

Strategy order:
  0. Official Twitter API v2  (if TWITTER_BEARER_TOKEN env var is set)
  1. Brave Search              (scrape search results for x.com links)
  2. DuckDuckGo HTML search    (fallback, can be rate-limited)
  3. Twitter syndication embed (public, no auth needed)

Set TWITTER_BEARER_TOKEN in your environment to enable the official API.
When the official API is active, scraping strategies are skipped entirely."""
import asyncio
import hashlib
import html as html_mod
import logging
import os
import re
import time
import urllib.parse
from typing import Any

import httpx

log = logging.getLogger("twitter_scraper")

_scraper_cache: dict[str, tuple[Any, float]] = {}
CACHE_TTL = 300

_http = httpx.AsyncClient(
    follow_redirects=True,
    timeout=15,
    limits=httpx.Limits(max_keepalive_connections=10, max_connections=40),
    headers={
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
    },
)

_JUNK = re.compile(
    r"(vliegtickets|boeken|besparen|cheapest flight|flyscanner|low cost|"
    r"compare.*price|book.*ticket|hotel.*deal|results for|"
    r"find the latest posts|sign up|log in to x|cookie policy)",
    re.I,
)
_SKIP_PATHS = {"home", "tos", "privacy", "en", "explore", "settings", "login", "i/flow"}


# ── Helpers ──────────────────────────────────────────────────────────────────
def _make_tweet(url: str, title: str, snippet: str, hashtag: str) -> dict | None:
    if _JUNK.search(snippet) or _JUNK.search(title):
        return None
    if not snippet or len(snippet) < 15:
        return None
    for skip in _SKIP_PATHS:
        if f"x.com/{skip}" in url or f"twitter.com/{skip}" in url:
            return None

    tid_m = re.search(r"/status/(\d+)", url)
    tweet_id = tid_m.group(1) if tid_m else hashlib.md5(url.encode()).hexdigest()[:16]

    usr_m = re.search(r"x\.com/([A-Za-z0-9_]+)", url) or re.search(r"twitter\.com/([A-Za-z0-9_]+)", url)
    username = usr_m.group(1) if usr_m else "unknown"
    if username.lower() in ("search", "hashtag", "i", "intent", "unknown", "explore", "home", "en"):
        if not tid_m:
            return None

    display = username.replace("_", " ").title() if username != "unknown" else "X User"
    tweet_url = url if ("x.com" in url or "twitter.com" in url) else f"https://x.com/search?q=%23{hashtag}"

    return {
        "id": tweet_id,
        "text": snippet.strip()[:500],
        "createdAt": "",
        "url": tweet_url,
        "author": {"name": display, "username": username, "profileImageUrl": None},
        "metrics": {"likes": 0, "retweets": 0, "replies": 0},
    }


# ── Strategy 0: Official Twitter API v2 ─────────────────────────────────────
async def _fetch_official_api(tag: str, max_count: int, bearer: str | None = None) -> list[dict]:
    """Use Twitter API v2 /tweets/search/recent if bearer token is available."""
    bearer = (bearer or os.getenv("TWITTER_BEARER_TOKEN", "")).strip()
    if not bearer:
        return []
    clean_tag = tag.strip().lstrip("#")
    try:
        resp = await _http.get(
            "https://api.x.com/2/tweets/search/recent",
            params={
                "query": f"#{clean_tag} -is:retweet",
                "max_results": str(min(max_count, 100)),
                "tweet.fields": "created_at,public_metrics,author_id",
                "expansions": "author_id",
                "user.fields": "name,username,profile_image_url",
            },
            headers={"Authorization": f"Bearer {bearer}"},
            timeout=15,
        )
        log.info("Official API [%s] status=%d", clean_tag, resp.status_code)
        if resp.status_code != 200:
            log.warning("Official API error: %s", resp.text[:300])
            return []
        body = resp.json()
        data = body.get("data", [])
        users_list = body.get("includes", {}).get("users", [])
        users = {u["id"]: u for u in users_list}

        tweets: list[dict] = []
        for tw in data[:max_count]:
            aid = tw.get("author_id", "")
            user = users.get(aid, {})
            uname = user.get("username", "unknown")
            pm = tw.get("public_metrics", {})
            tweets.append({
                "id": tw["id"],
                "text": tw.get("text", ""),
                "createdAt": tw.get("created_at", ""),
                "url": f"https://x.com/{uname}/status/{tw['id']}",
                "author": {
                    "name": user.get("name", uname),
                    "username": uname,
                    "profileImageUrl": user.get("profile_image_url"),
                },
                "metrics": {
                    "likes": pm.get("like_count", 0),
                    "retweets": pm.get("retweet_count", 0),
                    "replies": pm.get("reply_count", 0),
                },
            })
        log.info("Official API [%s] returned %d tweets", clean_tag, len(tweets))
        return tweets
    except Exception as exc:
        log.warning("Official API [%s] exception: %s", clean_tag, exc)
        return []


# ── Strategy 1: Brave Search ────────────────────────────────────────────────
def _parse_brave(html: str, hashtag: str, seen: set, tweets: list, mx: int):
    blocks = re.findall(
        r'<a[^>]+href="(https?://x\.com/[^"]+)"[^>]*>.*?'
        r'(?:<div[^>]*class="[^"]*snippet-description[^"]*"[^>]*>(.*?)</div>|'
        r'<p[^>]*class="[^"]*snippet-description[^"]*"[^>]*>(.*?)</p>)',
        html, re.DOTALL,
    )
    if not blocks:
        blocks = re.findall(
            r'href="(https?://x\.com/[^"]+)"[^>]*>.*?</a>.*?'
            r'<(?:p|div|span)[^>]*>([\s\S]{20,300}?)</(?:p|div|span)>',
            html, re.DOTALL,
        )
        blocks = [(u, s, "") for u, s in blocks]
    for url_raw, d1, d2 in blocks:
        if len(tweets) >= mx:
            break
        url = html_mod.unescape(url_raw)
        snippet = html_mod.unescape(re.sub(r"<[^>]+>", "", (d1 or d2 or "")).strip())
        tw = _make_tweet(url, "", snippet, hashtag)
        if tw and tw["id"] not in seen:
            seen.add(tw["id"])
            tweets.append(tw)


async def _fetch_brave(tag: str, max_count: int) -> list[dict]:
    clean = tag.strip().lstrip("#")
    seen: set[str] = set()
    tweets: list[dict] = []
    for i, q in enumerate([f"site:x.com #{clean}", f"site:x.com {clean}"]):
        if len(tweets) >= max_count:
            break
        if i > 0:
            await asyncio.sleep(1.0)
        try:
            r = await _http.get("https://search.brave.com/search", params={"q": q, "source": "web"}, timeout=12)
            log.info("Brave [%s] q=%r status=%d", clean, q, r.status_code)
            if r.status_code == 200:
                _parse_brave(r.text, clean, seen, tweets, max_count)
        except Exception as exc:
            log.debug("Brave [%s] error: %s", clean, exc)
    return tweets


# ── Strategy 2: DuckDuckGo ──────────────────────────────────────────────────
def _parse_ddg(html: str, hashtag: str, seen: set, tweets: list, mx: int):
    blocks = re.findall(
        r'<a[^>]+class="result__a"[^>]+href="([^"]*)"[^>]*>(.*?)</a>.*?'
        r'class="result__snippet"[^>]*>(.*?)</(?:a|td)',
        html, re.DOTALL,
    )
    for raw_url, raw_title, raw_snip in blocks:
        if len(tweets) >= mx:
            break
        m = re.search(r"uddg=([^&]+)", raw_url)
        url = urllib.parse.unquote(m.group(1)) if m else raw_url
        url = html_mod.unescape(url)
        title = html_mod.unescape(re.sub(r"<[^>]+>", "", raw_title).strip())
        snippet = html_mod.unescape(re.sub(r"<[^>]+>", "", raw_snip).strip())
        tw = _make_tweet(url, title, snippet, hashtag)
        if tw and tw["id"] not in seen:
            seen.add(tw["id"])
            tweets.append(tw)


async def _fetch_ddg(tag: str, max_count: int) -> list[dict]:
    clean = tag.strip().lstrip("#")
    seen: set[str] = set()
    tweets: list[dict] = []
    for i, q in enumerate([f"site:x.com #{clean}", f"x.com {clean} latest"]):
        if len(tweets) >= max_count:
            break
        if i > 0:
            await asyncio.sleep(0.5)
        try:
            r = await _http.get("https://html.duckduckgo.com/html/", params={"q": q}, timeout=12)
            log.info("DDG [%s] q=%r status=%d", clean, q, r.status_code)
            if r.status_code == 200:
                _parse_ddg(r.text, clean, seen, tweets, max_count)
        except Exception as exc:
            log.debug("DDG [%s] error: %s", clean, exc)
    return tweets


# ── Strategy 3: Twitter syndication embed ────────────────────────────────────
async def _fetch_syndication(tag: str, max_count: int) -> list[dict]:
    clean = tag.strip().lstrip("#")
    for domain in ("syndication.twitter.com", "syndication.x.com"):
        try:
            url = f"https://{domain}/srv/timeline-profile/screen-name/{clean}"
            r = await _http.get(url, headers={"Referer": "https://platform.twitter.com/"}, timeout=10)
            log.info("Syndication [%s] %s status=%d", clean, domain, r.status_code)
            if r.status_code != 200 or len(r.text) < 200:
                continue
            texts = re.findall(r'<p[^>]+dir="(?:ltr|rtl)"[^>]*>(.*?)</p>', r.text, re.DOTALL)
            tweets = []
            for raw in texts[:max_count]:
                text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw)).strip()
                if text and len(text) > 15:
                    tid = hashlib.md5(text.encode()).hexdigest()[:16]
                    tweets.append({
                        "id": tid, "text": text[:500], "createdAt": "",
                        "url": f"https://x.com/hashtag/{clean}",
                        "author": {"name": "X User", "username": clean, "profileImageUrl": None},
                        "metrics": {"likes": 0, "retweets": 0, "replies": 0},
                    })
            if tweets:
                return tweets
        except Exception as exc:
            log.debug("Syndication [%s] error: %s", clean, exc)
    return []


# ── Main entry point ────────────────────────────────────────────────────────
async def get_tweets_for_hashtag(tag: str, max_count: int = 25, bearer_token: str | None = None) -> list[dict]:
    clean = tag.strip().lstrip("#")
    cache_key = f"twitter:{clean}"
    cached = _scraper_cache.get(cache_key)
    if cached and time.time() - cached[1] < CACHE_TTL:
        return cached[0]

    # If official bearer token is configured, use it exclusively
    bearer = (bearer_token or os.getenv("TWITTER_BEARER_TOKEN", "")).strip()
    if bearer:
        tweets = await _fetch_official_api(clean, max_count, bearer=bearer)
        if tweets:
            _scraper_cache[cache_key] = (tweets, time.time())
            return tweets
        log.warning("Official API returned 0 for [%s], falling through to scraping", clean)

    # Run all scraping strategies concurrently
    results = await asyncio.gather(
        _fetch_brave(clean, max_count),
        _fetch_ddg(clean, max_count),
        _fetch_syndication(clean, max_count),
        return_exceptions=True,
    )
    seen: set[str] = set()
    tweets: list[dict] = []
    for batch in results:
        if isinstance(batch, Exception) or not batch:
            continue
        for tw in batch:
            if tw["id"] not in seen and len(tweets) < max_count:
                seen.add(tw["id"])
                tweets.append(tw)

    log.info("Scraping [%s] total=%d tweets", clean, len(tweets))
    if tweets:
        _scraper_cache[cache_key] = (tweets, time.time())
    return tweets


async def fetch_hashtags(hashtags: list[str], max_per_tag: int = 25, bearer_token: str | None = None) -> dict:
    tags = [h.strip().lstrip("#") for h in hashtags if h.strip()]
    if not tags:
        return {"results": [], "useOfficialAPI": False, "error": None}

    using_api = bool((bearer_token or os.getenv("TWITTER_BEARER_TOKEN", "")).strip())

    all_results: list[tuple[str, list | Exception]] = []
    for i, tag in enumerate(tags):
        if i > 0:
            await asyncio.sleep(1.5)
        try:
            tw = await get_tweets_for_hashtag(tag, max_per_tag, bearer_token=bearer_token)
            all_results.append((tag, tw))
        except Exception as e:
            all_results.append((tag, e))

    results: list[dict] = []
    errors: list[str] = []
    for tag, result in all_results:
        if isinstance(result, Exception):
            errors.append(f"#{tag}: {result}")
            results.append({"hashtag": tag, "tweets": [], "source": "twitter"})
        else:
            results.append({"hashtag": tag, "tweets": result, "source": "twitter"})

    return {
        "results": results,
        "useOfficialAPI": using_api,
        "error": "; ".join(errors) if errors else None,
    }
