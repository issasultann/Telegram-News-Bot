"""Topic classification for news items.

Two-stage strategy (per project plan, Phase-2 promoted to Phase-1):

1. **Keyword matching** (instant, free, deterministic) — assigns one or more
   topics by counting keyword matches in title + text.
2. **Groq AI fallback** — only invoked when keywords find nothing confident.
   Falls back to the deployed Railway proxy when Groq is blocked locally.

Always returns at least one topic id (defaults to "General" if nothing matches).
"""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Iterable

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import Topic, get_setting

logger = logging.getLogger(__name__)


# ── Keyword maps ──────────────────────────────────────────────────────────────
# Each topic name (lowercase, English) → list of keyword tokens. Matching is
# case-insensitive whole-word against `title + " " + text`.
KEYWORDS: dict[str, list[str]] = {
    "politics": [
        "politic", "political", "government", "parliament", "majlis", "election",
        "vote", "voter", "president", "leader", "regime", "opposition",
        "protest", "rally", "khamenei", "raisi", "pezeshkian", "supreme leader",
        "ayatollah", "reformist", "hardliner", "crackdown",
    ],
    "economy": [
        "economy", "economic", "market", "currency", "rial", "dollar", "euro",
        "oil", "gas", "petroleum", "trade", "tariff", "sanction", "embargo",
        "inflation", "gdp", "stock", "finance", "financial", "bank", "banking",
        "business", "industry", "export", "import", "tax", "budget", "investment",
        "investor", "petro", "barrel",
    ],
    "military": [
        "military", "army", "navy", "air force", "weapon", "missile", "drone",
        "uav", "attack", "strike", "war", "warfare", "troops", "soldier",
        "irgc", "revolutionary guard", "quds", "defense", "defence",
        "ammunition", "conflict", "combat", "armed", "ballistic",
        "fighter jet", "warship", "submarine",
    ],
    "diplomacy": [
        "diplomatic", "diplomacy", "diplomat", "ambassador", "embassy", "consul",
        "talks", "negotiation", "negotiate", "agreement", "treaty", "summit",
        "foreign minister", "foreign ministry", "united nations", "u.n.",
        "european union", "eu officials", "g7", "g20", "envoy",
    ],
    "nuclear": [
        "nuclear", "uranium", "enrichment", "iaea", "jcpoa", "atomic",
        "reactor", "weapon-grade", "fissile", "centrifuge", "natanz", "fordow",
        "bushehr", "isotope", "plutonium",
    ],
    "society": [
        "society", "social", "women", "woman", "education", "school",
        "university", "student", "culture", "religion", "religious", "art",
        "music", "film", "cinema", "book", "literature", "citizen", "youth",
        "family", "demographic", "human rights", "minority", "festival",
    ],
    "technology": [
        "technology", "tech", "ai ", "artificial intelligence", "internet",
        "cyber", "hacking", "hacker", "satellite", "software", "app",
        "digital", "startup", "robotic", "drone tech", "telecom",
        "5g", "smartphone",
    ],
    "sports": [
        "sport", "football", "soccer", "fifa", "world cup", "olympic",
        "athletic", "athlete", "match", "tournament", "championship",
        "league", "wrestling", "volleyball", "basketball", "champion",
        "stadium", "fixture",
    ],
    "health": [
        "health", "hospital", "doctor", "medicine", "vaccine", "disease",
        "virus", "pandemic", "medical", "epidemic", "clinic", "outbreak",
        "patient", "covid", "drug overdose", "who report", "ministry of health",
    ],
}

# Compile word-boundary regexes once
_PATTERNS: dict[str, list[re.Pattern]] = {
    topic: [re.compile(r"\b" + re.escape(kw) + r"\b", re.IGNORECASE) for kw in kws]
    for topic, kws in KEYWORDS.items()
}

# Threshold: a topic must have at least this many keyword hits to be assigned
# (after the highest-scoring topic). The top scorer is always assigned.
SECONDARY_TOPIC_MIN_HITS = 2


def classify_keywords(text: str) -> dict[str, int]:
    """Return {topic_name: hit_count} for all topics with at least one match."""
    if not text:
        return {}
    scores: dict[str, int] = {}
    for topic, patterns in _PATTERNS.items():
        hits = sum(1 for p in patterns if p.search(text))
        if hits:
            scores[topic] = hits
    return scores


# ── Groq AI fallback ──────────────────────────────────────────────────────────

CLASSIFY_PROMPT = (
    "You are a news classifier. Given a news article title and text, return a "
    "JSON array of 1-3 topic names that best fit. Choose ONLY from this list: "
    "politics, economy, military, diplomacy, nuclear, society, technology, "
    "sports, health, general. "
    "Return ONLY a JSON array like [\"politics\", \"diplomacy\"], nothing else."
)


