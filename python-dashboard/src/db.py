"""SQLAlchemy async database models and session management for the Telegram bot."""
import os
import json
import hashlib
from datetime import datetime
from typing import AsyncGenerator, Optional

from sqlalchemy import (
    Column, Integer, String, Boolean, Text, DateTime,
    ForeignKey, select, update,
)
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

DB_PATH = os.getenv("DB_PATH", "bot.db")
DATABASE_URL = f"sqlite+aiosqlite:///{DB_PATH}"

engine = create_async_engine(DATABASE_URL, echo=False, future=True)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    chat_id = Column(Integer, primary_key=True)
    username = Column(String(100), nullable=True)
    lang = Column(String(5), default="en")
    is_admin = Column(Boolean, default=False)
    section_permissions = Column(Text, default="[]")
    channel_ids = Column(Text, default="[]")
    created_at = Column(DateTime, default=datetime.utcnow)

    @property
    def sections(self) -> list:
        try:
            return json.loads(self.section_permissions or "[]")
        except Exception:
            return []

    @property
    def allowed_channel_ids(self) -> list:
        try:
            return json.loads(self.channel_ids or "[]")
        except Exception:
            return []

    def has_permission(self, section: str) -> bool:
        if self.is_admin:
            return True
        return section in self.sections


class Channel(Base):
    __tablename__ = "channels"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    tag = Column(String(100), nullable=False)
    signature = Column(String(300), default="")
    first_emoji = Column(String(20), default="")
    mid_emoji = Column(String(20), default="")
    end_emoji = Column(String(20), default="")
    watermark_path = Column(String(500), nullable=True)
    watermark_pos = Column(String(10), default="BR")  # TL | TR | BL | BR | C
    watermark_data = Column(Text, nullable=True)       # base64-encoded PNG bytes
    watermark_enabled = Column(Boolean, default=False)
    category_id = Column(Integer, ForeignKey("topics.id"), nullable=True)
    custom_prompt = Column(Text, default="")  # applied to content at publish time
    active = Column(Boolean, default=True)


class Source(Base):
    __tablename__ = "sources"

    id = Column(Integer, primary_key=True, autoincrement=True)
    type = Column(String(20), nullable=False)
    url_or_handle = Column(String(500), nullable=False)
    language = Column(String(50), default="en")
    filters = Column(Text, default="")
    custom_prompt = Column(Text, default="")
    active = Column(Boolean, default=True)
    added_by = Column(Integer, ForeignKey("users.chat_id"), nullable=True)
    category_id = Column(Integer, ForeignKey("topics.id"), nullable=True)
    target_channel_ids = Column(Text, default="[]")


class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name_fa = Column(String(100), nullable=False)
    name_en = Column(String(100), nullable=False)


class Item(Base):
    __tablename__ = "items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=True)
    source_type = Column(String(20), default="website")
    source_label = Column(String(200), default="")
    title = Column(Text, default="")
    text = Column(Text, default="")
    url = Column(String(1000), nullable=True)
    media_url = Column(String(1000), nullable=True)
    published_at = Column(String(50), nullable=True)
    topic_ids = Column(Text, default="[]")
    status = Column(String(20), default="pending")
    reviewed_by = Column(Integer, ForeignKey("users.chat_id"), nullable=True)
    fetched_at = Column(DateTime, default=datetime.utcnow)
    ai_processed = Column(Boolean, default=False)


class DedupHash(Base):
    __tablename__ = "dedup_hashes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    hash = Column(String(64), unique=True, nullable=False, index=True)
    url = Column(String(1000), nullable=True)
    seen_at = Column(DateTime, default=datetime.utcnow)


class EventLog(Base):
    __tablename__ = "event_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.chat_id"), nullable=True)
    username = Column(String(100), nullable=True)
    action = Column(String(200), nullable=False)
    detail = Column(Text, default="")
    ts = Column(DateTime, default=datetime.utcnow)


class Setting(Base):
    __tablename__ = "settings"

    key = Column(String(100), primary_key=True)
    value = Column(Text, default="")


class RoutingRule(Base):
    """Maps a source topic → destination channel category for auto-routing.

    When an item's topic_ids contains source_topic_id, it is automatically
    published to all channels whose category_id == target_channel_category_id.
    """
    __tablename__ = "routing_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_topic_id = Column(Integer, ForeignKey("topics.id"), nullable=False)
    target_channel_category_id = Column(Integer, ForeignKey("topics.id"), nullable=False)
    active = Column(Boolean, default=True)


