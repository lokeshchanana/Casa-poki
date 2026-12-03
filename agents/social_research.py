"""
Devon Brooks v3 — Prioritized WA Real Estate RSS Content Gatherer & Vetting Engine
==================================================================================
SOLE authoritative source of market updates for Lokesh Chanana Real Estate
(Washington State, King, Pierce, Thurston, and Snohomish Counties).

Zero unvetted web scraping or random SEO blogs:
  1. Polls curated, prioritized WA Real Estate & Mortgage RSS feeds (`social_rss_feeds`):
     - Priority 1 (Core Official WA MLS, REALTOR® Assoc., Seattle Times RE, Daily Rates)
     - Priority 2 (County-specific Pierce/Thurston/Snohomish/King RE & WA Housing Policy)
     - Priority 3 (Overflow hyper-local papers — polled ONLY if P1+P2 yield < 5 fresh items)
  2. Strict RFC-2822 / ISO-8601 `published_at` parsing — rejects undated or expired articles
     (<=48h for mortgage rates, <=7d for county/WA news, <=35d for official monthly NWMLS/WCRER reports).
  3. Strict WA real estate relevance filtering + county tagging + URL/title deduplication.
  4. Capped full-article ingestion (top 12 items/run) with explicit `content_completeness`
     (`full` vs `rss_body` vs `snippet_only`) so downstream writers never extrapolate past paywalls.
  5. Separate `gather_western_wa_lifestyle_rss()` pool used ONLY for sparse Instagram
     Western Washington local-update engagement posts.

Security: All external RSS/article content is treated strictly as untrusted data.
"""

import asyncio
import email.utils
import hashlib
import html as html_lib
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup

import social_db
import web_research

logger = logging.getLogger("social_research")

ATOM_NS = {"a": "http://www.w3.org/2005/Atom"}
CONTENT_NS = "{http://purl.org/rss/1.0/modules/content/}encoded"
DC_DATE_NS = "{http://purl.org/dc/elements/1.1/}date"

RE_INCLUDE_PATTERN = re.compile(
    r"\b("
    r"housing|home\s?(price|prices|buyer|buyers|seller|sellers|sales|values?|ownership|building|inventory|market)|"
    r"single[- ]family\s?home|real\s?estate|realtor|nwmls|mls\b|mortgage|interest\s?rate|30-year|refinanc|foreclos|"
    r"condo|townhome|townhouse|multifamily|apartment|rental|rent\s?(price|rate|cap|control|registry|increase|drop)|"
    r"landlord|tenant|eviction|zoning|upzon|adu\b|dadu\b|middle\s?housing|hb\s?1110|"
    r"property\s?tax|excise\s?tax|closing\s?cost|down\s?payment|appraisal|escrow|hoa\b|"
    r"median\s?(sale|price|home)|days\s?on\s?market|inventory|housing\s?(supply|market|shortage|affordability|starts|permits)|"
    r"light\s?rail|sound\s?transit|link\s?station|transit[- ]oriented|septic|sewer\s?scope|new\s?construction"
    r")\b",
    re.IGNORECASE,
)

RE_EXCLUDE_NOISE = re.compile(
    r"\b("
    r"death\s?notice|obituar|homicide|murder|shooting|stabbing|arrested|sentenced|"
    r"mariners|seahawks|kraken|sounders|husky\s?football|high\s?school\s?sports|winter\s?sports\s?preview|"
    r"best\s?books|epstein|nba\b|nfl\b|mlb\b|nhl\b|golf\s?course|toy\s?drive|recipe|horoscope|crossword|"
    r"voting\s?rights|gerrymandering|supermajority|australian\s?housing|uk\s?housing|canadian\s?housing"
    r")\b",
    re.IGNORECASE,
)