async def classify_with_groq(title: str, text: str, session: AsyncSession) -> list[str]:
    """Ask Groq to classify. Returns list of topic names (lowercase). Empty on failure."""
    groq_key = await get_setting(session, "groq_api_key") or os.getenv("GROQ_API_KEY", "")
    if not groq_key:
        return []

    user_msg = f"Title: {title}\n\nText: {text[:1500]}"

    # Path A — direct Groq
    try:
        import groq as groq_sdk
        client = groq_sdk.AsyncGroq(api_key=groq_key)
        resp = await client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": CLASSIFY_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            max_tokens=80,
            temperature=0.0,
        )
        return _parse_topic_response(resp.choices[0].message.content or "")
    except Exception as e:
        err = str(e).lower()
        blocked = "403" in err or "access denied" in err or "forbidden" in err
        if not blocked:
            logger.debug("Groq classify error (non-block): %s", e)
            return []

    # Path B — proxy fallback
    try:
        proxy_url = os.getenv(
            "REWRITE_PROXY_URL",
            "https://iran-news-dashboard-production.up.railway.app/api/rewrite",
        )
        async with httpx.AsyncClient(timeout=45) as c:
            r = await c.post(
                proxy_url,
                json={
                    "title": title,
                    "description": text[:1500],
                    "userPrompt": CLASSIFY_PROMPT,
                    "model": "llama-3.1-8b-instant",
                },
            )
            if r.status_code != 200:
                return []
            data = r.json()
            return _parse_topic_response(
                (data.get("description") or data.get("title") or "").strip()
            )
    except Exception as e:
        logger.debug("Proxy classify error: %s", e)
        return []


def _parse_topic_response(raw: str) -> list[str]:
    """Extract topic names from Groq's response. Tolerates loose JSON."""
    raw = raw.strip()
    # Try direct JSON parse
    try:
        if raw.startswith("["):
            data = json.loads(raw)
            return [str(x).lower().strip() for x in data if isinstance(x, str)]
    except Exception:
        pass

    # Fallback: extract any topic words from prose
    valid = set(KEYWORDS.keys()) | {"general"}
    found: list[str] = []
    for word in re.findall(r"[A-Za-z]+", raw.lower()):
        if word in valid and word not in found:
            found.append(word)
    return found


# ── Public API ────────────────────────────────────────────────────────────────

async def classify_item(
    title: str,
    text: str,
    session: AsyncSession,
    use_ai_fallback: bool = True,
) -> list[int]:
    """Return a list of Topic.id values for the given article.

    Always returns at least one id (falls back to "General" if everything else
    fails). Uses keyword matching first; only invokes Groq when keywords yield
    nothing useful.
    """
    haystack = f"{title or ''} {text or ''}"
    scores = classify_keywords(haystack)

    matched_names: list[str] = []
    if scores:
        # Top scorer always wins
        sorted_topics = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        matched_names.append(sorted_topics[0][0])
        # Add any other topic with >=2 hits (avoids one-off false positives)
        for name, hits in sorted_topics[1:]:
            if hits >= SECONDARY_TOPIC_MIN_HITS:
                matched_names.append(name)
    elif use_ai_fallback:
        ai_names = await classify_with_groq(title, text, session)
        matched_names.extend(ai_names)

    if not matched_names:
        matched_names = ["general"]

    # Map names → DB topic ids
    result = await session.execute(select(Topic))
    all_topics = result.scalars().all()
    name_to_id = {t.name_en.lower(): t.id for t in all_topics}

    ids: list[int] = []
    for name in matched_names:
        tid = name_to_id.get(name)
        if tid is not None and tid not in ids:
            ids.append(tid)

    if not ids:
        # "General" might not exist in some custom setups — fall back to the first topic
        if all_topics:
            ids.append(all_topics[0].id)

    return ids


def encode_topic_ids(ids: Iterable[int]) -> str:
    """Store as pipe-delimited string like '|1|2|10|'.

    The leading/trailing pipes make SQL `contains('|{id}|')` unambiguous
    — '|1|' never matches inside '|11|'.
    """
    ids = list(ids)
    if not ids:
        return ""
    return "|" + "|".join(str(i) for i in ids) + "|"


def decode_topic_ids(raw: str) -> list[int]:
    """Inverse of encode_topic_ids. Tolerates legacy JSON format."""
    if not raw:
        return []
    # New pipe format
    if raw.startswith("|") and raw.endswith("|"):
        return [int(x) for x in raw.strip("|").split("|") if x.strip().isdigit()]
    # Legacy JSON format
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [int(x) for x in data if isinstance(x, (int, str)) and str(x).isdigit()]
    except Exception:
        pass
    return []
