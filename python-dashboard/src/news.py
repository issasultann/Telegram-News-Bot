"""News aggregation from 6 sources with in-memory cache."""
import asyncio
import hashlib
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
import httpx
import feedparser
import os

# Global shared httpx client with connection pooling to prevent socket exhaustion
# on Windows. Stays alive across all requests.
_httpx_client = httpx.AsyncClient(
    follow_redirects=True,
    timeout=10,
    limits=httpx.Limits(max_keepalive_connections=20, max_connections=100),
)

IRAN_KEYWORDS = [
    "iran", "iranian", "tehran", "irgc", "khamenei", "rouhani", "raisi",
    "persian gulf", "nuclear deal", "jcpoa", "isfahan", "mashhad",
    "ahmadinejad", "hezbollah", "hamas", "proxy", "sanctions",
]

RSS_FEEDS = [
    {"name": "BBC News", "url": "https://feeds.bbci.co.uk/news/world/middle_east/rss.xml"},
    {"name": "Al Jazeera", "url": "https://www.aljazeera.com/xml/rss/all.xml"},
    {"name": "Reuters World", "url": "https://www.reutersagency.com/feed/?best-topics=political-general&post_type=best"},
    {"name": "NPR World", "url": "https://feeds.npr.org/1004/rss.xml"},
    {"name": "The Guardian", "url": "https://www.theguardian.com/world/rss"},
    {"name": "France 24", "url": "https://www.france24.com/en/middle-east/rss"},
]


@dataclass
class Article:
    id: str
    title: str
    description: str
    url: str
    imageUrl: str | None       # camelCase — matches TypeScript Article interface
    source: str
    publishedAt: str           # camelCase
    categories: list[str]
    apiSource: str             # camelCase


# ── Simple in-memory cache ──────────────────────────────────────────────────
_cache: dict[str, tuple[Any, float]] = {}
CACHE_TTL = 900  # 15 minutes — longer cache means snappier repeat loads


def cache_get(key: str) -> Any | None:
    if key in _cache:
        val, ts = _cache[key]
        if time.time() - ts < CACHE_TTL:
            return val
        del _cache[key]
    return None


def cache_set(key: str, val: Any) -> None:
    _cache[key] = (val, time.time())


# ── Keyword filtering ───────────────────────────────────────────────────────
def contains_keyword(text: str, keywords: list[str]) -> bool:
    text_lower = text.lower()
    return any(k in text_lower for k in keywords)


def filter_articles(articles: list[Article], topic: str, keywords: str = "") -> list[Article]:
    topic_words = [w.strip().lower() for w in topic.split(",") if w.strip()]
    kw_list = [w.strip().lower() for w in keywords.split(",") if w.strip()]
    all_terms = list(set(topic_words + kw_list + IRAN_KEYWORDS))
    return [
        a for a in articles
        if contains_keyword(a.title + " " + a.description, all_terms)
    ]


# ── Fetchers ────────────────────────────────────────────────────────────────
async def fetch_thenewsapi(topic: str, client: httpx.AsyncClient) -> list[Article]:
    key = cache_get(f"thenewsapi:{topic}")
    if key:
        return key
    api_key = os.getenv("THE_NEWS_API_KEY", "")
    if not api_key:
        return []
    r = await client.get(
        "https://api.thenewsapi.com/v1/news/all",
        params={"api_token": api_key, "search": topic, "search_fields": "title,description,keywords", "language": "en", "limit": "25"},
        timeout=8,
    )
    r.raise_for_status()
    data = r.json().get("data", [])
    articles = [
        Article(
            id=f"thenewsapi-{item['uuid']}",
            title=item.get("title", ""),
            description=item.get("description") or item.get("snippet", ""),
            url=item.get("url", ""),
            imageUrl=item.get("image_url"),
            source=item.get("source", "Unknown"),
            publishedAt=item.get("published_at", ""),
            categories=item.get("categories", []),
            apiSource="thenewsapi",
        )
        for item in data
    ]
    cache_set(f"thenewsapi:{topic}", articles)
    return articles


