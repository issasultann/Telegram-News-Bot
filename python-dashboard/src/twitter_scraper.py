"""Twitter/X scraper — multi-strategy with optional official API.

Strategy order:
  0. Official Twitter API v2     (if TWITTER_BEARER_TOKEN env var is set)
  1. Brave Search                (scrape search results for x.com links)
  2. DuckDuckGo HTML search      (fallback, can be rate-limited)
  3. Google News RSS             (works reliably on datacenter IPs)
  4. Twitter syndication profile (public, no auth — for known accounts)

Set TWITTER_BEARER_TOKEN in your environment to enable the official API.
When the official API is active, scraping strategies are skipped entirely."""
import asyncio
import hashlib
import html as html_mod
import logging
import os
import random
import re
import time
import urllib.parse
from typing import Any

import httpx

log = logging.getLogger("twitter_scraper")

_scraper_cache: dict[str, tuple[Any, float]] = {}
CACHE_TTL = 300

# Rotate user agents to evade simple per-UA rate limits
_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:131.0) Gecko/20100101 Firefox/131.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15",
]


def _ua() -> str:
    return random.choice(_USER_AGENTS)


_http = httpx.AsyncClient(
    follow_redirects=True,
    timeout=15,
    limits=httpx.Limits(max_keepalive_connections=10, max_connections=40),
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
    # Less restrictive queries first — they aren't rate-limited as aggressively
    queries = [f"#{clean} twitter", f"#{clean} x.com", f"site:x.com #{clean}"]
    for i, q in enumerate(queries):
        if len(tweets) >= max_count:
            break
        if i > 0:
            await asyncio.sleep(random.uniform(0.6, 1.4))
        try:
            r = await _http.get(
                "https://search.brave.com/search",
                params={"q": q, "source": "web"},
                headers={"User-Agent": _ua(), "Accept-Language": "en-US,en;q=0.9"},
                timeout=12,
            )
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
    queries = [f"#{clean} twitter", f"#{clean} x.com", f"x.com #{clean} latest"]
    for i, q in enumerate(queries):
        if len(tweets) >= max_count:
            break
        if i > 0:
            await asyncio.sleep(random.uniform(0.5, 1.2))
        try:
            r = await _http.get(
                "https://html.duckduckgo.com/html/",
                params={"q": q},
                headers={"User-Agent": _ua(), "Accept-Language": "en-US,en;q=0.9"},
                timeout=12,
            )
            log.info("DDG [%s] q=%r status=%d", clean, q, r.status_code)
            if r.status_code == 200:
                _parse_ddg(r.text, clean, seen, tweets, max_count)
        except Exception as exc:
            log.debug("DDG [%s] error: %s", clean, exc)
    return tweets


# ── Strategy 3: Google News RSS (very reliable on datacenter IPs) ───────────
def _parse_gnews_rss(xml: str, hashtag: str, seen: set, tweets: list, mx: int):
    items = re.findall(r"<item>(.*?)</item>", xml, re.DOTALL)
    for raw in items:
        if len(tweets) >= mx:
            break
        title_m = re.search(r"<title>(.*?)</title>", raw, re.DOTALL)
        link_m = re.search(r"<link>(.*?)</link>", raw, re.DOTALL)
        date_m = re.search(r"<pubDate>(.*?)</pubDate>", raw, re.DOTALL)
        src_m = re.search(r"<source[^>]*>(.*?)</source>", raw, re.DOTALL)
        if not title_m:
            continue

        title = html_mod.unescape(re.sub(r"<[^>]+>", "", title_m.group(1)).strip())
        link = html_mod.unescape((link_m.group(1) if link_m else "").strip())
        source = html_mod.unescape(re.sub(r"<[^>]+>", "", src_m.group(1)).strip()) if src_m else ""

        # Strip the trailing " - source" suffix that Google News appends
        text = re.sub(r"\s*-\s*[^-]+$", "", title).strip() if " - " in title else title
        if len(text) < 15 or _JUNK.search(text):
            continue

        # Synthetic id from text
        tid = hashlib.md5((text + link).encode()).hexdigest()[:16]
        if tid in seen:
            continue
        seen.add(tid)

        # If Google News links to twitter.com / x.com, surface that, else fall back to hashtag search
        url = link if ("twitter.com" in link or "x.com" in link) else f"https://x.com/search?q=%23{hashtag}"
        username = source or "X User"
        username_clean = re.sub(r"[^A-Za-z0-9_]", "", username)[:15] or hashtag

        tweets.append({
            "id": tid,
            "text": text[:500],
            "createdAt": _parse_pubdate(date_m.group(1).strip()) if date_m else "",
            "url": url,
            "author": {
                "name": source or "X User",
                "username": username_clean,
                "profileImageUrl": None,
            },
            "metrics": {"likes": 0, "retweets": 0, "replies": 0},
        })


def _parse_pubdate(s: str) -> str:
    """Best-effort RFC822 -> ISO8601 conversion."""
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(s).isoformat()
    except Exception:
        return ""


async def _fetch_gnews_rss(tag: str, max_count: int) -> list[dict]:
    clean = tag.strip().lstrip("#")
    seen: set[str] = set()
    tweets: list[dict] = []
    queries = [f"#{clean} twitter", f"#{clean} x.com", f"#{clean} site:twitter.com"]
    for i, q in enumerate(queries):
        if len(tweets) >= max_count:
            break
        if i > 0:
            await asyncio.sleep(random.uniform(0.3, 0.8))
        try:
            r = await _http.get(
                "https://news.google.com/rss/search",
                params={"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"},
                headers={"User-Agent": _ua()},
                timeout=12,
            )
            log.info("GNews [%s] q=%r status=%d", clean, q, r.status_code)
            if r.status_code == 200:
                _parse_gnews_rss(r.text, clean, seen, tweets, max_count)
        except Exception as exc:
            log.debug("GNews [%s] error: %s", clean, exc)
    return tweets


# ── Strategy 4: Twitter syndication embed ────────────────────────────────────
async def _fetch_syndication(tag: str, max_count: int) -> list[dict]:
    clean = tag.strip().lstrip("#")
    for domain in ("syndication.twitter.com", "syndication.x.com"):
        try:
            url = f"https://{domain}/srv/timeline-profile/screen-name/{clean}"
            r = await _http.get(
                url,
                headers={"User-Agent": _ua(), "Referer": "https://platform.twitter.com/"},
                timeout=10,
            )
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
# ── Strategy 5: RapidAPI twitter241 ────────────────────────────────────────
async def _fetch_rapidapi_twitter241(tag: str, max_count: int, api_key: str) -> list[dict]:
    """Use RapidAPI twitter241 (free tier: 500 req/month).
    Sign up at https://rapidapi.com/davethebeast/api/twitter241
    Set RAPIDAPI_TWITTER_KEY env var or 'rapidapi_twitter_key' in bot settings.
    """
    clean = tag.strip().lstrip("#")
    try:
        r = await _http.get(
            "https://twitter241.p.rapidapi.com/search-v2",
            params={"type": "Latest", "count": str(min(max_count, 20)), "query": f"#{clean}"},
            headers={
                "X-RapidAPI-Key": api_key,
                "X-RapidAPI-Host": "twitter241.p.rapidapi.com",
            },
            timeout=15,
        )
        log.info("RapidAPI-twitter241 [%s] status=%d", clean, r.status_code)
        if r.status_code != 200:
            log.warning("RapidAPI-twitter241 error: %s", r.text[:200])
            return []
        data = r.json()
        # Response: {"result": {"timeline": {"instructions": [{"entries": [...]}]}}}
        entries = []
        try:
            instructions = data["result"]["timeline"]["instructions"]
            for instr in instructions:
                entries.extend(instr.get("entries", []))
        except (KeyError, TypeError):
            # Try flat results format
            entries = data.get("results", data.get("data", []))

        tweets = []
        seen: set[str] = set()
        for entry in entries:
            try:
                # Nested tweet content path
                content = entry.get("content", {})
                item_content = content.get("itemContent", content)
                tweet_result = item_content.get("tweet_results", {}).get("result", item_content)
                core = tweet_result.get("core", {})
                legacy = tweet_result.get("legacy", tweet_result)
                user_legacy = core.get("user_results", {}).get("result", {}).get("legacy", {})

                text = legacy.get("full_text") or legacy.get("text") or ""
                if not text or len(text) < 10:
                    continue
                tid = legacy.get("id_str") or tweet_result.get("rest_id", "")
                if not tid:
                    import hashlib as _h
                    tid = _h.md5(text.encode()).hexdigest()[:16]
                if tid in seen:
                    continue
                seen.add(tid)

                username = user_legacy.get("screen_name", "unknown")
                name = user_legacy.get("name", username)
                tweet_url = f"https://x.com/{username}/status/{tid}" if username != "unknown" else f"https://x.com/search?q=%23{clean}"

                tweets.append({
                    "id": tid,
                    "text": text[:500],
                    "createdAt": legacy.get("created_at", ""),
                    "url": tweet_url,
                    "author": {"name": name, "username": username, "profileImageUrl": None},
                    "metrics": {
                        "likes": legacy.get("favorite_count", 0),
                        "retweets": legacy.get("retweet_count", 0),
                        "replies": legacy.get("reply_count", 0),
                    },
                })
                if len(tweets) >= max_count:
                    break
            except Exception:
                continue
        log.info("RapidAPI-twitter241 [%s] extracted %d tweets", clean, len(tweets))
        return tweets
    except Exception as exc:
        log.warning("RapidAPI-twitter241 [%s] exception: %s", clean, exc)
        return []


# ── Strategy 6: twitterapi.io (pay-per-use, most reliable) ──────────────────
async def _fetch_twitterapiio(tag: str, max_count: int, api_key: str) -> list[dict]:
    """Use twitterapi.io — pay-per-use, ~$0.15 per 1K tweets.
    Sign up at https://twitterapi.io → get API key → set TWITTERAPIIO_KEY env var
    or 'twitterapiio_key' in bot settings.
    """
    clean = tag.strip().lstrip("#")
    try:
        r = await _http.post(
            "https://api.twitterapi.io/twitter/tweet/advanced_search",
            headers={
                "X-API-Key": api_key,
                "Content-Type": "application/json",
            },
            json={
                "query": f"#{clean} -is:retweet lang:en",
                "queryType": "Latest",
            },
            timeout=20,
        )
        log.info("twitterapi.io [%s] status=%d", clean, r.status_code)
        if r.status_code != 200:
            log.warning("twitterapi.io error: %s", r.text[:200])
            return []
        data = r.json()
        raw_tweets = data.get("tweets", data.get("data", []))
        tweets = []
        seen: set[str] = set()
        for tw in raw_tweets[:max_count]:
            text = tw.get("text") or tw.get("full_text") or ""
            if not text or len(text) < 10:
                continue
            tid = str(tw.get("id") or tw.get("id_str") or "")
            if not tid:
                import hashlib as _h
                tid = _h.md5(text.encode()).hexdigest()[:16]
            if tid in seen:
                continue
            seen.add(tid)
            author = tw.get("author") or tw.get("user") or {}
            username = author.get("userName") or author.get("screen_name") or author.get("username") or "unknown"
            name = author.get("name") or username
            tweets.append({
                "id": tid,
                "text": text[:500],
                "createdAt": tw.get("createdAt") or tw.get("created_at", ""),
                "url": f"https://x.com/{username}/status/{tid}",
                "author": {"name": name, "username": username, "profileImageUrl": None},
                "metrics": {
                    "likes": tw.get("likeCount") or tw.get("favorite_count", 0),
                    "retweets": tw.get("retweetCount") or tw.get("retweet_count", 0),
                    "replies": tw.get("replyCount") or tw.get("reply_count", 0),
                },
            })
        log.info("twitterapi.io [%s] extracted %d tweets", clean, len(tweets))
        return tweets
    except Exception as exc:
        log.warning("twitterapi.io [%s] exception: %s", clean, exc)
        return []


async def get_tweets_for_hashtag(
    tag: str,
    max_count: int = 25,
    bearer_token: str | None = None,
    rapidapi_key: str | None = None,
    twitterapiio_key: str | None = None,
) -> list[dict]:
    clean = tag.strip().lstrip("#")
    cache_key = f"twitter:{clean}"
    cached = _scraper_cache.get(cache_key)
    if cached and time.time() - cached[1] < CACHE_TTL:
        return cached[0]

    # Priority 1: Official Twitter API bearer token
    bearer = (bearer_token or os.getenv("TWITTER_BEARER_TOKEN", "")).strip()
    if bearer:
        tweets = await _fetch_official_api(clean, max_count, bearer=bearer)
        if tweets:
            _scraper_cache[cache_key] = (tweets, time.time())
            return tweets
        log.warning("Official API returned 0 for [%s], falling through", clean)

    # Priority 2: twitterapi.io (pay-per-use, most reliable)
    tio_key = (twitterapiio_key or os.getenv("TWITTERAPIIO_KEY", "")).strip()
    if tio_key:
        tweets = await _fetch_twitterapiio(clean, max_count, tio_key)
        if tweets:
            _scraper_cache[cache_key] = (tweets, time.time())
            return tweets
        log.warning("twitterapi.io returned 0 for [%s], falling through", clean)

    # Priority 3: RapidAPI twitter241 (free tier available)
    rapid_key = (rapidapi_key or os.getenv("RAPIDAPI_TWITTER_KEY", "")).strip()
    if rapid_key:
        tweets = await _fetch_rapidapi_twitter241(clean, max_count, rapid_key)
        if tweets:
            _scraper_cache[cache_key] = (tweets, time.time())
            return tweets
        log.warning("RapidAPI-twitter241 returned 0 for [%s], falling through to scraping", clean)

    # Priority 4 (fallback): web scraping — free but rate-limited
    # Run all scraping strategies concurrently. Each may individually fail
    # (rate-limit, captcha, dead instance) but together they're resilient.
    # Syndication is intentionally excluded for hashtag queries — it's a
    # profile-timeline endpoint and returns junk metadata for non-usernames.
    results = await asyncio.gather(
        _fetch_brave(clean, max_count),
        _fetch_ddg(clean, max_count),
        _fetch_gnews_rss(clean, max_count),
        return_exceptions=True,
    )
    strategy_names = ("brave", "ddg", "gnews")
    per_strategy: dict[str, int] = {}
    seen: set[str] = set()
    tweets: list[dict] = []
    for name, batch in zip(strategy_names, results):
        if isinstance(batch, Exception):
            log.warning("Strategy %s [%s] raised: %s", name, clean, batch)
            per_strategy[name] = 0
            continue
        per_strategy[name] = len(batch or [])
        if not batch:
            continue
        for tw in batch:
            if tw["id"] not in seen and len(tweets) < max_count:
                seen.add(tw["id"])
                tweets.append(tw)

    log.info(
        "Scraping [%s] total=%d tweets (brave=%d ddg=%d gnews=%d)",
        clean, len(tweets),
        per_strategy.get("brave", 0),
        per_strategy.get("ddg", 0),
        per_strategy.get("gnews", 0),
    )
    if tweets:
        _scraper_cache[cache_key] = (tweets, time.time())
    return tweets


async def fetch_hashtags(
    hashtags: list[str],
    max_per_tag: int = 25,
    bearer_token: str | None = None,
    rapidapi_key: str | None = None,
    twitterapiio_key: str | None = None,
) -> dict:
    tags = [h.strip().lstrip("#") for h in hashtags if h.strip()]
    if not tags:
        return {"results": [], "useOfficialAPI": False, "error": None}

    using_api = bool(
        (bearer_token or os.getenv("TWITTER_BEARER_TOKEN", "")).strip()
        or (twitterapiio_key or os.getenv("TWITTERAPIIO_KEY", "")).strip()
        or (rapidapi_key or os.getenv("RAPIDAPI_TWITTER_KEY", "")).strip()
    )

    all_results: list[tuple[str, list | Exception]] = []
    for i, tag in enumerate(tags):
        if i > 0:
            await asyncio.sleep(1.5)
        try:
            tw = await get_tweets_for_hashtag(
                tag, max_per_tag,
                bearer_token=bearer_token,
                rapidapi_key=rapidapi_key,
                twitterapiio_key=twitterapiio_key,
            )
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
