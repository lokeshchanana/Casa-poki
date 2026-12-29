"""
Social Media Team v3 SQLite Persistence Layer
=============================================
Stores:
  - social_rss_feeds (Prioritized WA State, King, Pierce, Thurston, Snohomish & Rate RSS Registry)
  - social_rss_items (Ingested, date-verified, deduplicated RSS articles + Editorial Council decisions)
  - social_saved_albums (Google Photos shared albums for 1-click Loki & Poki re-sync)
  - social_research_briefs (Structured summaries linked to vetted RSS items)
  - social_media_assets (Expanded 2D vector avatars + Loki/Poki Google Photos + AI-generated visuals)
  - social_posts (rss_item_ids, fact_check_json, visual_style, editorial_rationale, post_category, Postiz/GBP sync)
  - social_feedback_memory (Episodic memory: owner rejection reasons, edit diffs & preferences)
  - social_analytics, social_cadence_rules, social_oauth_tokens, social_ideas
"""

import json
import os
import sqlite3
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence

DATA_DIR = os.environ.get("AGENT_DATA_DIR", "/app/data")
DB_PATH = os.path.join(DATA_DIR, "agent_system.db")
SOCIAL_DIR = os.environ.get("SOCIAL_STORAGE_DIR", "/tank/social")


DEFAULT_WA_RSS_FEEDS: List[Dict[str, Any]] = [
    # --- PRIORITY 1: Core Authoritative WA Real Estate, MLS & Daily Mortgage Rates ---
    {
        "id": "feed_nwmls",
        "name": "NWMLS (Northwest MLS)",
        "url": "https://news.google.com/rss/search?q=site:nwmls.com+OR+%22Northwest+Multiple+Listing+Service%22+(%22Market+Snapshot%22+OR+King+OR+Pierce+OR+Snohomish+OR+Thurston)+when:35d&hl=en-US&gl=US&ceid=US:en",
        "priority": 1,
        "feed_category": "market_data",
        "counties": ["WA State", "King", "Pierce", "Thurston", "Snohomish"],
        "max_age_hours": 840,  # 35 days for official monthly snapshots
        "max_items_per_poll": 6,
        "requires_re_filter": 0,
    },
    {
        "id": "feed_seattle_times_re",
        "name": "The Seattle Times — Real Estate",
        "url": "https://www.seattletimes.com/business/real-estate/feed/",
        "priority": 1,
        "feed_category": "real_estate_news",
        "counties": ["WA State", "King", "Snohomish", "Pierce"],
        "max_age_hours": 168,
        "max_items_per_poll": 6,
        "requires_re_filter": 0,
    },
    {
        "id": "feed_skcr",
        "name": "Seattle King County REALTORS® (SKCR)",
        "url": "https://www.nwrealtor.com/feed/",
        "priority": 1,
        "feed_category": "real_estate_news",
        "counties": ["King", "WA State"],
        "max_age_hours": 168,
        "max_items_per_poll": 4,
        "requires_re_filter": 0,
    },
    {
        "id": "feed_tpcar",
        "name": "Tacoma-Pierce County REALTORS® (TPCAR)",
        "url": "https://www.tpcar.org/feed/",
        "priority": 1,
        "feed_category": "real_estate_news",
        "counties": ["Pierce"],
        "max_age_hours": 336,
        "max_items_per_poll": 4,
        "requires_re_filter": 0,
    },
    {
        "id": "feed_mnd_rates",
        "name": "Mortgage News Daily — Daily Rates",
        "url": "https://www.mortgagenewsdaily.com/rss/rates",
        "priority": 1,
        "feed_category": "mortgage_rates",
        "counties": ["WA State"],
        "max_age_hours": 48,  # Strict 48h freshness for mortgage rates!
        "max_items_per_poll": 4,
        "requires_re_filter": 0,
    },
    {
        "id": "feed_mnd_news",
        "name": "Mortgage News Daily — Housing News",
        "url": "https://www.mortgagenewsdaily.com/rss/news",
        "priority": 1,
        "feed_category": "mortgage_rates",
        "counties": ["WA State"],
        "max_age_hours": 48,
        "max_items_per_poll": 4,
        "requires_re_filter": 0,
    },
    {
        "id": "feed_wcrer",
        "name": "UW Runstad — WA Center for Real Estate Research",
        "url": "https://wcrer.be.uw.edu/feed/",
        "priority": 1,
        "feed_category": "market_data",
        "counties": ["WA State"],
        "max_age_hours": 840,  # 35 days for official quarterly/legislative studies
        "max_items_per_poll": 3,
        "requires_re_filter": 0,
    },
    {
        "id": "feed_urbanist",
        "name": "The Urbanist (Puget Sound Housing & Transit)",
        "url": "https://www.theurbanist.org/feed/",
        "priority": 1,
        "feed_category": "real_estate_news",
        "counties": ["King", "Snohomish", "Pierce", "WA State"],
        "max_age_hours": 168,
        "max_items_per_poll": 5,
        "requires_re_filter": 1,
    },
    # --- PRIORITY 2: County-Specific Real Estate, WA Housing Policy & Research ---
    {
        "id": "feed_wa_standard",
        "name": "Washington State Standard (WA Housing Policy)",
        "url": "https://washingtonstatestandard.com/feed/",
        "priority": 2,
        "feed_category": "local_news_filtered",
        "counties": ["WA State"],
        "max_age_hours": 168,
        "max_items_per_poll": 3,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_everett_herald",
        "name": "The Everett Herald (Snohomish County)",
        "url": "https://www.heraldnet.com/feed/",
        "priority": 2,
        "feed_category": "local_news_filtered",
        "counties": ["Snohomish"],
        "max_age_hours": 168,
        "max_items_per_poll": 3,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_news_tribune_re",
        "name": "The News Tribune — Pierce Real Estate",
        "url": "https://news.google.com/rss/search?q=site:thenewstribune.com+(housing+OR+%22real+estate%22+OR+%22home+prices%22+OR+mortgage+OR+apartments+OR+zoning)+when:7d&hl=en-US&gl=US&ceid=US:en",
        "priority": 2,
        "feed_category": "local_news_filtered",
        "counties": ["Pierce"],
        "max_age_hours": 168,
        "max_items_per_poll": 3,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_jolt_thurston",
        "name": "The JOLT News — Olympia & Thurston Housing",
        "url": "https://news.google.com/rss/search?q=site:thejoltnews.com+(housing+OR+%22real+estate%22+OR+rental+OR+zoning+OR+home+OR+property+OR+development)+when:7d&hl=en-US&gl=US&ceid=US:en",
        "priority": 2,
        "feed_category": "local_news_filtered",
        "counties": ["Thurston"],
        "max_age_hours": 168,
        "max_items_per_poll": 3,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_olympian_re",
        "name": "The Olympian — Thurston Real Estate",
        "url": "https://news.google.com/rss/search?q=site:theolympian.com+(housing+OR+%22real+estate%22+OR+%22home+prices%22+OR+mortgage+OR+apartments+OR+zoning)+when:7d&hl=en-US&gl=US&ceid=US:en",
        "priority": 2,
        "feed_category": "local_news_filtered",
        "counties": ["Thurston"],
        "max_age_hours": 168,
        "max_items_per_poll": 3,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_psbj_re",
        "name": "Puget Sound Business Journal — Real Estate",
        "url": "https://news.google.com/rss/search?q=site:bizjournals.com/seattle+(housing+OR+%22real+estate%22+OR+condo+OR+home+OR+apartments+OR+development)+when:7d&hl=en-US&gl=US&ceid=US:en",
        "priority": 2,
        "feed_category": "local_news_filtered",
        "counties": ["King", "Snohomish", "Pierce"],
        "max_age_hours": 168,
        "max_items_per_poll": 3,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_south_sound_biz",
        "name": "South Sound Business (Pierce & Thurston)",
        "url": "https://www.southsoundbiz.com/search/?f=rss&t=article",
        "priority": 2,
        "feed_category": "local_news_filtered",
        "counties": ["Pierce", "Thurston"],
        "max_age_hours": 168,
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_sound_transit",
        "name": "Sound Transit Platform Blog (Light Rail)",
        "url": "https://www.soundtransit.org/blog/platform/feed",
        "priority": 2,
        "feed_category": "local_news_filtered",
        "counties": ["King", "Snohomish", "Pierce"],
        "max_age_hours": 240,
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_zillow_research",
        "name": "Zillow Research (Seattle HQ)",
        "url": "https://www.zillow.com/research/feed/",
        "priority": 2,
        "feed_category": "real_estate_news",
        "counties": ["WA State", "King"],
        "max_age_hours": 168,
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_calculated_risk",
        "name": "Calculated Risk — Housing Inventory & Data",
        "url": "https://calculatedrisk.substack.com/feed",
        "priority": 2,
        "feed_category": "market_data",
        "counties": ["WA State"],
        "max_age_hours": 168,
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_down_payment_resource",
        "name": "Down Payment Resource — Down Payment Assistance (DPA)",
        "url": "https://downpaymentresource.com/feed/",
        "priority": 2,
        "feed_category": "down_payment_assistance",
        "counties": ["WA State"],
        "max_age_hours": 840,  # ~1-2 posts/month cadence; keep eligible up to 35 days
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    # --- PRIORITY 3: Overflow Hyper-Local Market Sources (Polled only when P1+P2 are quiet) ---
    {
        "id": "feed_housingwire",
        "name": "HousingWire",
        "url": "https://www.housingwire.com/feed/",
        "priority": 3,
        "feed_category": "real_estate_news",
        "counties": ["WA State"],
        "max_age_hours": 96,
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_cascade_pbs",
        "name": "Cascade PBS (WA Housing)",
        "url": "https://www.cascadepbs.org/feed",
        "priority": 3,
        "feed_category": "local_news_filtered",
        "counties": ["WA State", "King"],
        "max_age_hours": 168,
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_sightline",
        "name": "Sightline Institute (PNW Housing Policy)",
        "url": "https://www.sightline.org/feed/",
        "priority": 3,
        "feed_category": "real_estate_news",
        "counties": ["WA State"],
        "max_age_hours": 336,
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_gigharbornow",
        "name": "Gig Harbor Now (Pierce County)",
        "url": "https://www.gigharbornow.org/feed/",
        "priority": 3,
        "feed_category": "local_news_filtered",
        "counties": ["Pierce"],
        "max_age_hours": 168,
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_bellevue_rep",
        "name": "Bellevue Reporter (Eastside King)",
        "url": "https://www.bellevuereporter.com/feed/",
        "priority": 3,
        "feed_category": "local_news_filtered",
        "counties": ["King"],
        "max_age_hours": 168,
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_kent_rep",
        "name": "Kent Reporter (South King)",
        "url": "https://www.kentreporter.com/feed/",
        "priority": 3,
        "feed_category": "local_news_filtered",
        "counties": ["King"],
        "max_age_hours": 168,
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    {
        "id": "feed_edmonds_news",
        "name": "My Edmonds News (South Snohomish)",
        "url": "https://myedmondsnews.com/feed/",
        "priority": 3,
        "feed_category": "local_news_filtered",
        "counties": ["Snohomish"],
        "max_age_hours": 168,
        "max_items_per_poll": 2,
        "requires_re_filter": 1,
    },
    # --- WESTERN WA LOCAL UPDATES POOL (Used ONLY for sparse IG Engagement / Local Update posts) ---
    {
        "id": "feed_king5_local",
        "name": "KING 5 Local (Western WA)",
        "url": "https://www.king5.com/feeds/syndication/rss/news/local",
        "priority": 3,
        "feed_category": "western_wa_lifestyle",
        "counties": ["WA State", "King", "Snohomish", "Pierce"],
        "max_age_hours": 168,
        "max_items_per_poll": 4,
        "requires_re_filter": 0,
    },
    {
        "id": "feed_seattle_met",
        "name": "Seattle Met (PNW Local Life)",
        "url": "https://www.seattlemet.com/feed",
        "priority": 3,
        "feed_category": "western_wa_lifestyle",
        "counties": ["King", "WA State"],
        "max_age_hours": 240,
        "max_items_per_poll": 4,
        "requires_re_filter": 0,
    },
    {
        "id": "feed_south_sound_mag",
        "name": "South Sound Magazine (Pierce & Thurston)",
        "url": "https://www.southsoundmag.com/search/?f=rss&t=article",
        "priority": 3,
        "feed_category": "western_wa_lifestyle",
        "counties": ["Pierce", "Thurston"],
        "max_age_hours": 240,
        "max_items_per_poll": 4,
        "requires_re_filter": 0,
    },
    {
        "id": "feed_fox13_local",
        "name": "FOX 13 Seattle (Western WA)",
        "url": "https://www.fox13seattle.com/rss/category/news",
        "priority": 3,
        "feed_category": "western_wa_lifestyle",
        "counties": ["WA State", "King", "Pierce", "Snohomish"],
        "max_age_hours": 168,
        "max_items_per_poll": 4,
        "requires_re_filter": 0,
    },
]


def _conn() -> sqlite3.Connection:
    os.makedirs(DATA_DIR, exist_ok=True)
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def _now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _ensure_column(c: sqlite3.Connection, table: str, col: str, ddl: str) -> None:
    cols = [r["name"] for r in c.execute(f"PRAGMA table_info({table})").fetchall()]
    if col not in cols:
        c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


def init_social_db() -> None:
    """Create/migrate all social media v3 tables and seed defaults."""
    with _conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS social_rss_feeds (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                url TEXT NOT NULL UNIQUE,
                priority INTEGER NOT NULL DEFAULT 2,
                feed_category TEXT NOT NULL DEFAULT 'real_estate_news',
                counties_json TEXT DEFAULT '["WA State"]',
                max_age_hours INTEGER NOT NULL DEFAULT 168,
                max_items_per_poll INTEGER NOT NULL DEFAULT 4,
                requires_re_filter INTEGER NOT NULL DEFAULT 0,
                enabled INTEGER NOT NULL DEFAULT 1,
                last_fetched_at TEXT DEFAULT '',
                last_status TEXT DEFAULT '',
                last_error TEXT DEFAULT '',
                items_ingested_total INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS social_rss_items (
                id TEXT PRIMARY KEY,
                feed_id TEXT NOT NULL,
                source_name TEXT NOT NULL,
                priority INTEGER DEFAULT 2,
                feed_category TEXT DEFAULT 'real_estate_news',
                guid_hash TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                published_at TEXT NOT NULL,
                fetched_at TEXT NOT NULL,
                counties_json TEXT DEFAULT '[]',
                summary TEXT DEFAULT '',
                full_text TEXT DEFAULT '',
                content_completeness TEXT DEFAULT 'snippet_only',
                relevance_score REAL DEFAULT 0.0,
                vetting_status TEXT NOT NULL DEFAULT 'VETTED',
                vetting_notes TEXT DEFAULT '',
                editorial_decision_json TEXT DEFAULT '{}',
                used_in_post_ids_json TEXT DEFAULT '[]'
            );

            CREATE INDEX IF NOT EXISTS idx_rss_items_status_pub
                ON social_rss_items(vetting_status, published_at DESC);

            CREATE TABLE IF NOT EXISTS social_saved_albums (
                id TEXT PRIMARY KEY,
                album_url TEXT NOT NULL UNIQUE,
                label TEXT DEFAULT 'Loki & Poki Album',
                subject_tag TEXT DEFAULT 'loki_and_poki',
                last_synced_at TEXT DEFAULT '',
                photo_count INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS social_research_briefs (
                id TEXT PRIMARY KEY,
                brief_type TEXT NOT NULL,
                region TEXT DEFAULT 'Greater Seattle, WA',
                title TEXT NOT NULL,
                hook TEXT,
                data_points_json TEXT DEFAULT '[]',
                viral_beat_sheet_json TEXT DEFAULT '[]',
                sources_json TEXT DEFAULT '[]',
                summary TEXT,
                urgency_score REAL DEFAULT 7.5,
                source_channel TEXT DEFAULT 'rss_gatherer',
                framework TEXT DEFAULT 'Editorial',
                created_by TEXT DEFAULT 'social_scout',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS social_media_assets (
                id TEXT PRIMARY KEY,
                asset_type TEXT NOT NULL,
                title TEXT NOT NULL,
                file_path TEXT NOT NULL UNIQUE,
                graded_path TEXT,
                pose_or_tags TEXT DEFAULT '',
                subject_tag TEXT DEFAULT 'loki',
                source TEXT DEFAULT 'local',
                approval_status TEXT DEFAULT 'APPROVED',
                usage_count INTEGER DEFAULT 0,
                avg_engagement REAL DEFAULT 0.0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS social_posts (
                id TEXT PRIMARY KEY,
                campaign_id TEXT,
                platform TEXT NOT NULL,
                archetype TEXT DEFAULT 'editorial_visual',
                pillar TEXT DEFAULT 'market_update',
                visual_mode TEXT DEFAULT 'bespoke_html',
                title TEXT NOT NULL,
                hook TEXT,
                storyline TEXT,
                caption TEXT NOT NULL,
                hashtags TEXT DEFAULT '',
                script_text TEXT DEFAULT '',
                media_paths_json TEXT DEFAULT '[]',
                asset_ids_json TEXT DEFAULT '[]',
                status TEXT DEFAULT 'PENDING_APPROVAL',
                scheduled_for TEXT,
                postiz_post_id TEXT,
                postiz_integration_id TEXT,
                gdrive_export_url TEXT DEFAULT '',
                compliance_json TEXT DEFAULT '{}',
                critic_score REAL DEFAULT 0.0,
                critic_json TEXT DEFAULT '{}',
                sources_json TEXT DEFAULT '[]',
                rss_item_ids_json TEXT DEFAULT '[]',
                fact_check_json TEXT DEFAULT '{}',
                visual_style TEXT DEFAULT '',
                editorial_rationale TEXT DEFAULT '',
                post_category TEXT DEFAULT 'market_update',
                revision_notes TEXT DEFAULT '',
                created_by TEXT DEFAULT 'social_pipeline_v3',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS social_feedback_memory (
                id TEXT PRIMARY KEY,
                post_id TEXT,
                feedback_type TEXT NOT NULL,
                reason_tag TEXT DEFAULT '',
                lesson TEXT NOT NULL,
                platform TEXT DEFAULT '',
                archetype TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS social_analytics (
                id TEXT PRIMARY KEY,
                post_id TEXT,
                external_id TEXT,
                platform TEXT NOT NULL,
                pillar TEXT DEFAULT 'market_update',
                visual_mode TEXT DEFAULT 'real_photo',
                published_at TEXT,
                impressions INTEGER DEFAULT 0,
                reach INTEGER DEFAULT 0,
                likes INTEGER DEFAULT 0,
                comments INTEGER DEFAULT 0,
                shares INTEGER DEFAULT 0,
                saves INTEGER DEFAULT 0,
                engagement_score REAL DEFAULT 0.0,
                raw_json TEXT DEFAULT '{}',
                synced_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS social_cadence_rules (
                id TEXT PRIMARY KEY,
                platform TEXT NOT NULL,
                day_of_week TEXT NOT NULL,
                time_pt TEXT NOT NULL,
                pillar TEXT NOT NULL,
                recommended_format TEXT NOT NULL,
                preferred_visual_mode TEXT NOT NULL,
                confidence REAL DEFAULT 0.78,
                rationale TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS social_oauth_tokens (
                provider TEXT PRIMARY KEY,
                access_token TEXT,
                refresh_token TEXT,
                expires_at TEXT,
                scope TEXT,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS social_ideas (
                id TEXT PRIMARY KEY,
                source_url TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'EVALUATED',
                verdict TEXT NOT NULL DEFAULT 'ADAPT',
                score REAL DEFAULT 0.0,
                recommended_platform TEXT DEFAULT 'instagram_post',
                suggested_pillar TEXT DEFAULT 'local_math',
                suggested_archetype TEXT DEFAULT 'bespoke_editorial',
                evaluation_reason TEXT DEFAULT '',
                proposed_angle TEXT DEFAULT '',
                draft_post_id TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )
        # Safe forward migrations for existing databases
        _ensure_column(c, "social_research_briefs", "urgency_score", "REAL DEFAULT 7.5")
        _ensure_column(c, "social_research_briefs", "source_channel", "TEXT DEFAULT 'rss_gatherer'")
        _ensure_column(c, "social_research_briefs", "framework", "TEXT DEFAULT 'Editorial'")
        _ensure_column(c, "social_media_assets", "approval_status", "TEXT DEFAULT 'APPROVED'")
        # All avatars are pre-approved unless explicitly rejected by the owner
        c.execute("UPDATE social_media_assets SET approval_status = 'APPROVED' WHERE asset_type = 'avatar' AND approval_status = 'PENDING_REVIEW'")
        _ensure_column(c, "social_media_assets", "subject_tag", "TEXT DEFAULT 'loki'")
        _ensure_column(c, "social_posts", "archetype", "TEXT DEFAULT 'bespoke_editorial'")
        _ensure_column(c, "social_posts", "gdrive_export_url", "TEXT DEFAULT ''")
        _ensure_column(c, "social_posts", "critic_score", "REAL DEFAULT 0.0")
        _ensure_column(c, "social_posts", "critic_json", "TEXT DEFAULT '{}'")
        _ensure_column(c, "social_posts", "sources_json", "TEXT DEFAULT '[]'")
        _ensure_column(c, "social_posts", "rss_item_ids_json", "TEXT DEFAULT '[]'")
        _ensure_column(c, "social_posts", "fact_check_json", "TEXT DEFAULT '{}'")
        _ensure_column(c, "social_posts", "visual_style", "TEXT DEFAULT ''")
        _ensure_column(c, "social_posts", "editorial_rationale", "TEXT DEFAULT ''")
        _ensure_column(c, "social_posts", "post_category", "TEXT DEFAULT 'market_update'")

        # Prune DB asset rows whose backing files were removed
        for r in c.execute("SELECT id, file_path FROM social_media_assets").fetchall():
            if not os.path.exists(r["file_path"]):
                c.execute("DELETE FROM social_media_assets WHERE id = ?", (r["id"],))

    _seed_default_rss_feeds()
    _seed_existing_assets()
    _seed_default_cadence()


def _seed_default_rss_feeds() -> None:
    now = _now_iso()
    with _conn() as c:
        for fd in DEFAULT_WA_RSS_FEEDS:
            c.execute(
                """
                INSERT OR IGNORE INTO social_rss_feeds
                (id, name, url, priority, feed_category, counties_json, max_age_hours,
                 max_items_per_poll, requires_re_filter, enabled, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    fd["id"],
                    fd["name"],
                    fd["url"],
                    int(fd["priority"]),
                    fd["feed_category"],
                    json.dumps(fd.get("counties") or ["WA State"]),
                    int(fd["max_age_hours"]),
                    int(fd["max_items_per_poll"]),
                    int(fd.get("requires_re_filter", 0)),
                    now,
                ),
            )


def _seed_existing_assets() -> None:
    now = _now_iso()
    avatar_dir = os.path.join(SOCIAL_DIR, "avatars")
    photo_dir = os.path.join(SOCIAL_DIR, "photos")
    gen_dir = os.path.join(SOCIAL_DIR, "generated")
    sticker_dir = os.path.join(SOCIAL_DIR, "stickers")
    entries = []
    if os.path.isdir(avatar_dir):
        for fn in sorted(os.listdir(avatar_dir)):
            if fn.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                full = os.path.join(avatar_dir, fn)
                pose_slug = os.path.splitext(fn)[0].replace("loki_avatar_", "").replace("loki_vec_", "")
                pose_title = pose_slug.replace("_", " ").title()
                st = "MASTER" if "master" in fn.lower() else "APPROVED"
                entries.append(("avatar", f"Loki Avatar — {pose_title}", full, pose_slug.lower(), "loki", "antigravity", st))
    if os.path.isdir(photo_dir):
        for fn in sorted(os.listdir(photo_dir)):
            if fn.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                full = os.path.join(photo_dir, fn)
                low = fn.lower()
                if "loki_and_poki" in low or "both" in low:
                    subj = "loki_and_poki"
                elif "poki" in low:
                    subj = "poki"
                elif "neighborhood" in low:
                    subj = "neighborhood"
                elif "home" in low:
                    subj = "home"
                else:
                    subj = "loki"
                label = os.path.splitext(fn)[0].replace("_", " ").replace("-", " ").title()
                entries.append(("photo", label, full, f"personal,{subj}", subj, "seed", "APPROVED"))
    if os.path.isdir(gen_dir):
        for fn in sorted(os.listdir(gen_dir)):
            if fn.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                full = os.path.join(gen_dir, fn)
                label = os.path.splitext(fn)[0].replace("_", " ").replace("-", " ").title()
                entries.append(("generated", f"Generated — {label}", full, "ai_art,bespoke", "generated", "ai_studio", "APPROVED"))
    if os.path.isdir(sticker_dir):
        for fn in sorted(os.listdir(sticker_dir)):
            low = fn.lower()
            if low.endswith((".mp4", ".webm", ".gif", ".png", ".jpg", ".jpeg", ".webp")):
                full = os.path.join(sticker_dir, fn)
                stem = os.path.splitext(fn)[0]
                label = stem.replace("loki_", "Loki ").replace("_", " ").replace("-", " ").title()
                tags = ["sticker", "reel"]
                if low.endswith((".mp4", ".webm")):
                    tags.append("video")
                if low.endswith(".webm") or "transparent" in low:
                    tags.append("transparent")
                if "greenscreen" in low:
                    tags.append("green_screen")
                if "preview" in low:
                    tags.append("preview")
                if low.endswith(".png"):
                    tags.append("cutout")
                if "cx5" in low:
                    tags.append("cx5")
                entries.append(("sticker", label, full, ",".join(tags), "loki", "reel_engine", "APPROVED"))

    if not entries:
        return
    with _conn() as c:
        for asset_type, title, fpath, tags, subj, src, st in entries:
            c.execute(
                """
                INSERT OR IGNORE INTO social_media_assets
                (id, asset_type, title, file_path, pose_or_tags, subject_tag, source, approval_status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (f"ast_{uuid.uuid4().hex[:10]}", asset_type, title, fpath, tags, subj, src, st, now),
            )


def _seed_default_cadence() -> None:
    with _conn() as c:
        count = c.execute("SELECT COUNT(*) FROM social_cadence_rules").fetchone()[0]
        if count > 0:
            return
        now = _now_iso()
        baseline = [
            ("instagram_post", "Mon", "11:00", "market_update", "4:5 Bespoke Visual Market Takeaway (RSS-Verified)", "bespoke_html", 0.88, "2-3 IG posts/week target. Visual-first storytelling grounded in vetted WA RSS feeds."),
            ("instagram_carousel", "Wed", "17:00", "local_math", "4:5 Compact Visual Story (3-5 slides, non-template)", "animated_avatar", 0.86, "Mid-week high-save visual explainer; falls back to humor/Western WA local post if RSS is quiet."),
            ("instagram_post", "Fri", "12:00", "ig_reminder_engagement", "4:5 Humor / Loki & Poki / Western WA Local Update", "real_photo", 0.83, "Gap-filler engagement post (far and few in-between) only when weekly IG count < 2-3."),
            ("twitter", "Daily", "08:30", "market_update", "Fluid RSS-Verified Market & Rate Commentary (Text or Visual)", "text_only", 0.90, "Team decides volume (0 to many/day, spaced >=60m) & text vs image based on fresh vetted WA RSS."),
            ("twitter", "Daily", "15:30", "market_update", "Afternoon County / Policy / Rate Pulse (Text or Chart)", "text_only", 0.85, "Second RSS Editorial Council sweep; cites verified publication + date."),
            ("gbp_post", "On-Demand", "09:00", "local_seo_gbp", "4:3 Local SEO Update -> Google Drive Drop", "real_photo", 0.82, "On-demand hyper-local WA city update exported to Google Drive for Gemini Web."),
        ]
        for plat, dow, tpt, pil, fmt, vmode, conf, rat in baseline:
            c.execute(
                """
                INSERT INTO social_cadence_rules
                (id, platform, day_of_week, time_pt, pillar, recommended_format, preferred_visual_mode, confidence, rationale, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (f"cad_{uuid.uuid4().hex[:8]}", plat, dow, tpt, pil, fmt, vmode, conf, rat, now),
            )


# ---------------------------------------------------------------------------
# Vetted WA RSS Feed Registry & Ingested Items
# ---------------------------------------------------------------------------

def list_rss_feeds(enabled_only: bool = False, max_priority: Optional[int] = None, category: Optional[str] = None) -> List[Dict[str, Any]]:
    with _conn() as c:
        q = "SELECT * FROM social_rss_feeds WHERE 1=1"
        params: List[Any] = []
        if enabled_only:
            q += " AND enabled = 1"
        if max_priority is not None:
            q += " AND priority <= ?"
            params.append(int(max_priority))
        if category:
            q += " AND feed_category = ?"
            params.append(category)
        q += " ORDER BY priority ASC, name ASC"
        rows = c.execute(q, params).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["counties"] = json.loads(d.pop("counties_json", "[]") or "[]")
        d["enabled"] = bool(d.get("enabled", 1))
        d["requires_re_filter"] = bool(d.get("requires_re_filter", 0))
        out.append(d)
    return out


def upsert_rss_feed(
    name: str,
    url: str,
    priority: int = 2,
    feed_category: str = "real_estate_news",
    counties: Optional[List[str]] = None,
    max_age_hours: int = 168,
    max_items_per_poll: int = 3,
    requires_re_filter: bool = True,
    enabled: bool = True,
    feed_id: Optional[str] = None,
) -> Dict[str, Any]:
    now = _now_iso()
    fid = feed_id or f"feed_{uuid.uuid4().hex[:10]}"
    clean_url = url.strip()
    with _conn() as c:
        existing = c.execute("SELECT id FROM social_rss_feeds WHERE url = ? OR id = ?", (clean_url, fid)).fetchone()
        if existing:
            fid = existing["id"]
            c.execute(
                """
                UPDATE social_rss_feeds
                SET name=?, url=?, priority=?, feed_category=?, counties_json=?,
                    max_age_hours=?, max_items_per_poll=?, requires_re_filter=?, enabled=?
                WHERE id=?
                """,
                (
                    name.strip(),
                    clean_url,
                    int(priority),
                    feed_category,
                    json.dumps(counties or ["WA State"]),
                    int(max_age_hours),
                    int(max_items_per_poll),
                    1 if requires_re_filter else 0,
                    1 if enabled else 0,
                    fid,
                ),
            )
        else:
            c.execute(
                """
                INSERT INTO social_rss_feeds
                (id, name, url, priority, feed_category, counties_json, max_age_hours,
                 max_items_per_poll, requires_re_filter, enabled, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fid,
                    name.strip(),
                    clean_url,
                    int(priority),
                    feed_category,
                    json.dumps(counties or ["WA State"]),
                    int(max_age_hours),
                    int(max_items_per_poll),
                    1 if requires_re_filter else 0,
                    1 if enabled else 0,
                    now,
                ),
            )
        row = c.execute("SELECT * FROM social_rss_feeds WHERE id = ?", (fid,)).fetchone()
    d = dict(row)
    d["counties"] = json.loads(d.pop("counties_json", "[]") or "[]")
    d["enabled"] = bool(d.get("enabled", 1))
    d["requires_re_filter"] = bool(d.get("requires_re_filter", 0))
    return d


def update_rss_feed(feed_id: str, **fields: Any) -> Optional[Dict[str, Any]]:
    allowed = {"name", "priority", "feed_category", "counties_json", "max_age_hours", "max_items_per_poll", "requires_re_filter", "enabled"}
    updates: Dict[str, Any] = {}
    for k, v in fields.items():
        if k == "counties" and isinstance(v, list):
            updates["counties_json"] = json.dumps(v)
        elif k in allowed:
            if k in ("enabled", "requires_re_filter"):
                updates[k] = 1 if v else 0
            else:
                updates[k] = v
    if not updates:
        return None
    cols = ", ".join(f"{k} = ?" for k in updates.keys())
    with _conn() as c:
        c.execute(f"UPDATE social_rss_feeds SET {cols} WHERE id = ?", list(updates.values()) + [feed_id])
        row = c.execute("SELECT * FROM social_rss_feeds WHERE id = ?", (feed_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["counties"] = json.loads(d.pop("counties_json", "[]") or "[]")
    d["enabled"] = bool(d.get("enabled", 1))
    d["requires_re_filter"] = bool(d.get("requires_re_filter", 0))
    return d


def delete_rss_feed(feed_id: str) -> bool:
    with _conn() as c:
        cur = c.execute("DELETE FROM social_rss_feeds WHERE id = ?", (feed_id,))
        return cur.rowcount > 0


def record_feed_poll_result(feed_id: str, ok: bool, new_items: int = 0, error: str = "") -> None:
    now = _now_iso()
    with _conn() as c:
        c.execute(
            """
            UPDATE social_rss_feeds
            SET last_fetched_at = ?, last_status = ?, last_error = ?,
                items_ingested_total = items_ingested_total + ?
            WHERE id = ?
            """,
            (now, "OK" if ok else "ERROR", (error or "")[:240], int(new_items), feed_id),
        )


def upsert_rss_item(
    feed_id: str,
    source_name: str,
    priority: int,
    feed_category: str,
    guid_hash: str,
    title: str,
    url: str,
    published_at: str,
    counties: List[str],
    summary: str = "",
    full_text: str = "",
    content_completeness: str = "snippet_only",
    relevance_score: float = 0.0,
    vetting_status: str = "VETTED",
    vetting_notes: str = "",
) -> Dict[str, Any]:
    now = _now_iso()
    with _conn() as c:
        existing = c.execute("SELECT * FROM social_rss_items WHERE guid_hash = ?", (guid_hash,)).fetchone()
        if existing:
            # Upgrade full_text if we fetched richer content than before
            if full_text and len(full_text) > len(existing["full_text"] or ""):
                c.execute(
                    "UPDATE social_rss_items SET full_text = ?, content_completeness = ? WHERE id = ?",
                    (full_text, content_completeness, existing["id"]),
                )
            row = c.execute("SELECT * FROM social_rss_items WHERE id = ?", (existing["id"],)).fetchone()
            out = _decode_rss_item(row)
            out["is_new"] = False
            return out

        iid = f"rss_{uuid.uuid4().hex[:10]}"
        c.execute(
            """
            INSERT INTO social_rss_items
            (id, feed_id, source_name, priority, feed_category, guid_hash, title, url,
             published_at, fetched_at, counties_json, summary, full_text,
             content_completeness, relevance_score, vetting_status, vetting_notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                iid,
                feed_id,
                source_name,
                int(priority),
                feed_category,
                guid_hash,
                title,
                url,
                published_at,
                now,
                json.dumps(counties),
                summary,
                full_text,
                content_completeness,
                float(relevance_score),
                vetting_status,
                vetting_notes,
            ),
        )
        row = c.execute("SELECT * FROM social_rss_items WHERE id = ?", (iid,)).fetchone()
    out = _decode_rss_item(row)
    out["is_new"] = True
    return out


def _decode_rss_item(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    d["counties"] = json.loads(d.pop("counties_json", "[]") or "[]")
    d["editorial_decision"] = json.loads(d.pop("editorial_decision_json", "{}") or "{}")
    d["used_in_post_ids"] = json.loads(d.pop("used_in_post_ids_json", "[]") or "[]")
    return d


def get_rss_item(item_id: str) -> Optional[Dict[str, Any]]:
    with _conn() as c:
        row = c.execute("SELECT * FROM social_rss_items WHERE id = ?", (item_id,)).fetchone()
    return _decode_rss_item(row) if row else None


def get_rss_items_by_ids(item_ids: Sequence[str]) -> List[Dict[str, Any]]:
    ids = [i for i in item_ids if i]
    if not ids:
        return []
    placeholders = ",".join("?" for _ in ids)
    with _conn() as c:
        rows = c.execute(f"SELECT * FROM social_rss_items WHERE id IN ({placeholders})", ids).fetchall()
    return [_decode_rss_item(r) for r in rows]


def list_rss_items(
    vetting_status: Optional[str] = None,
    feed_category: Optional[str] = None,
    exclude_lifestyle: bool = False,
    limit: int = 40,
) -> List[Dict[str, Any]]:
    with _conn() as c:
        q = "SELECT * FROM social_rss_items WHERE 1=1"
        params: List[Any] = []
        if vetting_status and vetting_status != "ALL":
            q += " AND vetting_status = ?"
            params.append(vetting_status)
        if feed_category:
            q += " AND feed_category = ?"
            params.append(feed_category)
        if exclude_lifestyle:
            q += " AND feed_category != 'western_wa_lifestyle'"
        q += " ORDER BY priority ASC, published_at DESC LIMIT ?"
        params.append(int(limit))
        rows = c.execute(q, params).fetchall()
    return [_decode_rss_item(r) for r in rows]


def update_rss_item_decision(
    item_id: str,
    vetting_status: str,
    decision: Optional[Dict[str, Any]] = None,
    vetting_notes: Optional[str] = None,
    post_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    item = get_rss_item(item_id)
    if not item:
        return None
    post_ids = list(item.get("used_in_post_ids") or [])
    if post_id and post_id not in post_ids:
        post_ids.append(post_id)
    new_dec = decision if decision is not None else item.get("editorial_decision") or {}
    notes = vetting_notes if vetting_notes is not None else item.get("vetting_notes", "")
    with _conn() as c:
        c.execute(
            """
            UPDATE social_rss_items
            SET vetting_status = ?, editorial_decision_json = ?, used_in_post_ids_json = ?, vetting_notes = ?
            WHERE id = ?
            """,
            (vetting_status, json.dumps(new_dec), json.dumps(post_ids), notes, item_id),
        )
    return get_rss_item(item_id)


# ---------------------------------------------------------------------------
# Saved Google Photos Shared Albums
# ---------------------------------------------------------------------------

def save_shared_album(album_url: str, label: str = "Loki & Poki Album", subject_tag: str = "loki_and_poki", photo_count: int = 0) -> Dict[str, Any]:
    now = _now_iso()
    clean_url = album_url.strip()
    with _conn() as c:
        existing = c.execute("SELECT id FROM social_saved_albums WHERE album_url = ?", (clean_url,)).fetchone()
        if existing:
            c.execute(
                "UPDATE social_saved_albums SET label=?, subject_tag=?, last_synced_at=?, photo_count=? WHERE id=?",
                (label, subject_tag, now, int(photo_count), existing["id"]),
            )
            row = c.execute("SELECT * FROM social_saved_albums WHERE id = ?", (existing["id"],)).fetchone()
            return dict(row)
        aid = f"alb_{uuid.uuid4().hex[:8]}"
        c.execute(
            """
            INSERT INTO social_saved_albums (id, album_url, label, subject_tag, last_synced_at, photo_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (aid, clean_url, label, subject_tag, now, int(photo_count), now),
        )
        row = c.execute("SELECT * FROM social_saved_albums WHERE id = ?", (aid,)).fetchone()
    return dict(row)


def list_saved_albums() -> List[Dict[str, Any]]:
    with _conn() as c:
        rows = c.execute("SELECT * FROM social_saved_albums ORDER BY last_synced_at DESC").fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Research Briefs (Backwards-compatible summary records)
# ---------------------------------------------------------------------------

def save_research_brief(
    brief_type: str,
    title: str,
    region: str = "Greater Seattle, WA",
    hook: str = "",
    data_points: Optional[List[str]] = None,
    viral_beat_sheet: Optional[List[Dict[str, Any]]] = None,
    sources: Optional[List[str]] = None,
    summary: str = "",
    urgency_score: float = 7.5,
    source_channel: str = "rss_gatherer",
    framework: str = "Editorial",
    created_by: str = "social_scout",
) -> Dict[str, Any]:
    bid = f"brf_{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    with _conn() as c:
        c.execute(
            """
            INSERT INTO social_research_briefs
            (id, brief_type, region, title, hook, data_points_json, viral_beat_sheet_json,
             sources_json, summary, urgency_score, source_channel, framework, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                bid, brief_type, region, title, hook,
                json.dumps(data_points or []),
                json.dumps(viral_beat_sheet or []),
                json.dumps(sources or []),
                summary, float(urgency_score), source_channel, framework, created_by, now,
            ),
        )
    return {
        "id": bid, "brief_type": brief_type, "region": region, "title": title,
        "hook": hook, "urgency_score": urgency_score, "source_channel": source_channel,
        "framework": framework, "data_points": data_points or [], "sources": sources or [],
        "summary": summary, "created_at": now,
    }


def list_research_briefs(limit: int = 20) -> List[Dict[str, Any]]:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM social_research_briefs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["data_points"] = json.loads(d.pop("data_points_json", "[]") or "[]")
        d["viral_beat_sheet"] = json.loads(d.pop("viral_beat_sheet_json", "[]") or "[]")
        d["sources"] = json.loads(d.pop("sources_json", "[]") or "[]")
        out.append(d)
    return out


# ---------------------------------------------------------------------------
# Media Assets (Avatars + Loki & Poki Photos + Generated Visuals)
# ---------------------------------------------------------------------------

def register_media_asset(
    asset_type: str,
    title: str,
    file_path: str,
    pose_or_tags: str = "",
    source: str = "local",
    graded_path: Optional[str] = None,
    subject_tag: str = "loki",
    approval_status: Optional[str] = None,
) -> Dict[str, Any]:
    now = _now_iso()
    default_st = approval_status or ("APPROVED" if asset_type != "avatar" else "APPROVED")
    with _conn() as c:
        existing = c.execute("SELECT * FROM social_media_assets WHERE file_path = ?", (file_path,)).fetchone()
        if existing:
            c.execute(
                "UPDATE social_media_assets SET title=?, pose_or_tags=?, subject_tag=?, graded_path=COALESCE(?, graded_path) WHERE id=?",
                (title, pose_or_tags, subject_tag, graded_path, existing["id"]),
            )
            return dict(c.execute("SELECT * FROM social_media_assets WHERE id = ?", (existing["id"],)).fetchone())
        aid = f"ast_{uuid.uuid4().hex[:10]}"
        c.execute(
            """
            INSERT INTO social_media_assets
            (id, asset_type, title, file_path, graded_path, pose_or_tags, subject_tag, source, approval_status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (aid, asset_type, title, file_path, graded_path, pose_or_tags, subject_tag, source, default_st, now),
        )
    return {
        "id": aid, "asset_type": asset_type, "title": title, "file_path": file_path,
        "subject_tag": subject_tag, "source": source, "approval_status": default_st, "created_at": now,
    }


def list_media_assets(asset_type: Optional[str] = None, subject_tag: Optional[str] = None) -> List[Dict[str, Any]]:
    _seed_existing_assets()
    with _conn() as c:
        query = "SELECT * FROM social_media_assets WHERE 1=1"
        params: List[Any] = []
        if asset_type and asset_type != "all":
            query += " AND asset_type = ?"
            params.append(asset_type)
        if subject_tag and subject_tag != "all":
            query += " AND subject_tag = ?"
            params.append(subject_tag)
        query += " ORDER BY asset_type ASC, usage_count ASC, created_at DESC"
        rows = c.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_media_asset(asset_id: str) -> Optional[Dict[str, Any]]:
    with _conn() as c:
        r = c.execute("SELECT * FROM social_media_assets WHERE id = ?", (asset_id,)).fetchone()
    return dict(r) if r else None


def update_media_asset_status(asset_id: str, approval_status: str, subject_tag: Optional[str] = None) -> Optional[Dict[str, Any]]:
    allowed = {"MASTER", "APPROVED", "PENDING_REVIEW", "REJECTED"}
    if approval_status not in allowed:
        raise ValueError(f"Invalid approval_status: {approval_status}")
    with _conn() as c:
        if approval_status == "MASTER":
            c.execute("UPDATE social_media_assets SET approval_status = 'APPROVED' WHERE asset_type = 'avatar' AND approval_status = 'MASTER'")
        if subject_tag:
            c.execute("UPDATE social_media_assets SET approval_status = ?, subject_tag = ? WHERE id = ?", (approval_status, subject_tag, asset_id))
        else:
            c.execute("UPDATE social_media_assets SET approval_status = ? WHERE id = ?", (approval_status, asset_id))
    return get_media_asset(asset_id)


def delete_media_asset(asset_id: str, remove_file: bool = True) -> bool:
    asset = get_media_asset(asset_id)
    if not asset:
        return False
    fpath = asset.get("file_path") or ""
    if remove_file and fpath and os.path.exists(fpath) and "/avatar_refs/" not in fpath:
        try:
            os.remove(fpath)
        except Exception:
            pass
    with _conn() as c:
        c.execute("DELETE FROM social_media_assets WHERE id = ?", (asset_id,))
    return True


# ---------------------------------------------------------------------------
# Episodic Feedback Memory
# ---------------------------------------------------------------------------

def record_feedback_memory(
    feedback_type: str,
    lesson: str,
    post_id: str = "",
    reason_tag: str = "",
    platform: str = "",
    archetype: str = "",
) -> Dict[str, Any]:
    fid = f"fbm_{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    with _conn() as c:
        c.execute(
            """
            INSERT INTO social_feedback_memory
            (id, post_id, feedback_type, reason_tag, lesson, platform, archetype, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (fid, post_id, feedback_type, reason_tag, lesson, platform, archetype, now),
        )
    return {"id": fid, "feedback_type": feedback_type, "reason_tag": reason_tag, "lesson": lesson, "created_at": now}


def list_feedback_memory(limit: int = 12) -> List[Dict[str, Any]]:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM social_feedback_memory ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Social Posts & Approval Queue + Cadence Helpers
# ---------------------------------------------------------------------------

def _decode_post(r: sqlite3.Row) -> Dict[str, Any]:
    d = dict(r)
    d["media_paths"] = json.loads(d.pop("media_paths_json", "[]") or "[]")
    d["asset_ids"] = json.loads(d.pop("asset_ids_json", "[]") or "[]")
    d["compliance"] = json.loads(d.pop("compliance_json", "{}") or "{}")
    d["critic"] = json.loads(d.pop("critic_json", "{}") or "{}")
    d["sources"] = json.loads(d.pop("sources_json", "[]") or "[]")
    d["rss_item_ids"] = json.loads(d.pop("rss_item_ids_json", "[]") or "[]")
    d["fact_check"] = json.loads(d.pop("fact_check_json", "{}") or "{}")
    return d


def create_social_post(
    platform: str,
    title: str,
    caption: str,
    archetype: str = "bespoke_editorial",
    pillar: str = "market_update",
    visual_mode: str = "bespoke_html",
    hook: str = "",
    storyline: str = "",
    hashtags: str = "",
    script_text: str = "",
    media_paths: Optional[List[str]] = None,
    asset_ids: Optional[List[str]] = None,
    status: str = "PENDING_APPROVAL",
    scheduled_for: Optional[str] = None,
    compliance: Optional[Dict[str, Any]] = None,
    critic_score: float = 0.0,
    critic_report: Optional[Dict[str, Any]] = None,
    sources: Optional[List[str]] = None,
    rss_item_ids: Optional[List[str]] = None,
    fact_check: Optional[Dict[str, Any]] = None,
    visual_style: str = "",
    editorial_rationale: str = "",
    post_category: str = "market_update",
    campaign_id: Optional[str] = None,
    created_by: str = "social_pipeline_v3",
) -> Dict[str, Any]:
    pid = f"pst_{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    with _conn() as c:
        c.execute(
            """
            INSERT INTO social_posts
            (id, campaign_id, platform, archetype, pillar, visual_mode, title, hook, storyline, caption,
             hashtags, script_text, media_paths_json, asset_ids_json, status, scheduled_for,
             compliance_json, critic_score, critic_json, sources_json, rss_item_ids_json,
             fact_check_json, visual_style, editorial_rationale, post_category,
             created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pid,
                campaign_id or f"cmp_{uuid.uuid4().hex[:8]}",
                platform,
                archetype,
                pillar,
                visual_mode,
                title,
                hook,
                storyline,
                caption,
                hashtags,
                script_text,
                json.dumps(media_paths or []),
                json.dumps(asset_ids or []),
                status,
                scheduled_for,
                json.dumps(compliance or {}),
                float(critic_score),
                json.dumps(critic_report or {}),
                json.dumps(sources or []),
                json.dumps(rss_item_ids or []),
                json.dumps(fact_check or {}),
                visual_style,
                editorial_rationale,
                post_category,
                created_by,
                now,
                now,
            ),
        )
        for aid in (asset_ids or []):
            c.execute("UPDATE social_media_assets SET usage_count = usage_count + 1 WHERE id = ?", (aid,))
    return get_social_post(pid) or {"id": pid}


def get_social_post(post_id: str) -> Optional[Dict[str, Any]]:
    with _conn() as c:
        r = c.execute("SELECT * FROM social_posts WHERE id = ?", (post_id,)).fetchone()
    return _decode_post(r) if r else None


def list_social_posts(status: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    with _conn() as c:
        if status and status != "ALL":
            rows = c.execute(
                "SELECT * FROM social_posts WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                (status, limit),
            ).fetchall()
        else:
            rows = c.execute("SELECT * FROM social_posts ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [_decode_post(r) for r in rows]


def count_recent_instagram_posts(days: int = 7) -> int:
    """Count active/approved/pending Instagram posts created within the last `days` days."""
    cutoff = (datetime.utcnow() - timedelta(days=days)).replace(microsecond=0).isoformat() + "Z"
    with _conn() as c:
        row = c.execute(
            """
            SELECT COUNT(*) FROM social_posts
            WHERE (platform LIKE 'instagram%' OR platform = 'market_infographic')
              AND status IN ('PENDING_APPROVAL', 'APPROVED', 'SCHEDULED_POSTIZ', 'PUBLISHED')
              AND created_at >= ?
            """,
            (cutoff,),
        ).fetchone()
    return int(row[0] or 0)


def get_last_reminder_post_age_days() -> Optional[float]:
    """Days elapsed since the most recent IG reminder/engagement post (humor or western WA local)."""
    with _conn() as c:
        row = c.execute(
            """
            SELECT created_at FROM social_posts
            WHERE post_category IN ('ig_reminder_humor', 'ig_reminder_local')
              AND status NOT IN ('REJECTED', 'FACT_CHECK_BLOCKED')
            ORDER BY created_at DESC LIMIT 1
            """
        ).fetchone()
    if not row or not row["created_at"]:
        return None
    try:
        dt = datetime.fromisoformat(row["created_at"].replace("Z", ""))
        return (datetime.utcnow() - dt).total_seconds() / 86400.0
    except Exception:
        return None


def get_last_reminder_category() -> str:
    """Returns last reminder category so humor & western WA local updates alternate naturally."""
    with _conn() as c:
        row = c.execute(
            """
            SELECT post_category FROM social_posts
            WHERE post_category IN ('ig_reminder_humor', 'ig_reminder_local')
              AND status NOT IN ('REJECTED', 'FACT_CHECK_BLOCKED')
            ORDER BY created_at DESC LIMIT 1
            """
        ).fetchone()
    return str(row["post_category"]) if row else ""


def get_recent_visual_styles(limit: int = 5) -> List[str]:
    """Returns the last N visual_style tags used so Leo Bennett never repeats a look."""
    with _conn() as c:
        rows = c.execute(
            """
            SELECT visual_style FROM social_posts
            WHERE visual_style != '' AND status NOT IN ('REJECTED', 'FACT_CHECK_BLOCKED')
            ORDER BY created_at DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [r["visual_style"] for r in rows if r["visual_style"]]


def update_social_post(post_id: str, **fields: Any) -> Optional[Dict[str, Any]]:
    allowed = {
        "caption", "hashtags", "title", "hook", "storyline", "status",
        "scheduled_for", "postiz_post_id", "postiz_integration_id",
        "gdrive_export_url", "revision_notes", "compliance_json",
        "media_paths_json", "asset_ids_json", "critic_score", "critic_json", "archetype",
        "rss_item_ids_json", "fact_check_json", "visual_style",
        "editorial_rationale", "post_category", "visual_mode",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_social_post(post_id)
    updates["updated_at"] = _now_iso()
    cols = ", ".join(f"{k} = ?" for k in updates.keys())
    vals = list(updates.values()) + [post_id]
    with _conn() as c:
        c.execute(f"UPDATE social_posts SET {cols} WHERE id = ?", vals)
    return get_social_post(post_id)


def delete_social_post(post_id: str) -> bool:
    post = get_social_post(post_id)
    if not post:
        return False
    for mp in post.get("media_paths", []):
        if mp and os.path.exists(mp) and ("/renders/" in mp or "/generated/" in mp):
            try:
                os.remove(mp)
            except Exception:
                pass
    with _conn() as c:
        c.execute("DELETE FROM social_posts WHERE id = ?", (post_id,))
    return True


# ---------------------------------------------------------------------------
# Analytics & Cadence
# ---------------------------------------------------------------------------

def record_analytics_metric(
    platform: str,
    pillar: str = "market_update",
    visual_mode: str = "real_photo",
    impressions: int = 0,
    reach: int = 0,
    likes: int = 0,
    comments: int = 0,
    shares: int = 0,
    saves: int = 0,
    post_id: Optional[str] = None,
    external_id: Optional[str] = None,
    published_at: Optional[str] = None,
    raw: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    score = round((likes * 1.0) + (comments * 3.0) + (shares * 5.0) + (saves * 5.0), 2)
    aid = f"anl_{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    with _conn() as c:
        if external_id:
            existing = c.execute("SELECT id FROM social_analytics WHERE external_id = ?", (external_id,)).fetchone()
            if existing:
                c.execute(
                    """
                    UPDATE social_analytics
                    SET impressions=?, reach=?, likes=?, comments=?, shares=?, saves=?, engagement_score=?, synced_at=?
                    WHERE id=?
                    """,
                    (impressions, reach, likes, comments, shares, saves, score, now, existing["id"]),
                )
                return {"id": existing["id"], "engagement_score": score}
        c.execute(
            """
            INSERT INTO social_analytics
            (id, post_id, external_id, platform, pillar, visual_mode, published_at,
             impressions, reach, likes, comments, shares, saves, engagement_score, raw_json, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                aid, post_id, external_id, platform, pillar, visual_mode,
                published_at or now, impressions, reach, likes, comments, shares, saves,
                score, json.dumps(raw or {}), now,
            ),
        )
    return {"id": aid, "engagement_score": score}


def get_analytics_summary() -> Dict[str, Any]:
    with _conn() as c:
        rows = c.execute("SELECT * FROM social_analytics ORDER BY published_at DESC LIMIT 200").fetchall()
    items = [dict(r) for r in rows]
    by_platform: Dict[str, Dict[str, Any]] = {}
    by_visual: Dict[str, Dict[str, Any]] = {}
    by_pillar: Dict[str, Dict[str, Any]] = {}

    for it in items:
        for bucket, key in [(by_platform, it["platform"]), (by_visual, it["visual_mode"]), (by_pillar, it["pillar"])]:
            b = bucket.setdefault(key, {"count": 0, "total_score": 0.0, "impressions": 0, "likes": 0, "saves": 0, "shares": 0})
            b["count"] += 1
            b["total_score"] += float(it["engagement_score"] or 0)
            b["impressions"] += int(it["impressions"] or 0)
            b["likes"] += int(it["likes"] or 0)
            b["saves"] += int(it["saves"] or 0)
            b["shares"] += int(it["shares"] or 0)

    for bucket in (by_platform, by_visual, by_pillar):
        for k, b in bucket.items():
            b["avg_score"] = round(b["total_score"] / max(b["count"], 1), 2)

    return {
        "total_tracked_posts": len(items),
        "by_platform": by_platform,
        "by_visual_mode": by_visual,
        "by_pillar": by_pillar,
        "recent": items[:15],
    }


def list_cadence_rules() -> List[Dict[str, Any]]:
    with _conn() as c:
        rows = c.execute("SELECT * FROM social_cadence_rules ORDER BY platform, day_of_week").fetchall()
    return [dict(r) for r in rows]


def replace_cadence_rules(rules: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    now = _now_iso()
    with _conn() as c:
        c.execute("DELETE FROM social_cadence_rules")
        for r in rules:
            c.execute(
                """
                INSERT INTO social_cadence_rules
                (id, platform, day_of_week, time_pt, pillar, recommended_format, preferred_visual_mode, confidence, rationale, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"cad_{uuid.uuid4().hex[:8]}",
                    r["platform"], r["day_of_week"], r["time_pt"], r["pillar"],
                    r["recommended_format"], r["preferred_visual_mode"],
                    float(r.get("confidence", 0.78)), r.get("rationale", ""), now,
                ),
            )
    return list_cadence_rules()


def save_oauth_token(provider: str, access_token: str, refresh_token: str = "", expires_at: str = "", scope: str = "") -> None:
    now = _now_iso()
    with _conn() as c:
        c.execute(
            """
            INSERT INTO social_oauth_tokens (provider, access_token, refresh_token, expires_at, scope, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(provider) DO UPDATE SET
              access_token=excluded.access_token,
              refresh_token=COALESCE(NULLIF(excluded.refresh_token, ''), social_oauth_tokens.refresh_token),
              expires_at=excluded.expires_at,
              scope=excluded.scope,
              updated_at=excluded.updated_at
            """,
            (provider, access_token, refresh_token, expires_at, scope, now),
        )


def get_oauth_token(provider: str) -> Optional[Dict[str, Any]]:
    with _conn() as c:
        r = c.execute("SELECT * FROM social_oauth_tokens WHERE provider = ?", (provider,)).fetchone()
    return dict(r) if r else None


# ---------------------------------------------------------------------------
# Content Ideas / Shared Reels Inbox
# ---------------------------------------------------------------------------

def create_social_idea(
    source_url: str = "",
    notes: str = "",
    verdict: str = "ADAPT",
    score: float = 0.0,
    recommended_platform: str = "instagram_post",
    suggested_pillar: str = "local_math",
    suggested_archetype: str = "bespoke_editorial",
    evaluation_reason: str = "",
    proposed_angle: str = "",
    status: str = "EVALUATED",
) -> Dict[str, Any]:
    init_social_db()
    iid = f"idea_{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    with _conn() as c:
        c.execute(
            """
            INSERT INTO social_ideas
            (id, source_url, notes, status, verdict, score, recommended_platform,
             suggested_pillar, suggested_archetype, evaluation_reason, proposed_angle, draft_post_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?)
            """,
            (
                iid,
                source_url.strip(),
                notes.strip(),
                status,
                verdict,
                float(score),
                recommended_platform,
                suggested_pillar,
                suggested_archetype,
                evaluation_reason,
                proposed_angle,
                now,
            ),
        )
    return get_social_idea(iid)


def get_social_idea(idea_id: str) -> Optional[Dict[str, Any]]:
    with _conn() as c:
        r = c.execute("SELECT * FROM social_ideas WHERE id = ?", (idea_id,)).fetchone()
    return dict(r) if r else None


def list_social_ideas(limit: int = 30) -> List[Dict[str, Any]]:
    init_social_db()
    with _conn() as c:
        rows = c.execute("SELECT * FROM social_ideas ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def update_social_idea(idea_id: str, **fields: Any) -> Optional[Dict[str, Any]]:
    allowed = {"status", "verdict", "score", "recommended_platform", "suggested_pillar", "suggested_archetype", "evaluation_reason", "proposed_angle", "draft_post_id"}
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_social_idea(idea_id)
    cols = ", ".join(f"{k} = ?" for k in updates.keys())
    vals = list(updates.values()) + [idea_id]
    with _conn() as c:
        c.execute(f"UPDATE social_ideas SET {cols} WHERE id = ?", vals)
    return get_social_idea(idea_id)


def delete_social_idea(idea_id: str) -> bool:
    with _conn() as c:
        cur = c.execute("DELETE FROM social_ideas WHERE id = ?", (idea_id,))
        return cur.rowcount > 0