# ── Session helpers ────────────────────────────────────────────────────────────

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db() -> None:
    """Create all tables and seed defaults on first run. Safe to call multiple times."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_apply_lightweight_migrations)
    await seed_default_data()


def _apply_lightweight_migrations(conn) -> None:
    """Idempotent ALTER TABLE for columns added after initial deploys.

    SQLAlchemy's `create_all` only creates *new* tables, not new columns on
    existing tables. When users have a persistent DB volume on Railway, new
    columns from app updates won't appear without explicit ALTERs. We add
    them defensively, ignoring 'already exists' errors.
    """
    from sqlalchemy import text as _text
    additions = [
        ("channels", "watermark_data",     "TEXT"),
        ("channels", "watermark_enabled",  "BOOLEAN DEFAULT 0"),
        ("channels", "watermark_pos",      "VARCHAR(10) DEFAULT 'BR'"),
        ("channels", "category_id",        "INTEGER"),
        ("sources",  "category_id",        "INTEGER"),
        ("sources",  "target_channel_ids", "TEXT DEFAULT '[]'"),
        ("items",    "ai_processed",       "BOOLEAN DEFAULT 0"),
        ("channels", "custom_prompt",       "TEXT DEFAULT ''"),
    ]
    for table, col, typ in additions:
        try:
            conn.execute(_text(f"ALTER TABLE {table} ADD COLUMN {col} {typ}"))
        except Exception:
            pass  # column already exists


async def seed_default_data() -> None:
    """Seed sensible defaults on first run only.

    Mirrors the existing dashboard's defaults from src/lib/settings.ts:
    searchTopic = "Iran", twitterHashtags = "Iran, Tehran, IRGC".
    Idempotent — only inserts when the respective tables are empty.
    """
    async with AsyncSessionLocal() as session:
        default_topics = [
            ("Politics",   "سیاست"),
            ("Economy",    "اقتصاد"),
            ("Military",   "نظامی"),
            ("Diplomacy",  "دیپلماسی"),
            ("Nuclear",    "هسته‌ای"),
            ("Society",    "اجتماعی"),
            ("Technology", "فناوری"),
            ("Sports",     "ورزش"),
            ("Health",     "سلامت"),
            ("General",    "عمومی"),
        ]
        existing_topic_names = {
            t.name_en.lower()
            for t in (await session.execute(select(Topic))).scalars().all()
        }
        for en, fa in default_topics:
            if en.lower() not in existing_topic_names:
                session.add(Topic(name_en=en, name_fa=fa))

        sources_count = (await session.execute(select(Source))).scalars().all()
        if not sources_count:
            session.add_all([
                Source(
                    type="website",
                    url_or_handle="news_aggregator",
                    language="en",
                    filters="Iran, Iranian, Tehran, IRGC, Khamenei, Persian Gulf, nuclear",
                    custom_prompt="",
                    active=True,
                ),
                Source(type="twitter", url_or_handle="Iran",   language="en", filters="", custom_prompt="", active=True),
                Source(type="twitter", url_or_handle="Tehran", language="en", filters="", custom_prompt="", active=True),
                Source(type="twitter", url_or_handle="IRGC",   language="en", filters="", custom_prompt="", active=True),
            ])

        await session.commit()


# ── Setting helpers ────────────────────────────────────────────────────────────

async def get_setting(session: AsyncSession, key: str, default: str = "") -> str:
    result = await session.execute(select(Setting).where(Setting.key == key))
    row = result.scalar_one_or_none()
    return row.value if row else default


async def set_setting(session: AsyncSession, key: str, value: str) -> None:
    result = await session.execute(select(Setting).where(Setting.key == key))
    row = result.scalar_one_or_none()
    if row:
        row.value = value
    else:
        session.add(Setting(key=key, value=value))
    await session.commit()


# ── Deduplication helpers ──────────────────────────────────────────────────────

def compute_hash(url: str, title: str) -> str:
    """Generate a dedup hash from URL + normalized title."""
    text = (url or "") + "|" + (title or "").lower().strip()
    return hashlib.sha256(text.encode()).hexdigest()[:40]


async def is_duplicate(session: AsyncSession, url: str, title: str) -> bool:
    h = compute_hash(url, title)
    result = await session.execute(select(DedupHash).where(DedupHash.hash == h))
    return result.scalar_one_or_none() is not None


async def mark_seen(session: AsyncSession, url: str, title: str) -> None:
    h = compute_hash(url, title)
    existing = await session.execute(select(DedupHash).where(DedupHash.hash == h))
    if not existing.scalar_one_or_none():
        session.add(DedupHash(hash=h, url=url))
        await session.commit()


# ── Event log helper ───────────────────────────────────────────────────────────

async def log_event(
    session: AsyncSession,
    user_id: Optional[int],
    username: Optional[str],
    action: str,
    detail: str = "",
    bot=None,
    log_channel_id: Optional[str] = None,
) -> None:
    """Write to event_log table and optionally post to log channel."""
    entry = EventLog(
        user_id=user_id,
        username=username,
        action=action,
        detail=detail,
        ts=datetime.utcnow(),
    )
    session.add(entry)
    await session.commit()

    if bot and log_channel_id:
        try:
            ts = entry.ts.strftime("%H:%M")
            uname = f"@{username}" if username else f"id:{user_id}"
            msg = f"<b>{ts}</b> | {uname} | {action}"
            if detail:
                msg += f"\n<i>{detail}</i>"
            await bot.send_message(log_channel_id, msg, parse_mode="HTML")
        except Exception:
            pass


# ── User helpers ───────────────────────────────────────────────────────────────

def _preset_admin_ids() -> set[int]:
    """Read comma-separated chat IDs from ADMIN_CHAT_IDS env var."""
    raw = os.getenv("ADMIN_CHAT_IDS", "")
    ids: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            ids.add(int(part))
    return ids


async def get_or_create_user(session: AsyncSession, chat_id: int, username: Optional[str]) -> tuple:
    """Return (user, is_new). Auto-promotes first user and any ADMIN_CHAT_IDS to admin."""
    result = await session.execute(select(User).where(User.chat_id == chat_id))
    user = result.scalar_one_or_none()
    if user:
        if username and user.username != username:
            user.username = username
        # Ensure preset admins always have full rights (survives DB resets)
        if chat_id in _preset_admin_ids() and not user.is_admin:
            user.is_admin = True
            user.section_permissions = json.dumps(["review", "channels", "statistics", "settings", "sources"])
        await session.commit()
        return user, False

    count_result = await session.execute(select(User))
    is_first = len(count_result.scalars().all()) == 0
    is_preset_admin = chat_id in _preset_admin_ids()
    grant_admin = is_first or is_preset_admin

    user = User(
        chat_id=chat_id,
        username=username,
        lang="en",
        is_admin=grant_admin,
        section_permissions=json.dumps(["review", "channels", "statistics", "settings", "sources"]) if grant_admin else "[]",
        channel_ids="[]",
    )
    session.add(user)
    await session.commit()
    return user, True