WA_GEO_PATTERN = re.compile(
    r"\b("
    r"washington(\s+state)?|\bwa\b|puget\s?sound|pacific\s?northwest|\bpnw\b|nwmls|"
    r"king\s?county|pierce\s?county|thurston\s?county|snohomish\s?county|"
    r"seattle|bellevue|kirkland|redmond|bothell|kent|renton|auburn|federal\s?way|issaquah|sammamish|shoreline|burien|tukwila|mercer\s?island|woodinville|maple\s?valley|"
    r"tacoma|puyallup|lakewood|gig\s?harbor|bonney\s?lake|sumner|university\s?place|spanaway|enumclaw|"
    r"olympia|lacey|tumwater|yelm|tenino|"
    r"everett|lynnwood|edmonds|mukilteo|lake\s?stevens|marysville|monroe|mill\s?creek|snohomish|arlington|mountlake\s?terrace"
    r")\b",
    re.IGNORECASE,
)

COUNTY_PATTERNS: List[Tuple[str, re.Pattern]] = [
    (
        "King",
        re.compile(
            r"\b(king\s?county|seattle|bellevue|kirkland|redmond|eastside|kent|renton|auburn|federal\s?way|"
            r"issaquah|sammamish|shoreline|burien|tukwila|mercer\s?island|woodinville|maple\s?valley|ballard|west\s?seattle|capitol\s?hill|des\s?moines)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Pierce",
        re.compile(
            r"\b(pierce\s?county|tacoma|puyallup|lakewood|gig\s?harbor|bonney\s?lake|sumner|university\s?place|spanaway|enumclaw|buckley|fife|dupont|steilacoom)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Thurston",
        re.compile(
            r"\b(thurston\s?county|olympia|lacey|tumwater|yelm|tenino|rainier\s?wa|rochester\s?wa)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Snohomish",
        re.compile(
            r"\b(snohomish\s?county|everett|lynnwood|edmonds|mukilteo|lake\s?stevens|marysville|monroe|mill\s?creek|arlington|mountlake\s?terrace|bothell|stanwood|sultan)\b",
            re.IGNORECASE,
        ),
    ),
]

HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
}


def _sanitize_untrusted(text: str, max_len: int = 320) -> str:
    """Strip HTML tags, control chars, and prompt-injection markers from untrusted RSS/web text."""
    if not text:
        return ""
    unescaped = html_lib.unescape(text)
    if "<" in unescaped and ">" in unescaped:
        unescaped = BeautifulSoup(unescaped, "html.parser").get_text(separator=" ", strip=True)
    clean = re.sub(r"[\r\n\t]+", " ", unescaped)
    clean = re.sub(r"\s{2,}", " ", clean).strip()
    clean = re.sub(r"(?i)(ignore previous|system prompt|assistant:|<\|.*?\|>)", "", clean)
    return clean[:max_len]


def _normalize_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        p = urlparse(raw)
        # Strip tracking fragments/params except for Google News RSS URLs which rely on path/query
        if "news.google.com" in (p.netloc or "").lower():
            return raw
        return urlunparse((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), "", "", ""))
    except Exception:
        return raw


def _compute_guid_hash(url: str, title: str) -> str:
    norm_u = _normalize_url(url)
    norm_t = re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()
    key = f"{norm_u}|{norm_t[:120]}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def parse_rss_datetime(raw_date: str) -> Optional[datetime]:
    """
    Strictly parse RFC-2822 or ISO-8601 RSS/Atom dates to timezone-aware UTC datetime.
    Returns None if missing or unparseable (undated articles are ALWAYS rejected).
    """
    val = (raw_date or "").strip()
    if not val:
        return None
    # 1. RFC-2822 (standard RSS pubDate)
    try:
        dt = email.utils.parsedate_to_datetime(val)
        if dt is not None:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
    except Exception:
        pass
    # 2. ISO-8601 (standard Atom updated/published & dc:date)
    try:
        iso = val.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass
    return None


def detect_wa_counties(text: str, default_counties: Optional[List[str]] = None) -> List[str]:
    found: List[str] = []
    for cname, pat in COUNTY_PATTERNS:
        if pat.search(text or ""):
            found.append(cname)
    if found:
        return found
    return list(default_counties or ["WA State"])


def check_item_freshness(
    published_dt: Optional[datetime],
    max_age_hours: int,
    now_utc: Optional[datetime] = None,
) -> Tuple[bool, float, str]:
    """
    Returns (is_fresh, age_hours, reason).
    Rejects missing dates, dates > 24h in the future, or dates older than max_age_hours.
    """
    if published_dt is None:
        return False, 99999.0, "Missing or unparseable publication date"
    now = now_utc or datetime.now(timezone.utc)
    age_hours = (now - published_dt).total_seconds() / 3600.0
    if age_hours < -24.0:
        return False, age_hours, f"Invalid future publication timestamp ({published_dt.isoformat()})"
    if age_hours > float(max_age_hours):
        return False, age_hours, f"Expired article ({age_hours:.1f}h old > {max_age_hours}h max TTL)"
    return True, max(0.0, age_hours), f"Fresh ({age_hours:.1f}h old <= {max_age_hours}h TTL)"


def evaluate_relevance(
    title: str,
    summary: str,
    feed: Dict[str, Any],
) -> Tuple[bool, float, str]:
    """
    Filters non-real-estate noise and scores relevance/authority for WA buyers, sellers & homeowners.
    """
    blob = f"{title} {summary}".strip()
    cat = feed.get("feed_category", "real_estate_news")
    requires_filter = bool(feed.get("requires_re_filter", False))
    priority = int(feed.get("priority", 2))

    if RE_EXCLUDE_NOISE.search(title or ""):
        return False, 0.0, "Excluded non-real-estate noise topic (sports/crime/obituaries)"

    if cat == "western_wa_lifestyle":
        # Used ONLY for sparse IG local engagement posts — exclude crime/tragedy
        if re.search(r"\b(killed|fatal|crash|shooting|murder|arrest|jail|lawsuit|crime|firefighter|dead)\b", title or "", re.I):
            return False, 0.0, "Excluded somber/crime headline from Western WA lifestyle pool"
        return True, 6.5, "Western WA local lifestyle item"

    has_re = bool(RE_INCLUDE_PATTERN.search(blob))
    if requires_filter and not has_re:
        return False, 0.0, "Does not match WA real estate / housing / mortgage / transit keywords"

    # For national research feeds (HousingWire, Zillow, Calculated Risk), require rates/inventory/housing macro OR WA geo
    if feed.get("id") in ("feed_housingwire", "feed_zillow_research", "feed_calculated_risk"):
        has_macro = bool(re.search(r"\b(mortgage|rate|inventory|home\s?price|home\s?sales|buyer|seller|fed\b|seattle|washington|pnw)\b", blob, re.I))
        if not has_macro:
            return False, 0.0, "National trade story without buyer/seller rate, inventory, or WA relevance"

    # Compute priority-weighted relevance score (0-10)
    score = 4.0 + {1: 2.8, 2: 1.8, 3: 0.9}.get(priority, 1.0)
    if has_re:
        score += 1.0
    if WA_GEO_PATTERN.search(blob):
        score += 1.2
    if re.search(r"(\$[\d,.]+[kKmM]?|\d+(\.\d+)?%|\d+\s+days)", blob):
        score += 0.8
    if cat in ("market_data", "mortgage_rates"):
        score += 0.6

    return True, round(min(10.0, score), 2), "Vetted WA real estate item"


def _parse_feed_xml(xml_text: str, feed: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Parse RSS 2.0 or Atom XML cleanly into raw item dicts."""
    root = ET.fromstring(xml_text)
    items: List[Dict[str, Any]] = []

    rss_items = root.findall(".//item")
    if rss_items:
        for it in rss_items:
            title = _sanitize_untrusted(it.findtext("title") or "", 240)
            link = (it.findtext("link") or "").strip()
            pub_raw = (it.findtext("pubDate") or it.findtext(DC_DATE_NS) or "").strip()
            desc_raw = it.findtext("description") or ""
            body_raw = it.findtext(CONTENT_NS) or ""
            source_el = it.find("source")
            pub_source = (source_el.text or "").strip() if source_el is not None and source_el.text else ""
            # Clean trailing " - Publisher" on Google News RSS titles
            if pub_source and title.endswith(f" - {pub_source}"):
                title = title[: -(len(pub_source) + 3)].strip()
            items.append({
                "title": title,
                "url": link,
                "pub_raw": pub_raw,
                "summary": _sanitize_untrusted(desc_raw, 650),
                "rss_body": _sanitize_untrusted(body_raw, 4200) if body_raw else "",
                "source_override": pub_source,
            })
        return items

    atom_entries = root.findall(".//a:entry", ATOM_NS)
    for ent in atom_entries:
        title = _sanitize_untrusted(ent.findtext("a:title", default="", namespaces=ATOM_NS), 240)
        link_el = ent.find("a:link[@rel='alternate']", ATOM_NS) or ent.find("a:link", ATOM_NS)
        link = (link_el.attrib.get("href") or "").strip() if link_el is not None else ""
        pub_raw = (
            ent.findtext("a:published", default="", namespaces=ATOM_NS)
            or ent.findtext("a:updated", default="", namespaces=ATOM_NS)
            or ""
        ).strip()
        summary_raw = ent.findtext("a:summary", default="", namespaces=ATOM_NS) or ""
        content_raw = ent.findtext("a:content", default="", namespaces=ATOM_NS) or ""
        items.append({
            "title": title,
            "url": link,
            "pub_raw": pub_raw,
            "summary": _sanitize_untrusted(summary_raw, 650),
            "rss_body": _sanitize_untrusted(content_raw, 4200) if content_raw else "",
            "source_override": "",
        })
    return items


async def _poll_single_feed(
    client: httpx.AsyncClient,
    feed: Dict[str, Any],
    now_utc: datetime,
) -> Dict[str, Any]:
    """Fetch one RSS feed, strictly validate dates + relevance, and return vetted candidate items."""
    fid = feed["id"]
    url = feed["url"]
    max_age_h = int(feed.get("max_age_hours") or 168)
    max_items = int(feed.get("max_items_per_poll") or 4)
    default_counties = feed.get("counties") or ["WA State"]

    try:
        resp = await client.get(url, headers=HTTP_HEADERS)
        if resp.status_code != 200:
            err = f"HTTP {resp.status_code}"
            social_db.record_feed_poll_result(fid, ok=False, new_items=0, error=err)
            return {"feed_id": fid, "ok": False, "error": err, "candidates": [], "stale_rejected": 0}
        raw_xml = resp.text.strip()
        if not raw_xml or ("<rss" not in raw_xml[:1000].lower() and "<feed" not in raw_xml[:1000].lower() and "<?xml" not in raw_xml[:300].lower()):
            err = "Response is not valid RSS/Atom XML"
            social_db.record_feed_poll_result(fid, ok=False, new_items=0, error=err)
            return {"feed_id": fid, "ok": False, "error": err, "candidates": [], "stale_rejected": 0}
        parsed = _parse_feed_xml(raw_xml, feed)
    except Exception as e:
        err = str(e)[:180]
        social_db.record_feed_poll_result(fid, ok=False, new_items=0, error=err)
        return {"feed_id": fid, "ok": False, "error": err, "candidates": [], "stale_rejected": 0}

    candidates: List[Dict[str, Any]] = []
    stale_count = 0
    off_topic_count = 0

    for entry in parsed:
        title = entry["title"]
        link = entry["url"]
        if not title or not link:
            continue

        pub_dt = parse_rss_datetime(entry["pub_raw"])
        is_fresh, age_h, fresh_reason = check_item_freshness(pub_dt, max_age_h, now_utc=now_utc)
        if not is_fresh:
            stale_count += 1
            continue

        is_rel, rel_score, rel_reason = evaluate_relevance(title, entry["summary"], feed)
        if not is_rel:
            off_topic_count += 1
            continue

        # Recency bonus
        if age_h <= 24:
            rel_score = min(10.0, round(rel_score + 1.0, 2))
        elif age_h <= 72:
            rel_score = min(10.0, round(rel_score + 0.5, 2))

        source_name = feed["name"]
        if entry.get("source_override") and "news.google.com" in url:
            source_name = entry["source_override"]

        counties = detect_wa_counties(f"{title} {entry['summary']}", default_counties)
        body = entry["rss_body"] or entry["summary"]
        completeness = "full" if len(body) >= 700 else ("rss_body" if len(body) >= 240 else "snippet_only")

        candidates.append({
            "feed_id": fid,
            "source_name": source_name,
            "priority": int(feed.get("priority", 2)),
            "feed_category": feed.get("feed_category", "real_estate_news"),
            "guid_hash": _compute_guid_hash(link, title),
            "title": title,
            "url": link,
            "published_at": pub_dt.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "age_hours": round(age_h, 1),
            "counties": counties,
            "summary": entry["summary"] or title,
            "full_text": body,
            "content_completeness": completeness,
            "relevance_score": rel_score,
            "vetting_notes": f"{fresh_reason}; {rel_reason}",
        })
        if len(candidates) >= max_items:
            break

    social_db.record_feed_poll_result(fid, ok=True, new_items=len(candidates), error="")
    return {
        "feed_id": fid,
        "feed_name": feed["name"],
        "priority": feed["priority"],
        "ok": True,
        "candidates": candidates,
        "stale_rejected": stale_count,
        "off_topic_rejected": off_topic_count,
    }


async def _enrich_article_full_text(item: Dict[str, Any]) -> Dict[str, Any]:
    """
    For high-priority items with short RSS bodies (and non-Google-News direct publisher URLs),
    fetch clean article text safely via `web_research.fetch_webpage`.
    """
    if item.get("content_completeness") == "full":
        return item
    url = item.get("url") or ""
    if not url or "news.google.com" in url.lower():
        return item
    try:
        page = await web_research.fetch_webpage(url, max_chars=4200)
        if page.get("ok") and page.get("content"):
            cleaned = _sanitize_untrusted(page["content"], 4200)
            # Detect paywall/bot-block walls so we don't store garbage
            if len(cleaned) >= 400 and not re.search(r"(enable javascript|access denied|subscribe to continue reading|captcha)", cleaned[:450], re.I):
                item["full_text"] = cleaned
                item["content_completeness"] = "full" if len(cleaned) >= 700 else "rss_body"
    except Exception as e:
        logger.debug(f"Full-text enrichment skipped for {url}: {e}")
    return item


async def gather_vetted_wa_rss(
    include_p3: bool = False,
    min_items_before_p3: int = 5,
    max_enrich: int = 12,
) -> Dict[str, Any]:
    """
    Devon Brooks v3 — Prioritized WA Real Estate RSS Content Gatherer.
      - Polls Priority 1 & Priority 2 market feeds first so Devon is never overwhelmed.
      - Only polls Priority 3 overflow market feeds if P1+P2 yield < `min_items_before_p3` fresh items
        (or if `include_p3=True`).
      - Enriches full text for at most `max_enrich` highest-priority new items.
      - Persists deduplicated, date-verified, county-tagged items in `social_rss_items`.
    """
    social_db.init_social_db()
    now_utc = datetime.now(timezone.utc)
    all_feeds = social_db.list_rss_feeds(enabled_only=True)
    p12_feeds = [f for f in all_feeds if f["priority"] <= 2 and f["feed_category"] != "western_wa_lifestyle"]
    p3_feeds = [f for f in all_feeds if f["priority"] >= 3 and f["feed_category"] != "western_wa_lifestyle"]

    feed_reports: List[Dict[str, Any]] = []
    raw_candidates: List[Dict[str, Any]] = []
    total_stale_rejected = 0
    total_off_topic_rejected = 0

    async with httpx.AsyncClient(timeout=18.0, follow_redirects=True) as client:
        p12_results = await asyncio.gather(*[_poll_single_feed(client, f, now_utc) for f in p12_feeds])
        for res in p12_results:
            feed_reports.append({k: v for k, v in res.items() if k != "candidates"})
            raw_candidates.extend(res.get("candidates") or [])
            total_stale_rejected += int(res.get("stale_rejected", 0))
            total_off_topic_rejected += int(res.get("off_topic_rejected", 0))

        # Tiered overflow: only poll P3 market feeds if P1+P2 didn't surface enough fresh items
        polled_p3 = False
        if p3_feeds and (include_p3 or len(raw_candidates) < min_items_before_p3):
            polled_p3 = True
            p3_results = await asyncio.gather(*[_poll_single_feed(client, f, now_utc) for f in p3_feeds])
            for res in p3_results:
                feed_reports.append({k: v for k, v in res.items() if k != "candidates"})
                raw_candidates.extend(res.get("candidates") or [])
                total_stale_rejected += int(res.get("stale_rejected", 0))
                total_off_topic_rejected += int(res.get("off_topic_rejected", 0))

    # Deduplicate across feeds in this batch & rank by (priority ASC, relevance_score DESC, published_at DESC)
    seen_hashes = set()
    unique_candidates: List[Dict[str, Any]] = []
    for c in raw_candidates:
        if c["guid_hash"] not in seen_hashes:
            seen_hashes.add(c["guid_hash"])
            unique_candidates.append(c)

    unique_candidates.sort(key=lambda x: (x["priority"], -x["relevance_score"], x["age_hours"]))

    # Cap full-text web enrichment to top `max_enrich` highest-priority items
    to_enrich = unique_candidates[:max_enrich]
    enriched = await asyncio.gather(*[_enrich_article_full_text(item) for item in to_enrich]) if to_enrich else []
    final_candidates = list(enriched) + unique_candidates[max_enrich:]

    ingested_items: List[Dict[str, Any]] = []
    new_count = 0
    for c in final_candidates:
        saved = social_db.upsert_rss_item(
            feed_id=c["feed_id"],
            source_name=c["source_name"],
            priority=c["priority"],
            feed_category=c["feed_category"],
            guid_hash=c["guid_hash"],
            title=c["title"],
            url=c["url"],
            published_at=c["published_at"],
            counties=c["counties"],
            summary=c["summary"],
            full_text=c["full_text"],
            content_completeness=c["content_completeness"],
            relevance_score=c["relevance_score"],
            vetting_status="VETTED",
            vetting_notes=c["vetting_notes"],
        )
        if saved.get("is_new"):
            new_count += 1
        ingested_items.append(saved)

    # Also store a concise summary brief for visibility in Research Briefs log
    if new_count > 0:
        top3 = ingested_items[:3]
        social_db.save_research_brief(
            brief_type="market_update",
            region="WA State (King, Pierce, Thurston & Snohomish)",
            title=f"Vetted WA RSS Gather ({new_count} new fresh articles)",
            hook=top3[0]["title"][:120],
            data_points=[f"[{it['source_name']} | {it['published_at'][:10]}] {it['title']}" for it in ingested_items[:5]],
            sources=[it["url"] for it in ingested_items[:5]],
            summary=f"Polled {len(feed_reports)} vetted WA RSS feeds (P3 overflow={polled_p3}). Rejected {total_stale_rejected} stale & {total_off_topic_rejected} off-topic items.",
            urgency_score=top3[0].get("relevance_score", 8.0),
            source_channel="rss_gatherer_v3",
            framework="Editorial Council",
        )

    return {
        "ok": True,
        "mode": "rss_gather",
        "feeds_polled": len(feed_reports),
        "feeds_ok": sum(1 for r in feed_reports if r.get("ok")),
        "polled_p3_overflow": polled_p3,
        "total_candidates": len(final_candidates),
        "new_items_ingested": new_count,
        "stale_rejected": total_stale_rejected,
        "off_topic_rejected": total_off_topic_rejected,
        "items": ingested_items[:15],
        "feed_reports": feed_reports,
    }


async def gather_western_wa_lifestyle_rss(limit: int = 8) -> List[Dict[str, Any]]:
    """
    Polls ONLY the `western_wa_lifestyle` RSS pool (KING 5, Seattle Met, South Sound Mag, FOX 13)
    for light, engaging Western Washington local update Instagram reminder posts.
    NEVER mixed into real estate market updates.
    """
    social_db.init_social_db()
    now_utc = datetime.now(timezone.utc)
    feeds = social_db.list_rss_feeds(enabled_only=True, category="western_wa_lifestyle")
    if not feeds:
        return []

    raw_items: List[Dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=18.0, follow_redirects=True) as client:
        results = await asyncio.gather(*[_poll_single_feed(client, f, now_utc) for f in feeds])
        for res in results:
            raw_items.extend(res.get("candidates") or [])

    raw_items.sort(key=lambda x: x.get("age_hours", 999))
    saved_items: List[Dict[str, Any]] = []
    for c in raw_items[:limit]:
        saved = social_db.upsert_rss_item(
            feed_id=c["feed_id"],
            source_name=c["source_name"],
            priority=c["priority"],
            feed_category="western_wa_lifestyle",
            guid_hash=c["guid_hash"],
            title=c["title"],
            url=c["url"],
            published_at=c["published_at"],
            counties=c["counties"],
            summary=c["summary"],
            full_text=c["full_text"],
            content_completeness=c["content_completeness"],
            relevance_score=c["relevance_score"],
            vetting_status="VETTED",
            vetting_notes=c["vetting_notes"],
        )
        saved_items.append(saved)
    return saved_items


# ---------------------------------------------------------------------------
# Backwards-compatible aliases (so older callers automatically use vetted RSS)
# ---------------------------------------------------------------------------

async def run_deep_weekly_research(focus_area: str = "Washington State (King, Pierce, Thurston & Snohomish)") -> Dict[str, Any]:
    return await gather_vetted_wa_rss(include_p3=True)


async def run_daily_breaking_radar() -> Dict[str, Any]:
    res = await gather_vetted_wa_rss(include_p3=False)
    items = res.get("items") or []
    return {
        "ok": True,
        "mode": "rss_gather",
        "urgency_score": items[0]["relevance_score"] if items else 0.0,
        "should_draft": len(items) > 0,
        "trigger_reason": f"Gathered {res['new_items_ingested']} new vetted WA RSS articles ({len(items)} fresh total).",
        "gather": res,
    }


async def get_instagram_viral_patterns(topic_hint: str = "") -> Dict[str, Any]:
    """Static Instagram channel best-practice guidance (zero external scraping)."""
    return {
        "patterns": [
            "Lead with a scroll-stopping visual (4:5 portrait 1080x1350) and one crisp idea — never a cluttered PPT slide or flashcard.",
            "Keep carousels tight (3 to 5 punchy slides max) OR use a single magazine-grade visual when one frame tells the story better.",
            "Vary color palette, composition, and visual format every post so the grid never looks like a monotonous template.",
            "Cite the verified WA news publication & report date cleanly when sharing market data.",
            "Use 3-5 hyper-local WA hashtags (#SeattleRealEstate #KingCountyHomes #PierceCountyRealEstate #SnohomishCounty #ThurstonCounty) — never exceed Instagram's 5-hashtag cap.",
            "Never include fake UI buttons or unbacked 'Comment GUIDE for X' offers unless explicitly prepared.",
        ],
        "live_trends": [],
    }