async def fetch_newsdata(topic: str, client: httpx.AsyncClient) -> list[Article]:
    key = cache_get(f"newsdata:{topic}")
    if key:
        return key
    api_key = os.getenv("NEWSDATA_API_KEY", "")
    if not api_key:
        return []
    r = await client.get(
        "https://newsdata.io/api/1/latest",
        params={"apikey": api_key, "q": topic, "language": "en", "size": "10"},
        timeout=8,
    )
    r.raise_for_status()
    data = r.json().get("results", [])
    articles = [
        Article(
            id=f"newsdata-{item['article_id']}",
            title=item.get("title", ""),
            description=item.get("description") or "",
            url=item.get("link", ""),
            imageUrl=item.get("image_url"),
            source=item.get("source_name") or item.get("source_id", "Unknown"),
            publishedAt=item.get("pubDate", ""),
            categories=item.get("category") or [],
            apiSource="newsdata",
        )
        for item in data
    ]
    cache_set(f"newsdata:{topic}", articles)
    return articles


async def fetch_currents(topic: str, client: httpx.AsyncClient) -> list[Article]:
    key = cache_get(f"currents:{topic}")
    if key:
        return key
    api_key = os.getenv("CURRENTS_API_KEY", "")
    if not api_key:
        return []
    r = await client.get(
        "https://api.currentsapi.services/v1/search",
        params={"apiKey": api_key, "keywords": topic, "language": "en"},
        timeout=8,
    )
    r.raise_for_status()
    data = r.json().get("news", [])
    articles = [
        Article(
            id=f"currents-{item['id']}",
            title=item.get("title", ""),
            description=item.get("description", ""),
            url=item.get("url", ""),
            imageUrl=item.get("image") if item.get("image") not in (None, "None") else None,
            source=item.get("author", "Unknown"),
            publishedAt=item.get("published", ""),
            categories=item.get("category") or [],
            apiSource="currents",
        )
        for item in data
    ]
    cache_set(f"currents:{topic}", articles)
    return articles


async def fetch_gnews(topic: str, client: httpx.AsyncClient) -> list[Article]:
    key = cache_get(f"gnews:{topic}")
    if key:
        return key
    api_key = os.getenv("GNEWS_API_KEY", "")
    if not api_key:
        return []
    r = await client.get(
        "https://gnews.io/api/v4/search",
        params={"q": topic, "lang": "en", "max": "10", "apikey": api_key},
        timeout=8,
    )
    r.raise_for_status()
    data = r.json().get("articles", [])
    articles = [
        Article(
            id=f"gnews-{i}-{int(time.time())}",
            title=item.get("title", ""),
            description=item.get("description", ""),
            url=item.get("url", ""),
            imageUrl=item.get("image"),
            source=item.get("source", {}).get("name", "Unknown"),
            publishedAt=item.get("publishedAt", ""),
            categories=[],
            apiSource="gnews",
        )
        for i, item in enumerate(data)
    ]
    cache_set(f"gnews:{topic}", articles)
    return articles


async def fetch_mediastack(topic: str, client: httpx.AsyncClient) -> list[Article]:
    key = cache_get(f"mediastack:{topic}")
    if key:
        return key
    api_key = os.getenv("MEDIASTACK_API_KEY", "")
    if not api_key:
        return []
    r = await client.get(
        "http://api.mediastack.com/v1/news",
        params={"access_key": api_key, "keywords": topic, "languages": "en", "limit": "25", "sort": "published_desc"},
        timeout=8,
    )
    r.raise_for_status()
    data = r.json().get("data", [])
    articles = [
        Article(
            id=f"mediastack-{i}-{int(time.time())}",
            title=item.get("title", ""),
            description=item.get("description", ""),
            url=item.get("url", ""),
            imageUrl=item.get("image"),
            source=item.get("source", "Unknown"),
            publishedAt=item.get("published_at", ""),
            categories=[item["category"]] if item.get("category") else [],
            apiSource="mediastack",
        )
        for i, item in enumerate(data)
    ]
    cache_set(f"mediastack:{topic}", articles)
    return articles


async def fetch_rss(topic: str, keywords: str, client: httpx.AsyncClient | None = None) -> list[Article]:
    key = cache_get(f"rss:{topic}")
    if key:
        return key
    articles: list[Article] = []

    # Use the shared client if provided; otherwise make one. Spawning many
    # simultaneous AsyncClient instances on Windows exhausts sockets and causes
    # ConnectTimeout in OTHER concurrent fetchers — share one client always.
    owns_client = client is None
    if owns_client:
        client = httpx.AsyncClient(follow_redirects=True, timeout=5)

    async def parse_feed(feed: dict) -> list[Article]:
        try:
            resp = await client.get(
                feed["url"],
                headers={"User-Agent": "IranNewsDashboard/1.0"},
                timeout=5,
            )
            if resp.status_code != 200:
                return []
            loop = asyncio.get_event_loop()
            parsed = await loop.run_in_executor(None, feedparser.parse, resp.content)
            result = []
            for i, entry in enumerate((parsed.entries or [])[:8]):  # cap RSS items per feed
                desc = entry.get("summary", "") or entry.get("content", [{}])[0].get("value", "")
                result.append(Article(
                    id=f"rss-{feed['name'].lower().replace(' ', '-')}-{i}",
                    title=entry.get("title", ""),
                    description=desc[:500],
                    url=entry.get("link", ""),
                    imageUrl=None,
                    source=feed["name"],
                    publishedAt=entry.get("published", "") or entry.get("updated", ""),
                    categories=[t.get("term", "") for t in entry.get("tags", [])],
                    apiSource="rss",
                ))
            return result
        except Exception:
            return []

    try:
        results = await asyncio.gather(*[parse_feed(f) for f in RSS_FEEDS], return_exceptions=True)
    finally:
        if owns_client:
            await client.aclose()

    for r in results:
        if isinstance(r, list):
            articles.extend(r)

    kw_terms = [w.strip().lower() for w in keywords.split(",") if w.strip()] if keywords else []
    topic_terms = [w.strip().lower() for w in topic.split(",") if w.strip()]
    all_terms = list(set(kw_terms + topic_terms + IRAN_KEYWORDS))
    filtered = [a for a in articles if contains_keyword(a.title + " " + a.description, all_terms)]
    cache_set(f"rss:{topic}", filtered)
    return filtered


# ── Deduplication ────────────────────────────────────────────────────────────
def _title_fingerprint(title: str) -> str:
    normalized = " ".join(title.lower().split())[:80]
    return hashlib.md5(normalized.encode()).hexdigest()


def deduplicate(articles: list[Article]) -> list[Article]:
    seen: set[str] = set()
    seen_urls: set[str] = set()
    result: list[Article] = []
    for a in articles:
        fp = _title_fingerprint(a.title)
        url_key = a.url.rstrip("/").lower()
        if fp not in seen and url_key not in seen_urls:
            seen.add(fp)
            seen_urls.add(url_key)
            result.append(a)
    return result


# ── Main aggregator ─────────────────────────────────────────────────────────
async def fetch_all_news(topic: str = "Iran", keywords: str = "") -> dict:
    client = _httpx_client
    tasks = [
        ("thenewsapi", fetch_thenewsapi(topic, client)),
        ("newsdata", fetch_newsdata(topic, client)),
        ("currents", fetch_currents(topic, client)),
        ("gnews", fetch_gnews(topic, client)),
        ("mediastack", fetch_mediastack(topic, client)),
        ("rss", fetch_rss(topic, keywords, client)),
    ]
    results = await asyncio.gather(*[t[1] for t in tasks], return_exceptions=True)

    all_articles: list[Article] = []
    source_breakdown: dict[str, int] = {}
    errors: list[dict] = []

    for (source, _), result in zip(tasks, results):
        if isinstance(result, Exception):
            errors.append({"source": source, "message": f"{type(result).__name__}: {result}" or repr(result)})
            source_breakdown[source] = 0
        else:
            source_breakdown[source] = len(result)
            all_articles.extend(result)

    def sort_key(a: Article) -> float:
        try:
            return datetime.fromisoformat(a.publishedAt.replace("Z", "+00:00")).timestamp()
        except Exception:
            return 0.0

    deduped = deduplicate(all_articles)
    deduped.sort(key=sort_key, reverse=True)

    return {
        "articles": [vars(a) for a in deduped],
        "meta": {
            "total": len(deduped),
            "sourceBreakdown": source_breakdown,
            "errors": errors,
            "fetchedAt": datetime.now(timezone.utc).isoformat(),
        },
    }
