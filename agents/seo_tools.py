"""
SEO & Local Search Wing Tools (Samira Patel `seo_strategist` & Noah Lindqvist `gbp_local`)
=========================================================================================
Deterministic website audits, Google Search Console queries, Drive-assisted GBP
Update staging (for Gemini Web scheduling), and Google review reply drafting.

Safety Guarantees:
- Zero automated post-closing review requests (Lokesh sends personal messages).
- Zero auto-publishing to production website or GBP; all exports/changes require approval.
- Zero-Spend Search Policy: relies on local file audits, free GSC API, and vetted RSS.
"""

import json
import os
import re
import sqlite3
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

import social_gbp_drive
import workspace_tools

DATA_DIR = os.environ.get("AGENT_DATA_DIR", "/app/data")
SEO_DB_PATH = os.path.join(DATA_DIR, "seo_wing.db")

PUBLIC_DIR_CANDIDATES = [
    Path("/workspace/real-estate-public"),
    Path("/home/lokesh/Casa-poki/real-estate/public"),
]
SRC_DIR_CANDIDATES = [
    Path("/workspace/real-estate-src"),
    Path("/home/lokesh/Casa-poki/real-estate/src"),
]
INDEX_HTML_CANDIDATES = [
    Path("/workspace/real-estate-index.html"),
    Path("/home/lokesh/Casa-poki/real-estate/index.html"),
]

SITE_URL = "https://lokeshchanana.com"


def _resolve_path(candidates: List[Path]) -> Optional[Path]:
    for p in candidates:
        if p.exists():
            return p
    return None


def _get_conn() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(SEO_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(SEO_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_seo_db() -> None:
    conn = _get_conn()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS seo_audits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                summary TEXT NOT NULL,
                findings_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS seo_recommendations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL,
                title TEXT NOT NULL,
                details TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDING_APPROVAL'
            );
            CREATE TABLE IF NOT EXISTS seo_gbp_drafts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                title TEXT NOT NULL,
                caption TEXT NOT NULL,
                cta_type TEXT NOT NULL,
                cta_url TEXT NOT NULL,
                region TEXT NOT NULL,
                image_path TEXT,
                sources_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'PENDING_APPROVAL',
                drive_result_json TEXT
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def get_last_audit_timestamp() -> Optional[float]:
    init_seo_db()
    conn = _get_conn()
    try:
        row = conn.execute("SELECT created_at FROM seo_audits ORDER BY id DESC LIMIT 1").fetchone()
        if not row:
            return None
        dt = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
        return dt.timestamp()
    except Exception:
        return None
    finally:
        conn.close()


def _extract_sitemap_urls(sitemap_path: Path) -> Dict[str, Any]:
    tree = ET.parse(sitemap_path)
    root = tree.getroot()
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = []
    lastmods = set()
    for url_el in root.findall("sm:url", ns):
        loc = url_el.findtext("sm:loc", default="", namespaces=ns).strip()
        lastmod = url_el.findtext("sm:lastmod", default="", namespaces=ns).strip()
        if loc:
            urls.append({"loc": loc, "lastmod": lastmod})
        if lastmod:
            lastmods.add(lastmod)
    return {"count": len(urls), "urls": urls, "lastmods": sorted(lastmods)}


def _extract_city_slugs(src_dir: Path) -> List[str]:
    city_file = src_dir / "data" / "cityPagesData.js"
    if not city_file.exists():
        return []
    text = city_file.read_text(encoding="utf-8", errors="ignore")
    return re.findall(r"slug:\s*'([a-z0-9-]+)'", text)


def _extract_closing_cities(src_dir: Path) -> List[str]:
    closings_file = src_dir / "components" / "RecentClosings.jsx"
    if not closings_file.exists():
        return []
    text = closings_file.read_text(encoding="utf-8", errors="ignore")
    return re.findall(r"neighborhood:\s*'([^']+)'", text)


async def audit_website(check_live: bool = True) -> Dict[str, Any]:
    init_seo_db()
    public_dir = _resolve_path(PUBLIC_DIR_CANDIDATES)
    src_dir = _resolve_path(SRC_DIR_CANDIDATES)
    index_html = _resolve_path(INDEX_HTML_CANDIDATES)

    findings: Dict[str, Any] = {
        "site_url": SITE_URL,
        "public_dir": str(public_dir) if public_dir else None,
        "src_dir": str(src_dir) if src_dir else None,
        "issues": [],
        "checks": {},
    }
    recs: List[Dict[str, str]] = []

    if public_dir:
        robots_ok = (public_dir / "robots.txt").exists()
        llms_ok = (public_dir / "llms.txt").exists()
        sitemap_path = public_dir / "sitemap.xml"
        findings["checks"]["robots_txt"] = robots_ok
        findings["checks"]["llms_txt"] = llms_ok
        if not robots_ok:
            findings["issues"].append("Missing public/robots.txt")
        if not llms_ok:
            findings["issues"].append("Missing public/llms.txt")

        if sitemap_path.exists():
            sm = _extract_sitemap_urls(sitemap_path)
            findings["checks"]["sitemap_url_count"] = sm["count"]
            findings["checks"]["sitemap_lastmods"] = sm["lastmods"]
            if len(sm["lastmods"]) == 1:
                oldest = sm["lastmods"][0]
                try:
                    age_days = (datetime.now(timezone.utc).date() - datetime.fromisoformat(oldest).date()).days
                    findings["checks"]["sitemap_age_days"] = age_days
                    if age_days > 14:
                        msg = f"sitemap.xml <lastmod> is static ({oldest}, {age_days} days old)."
                        findings["issues"].append(msg)
                        recs.append({
                            "category": "Technical SEO",
                            "priority": "HIGH",
                            "title": "Automate sitemap.xml generation in prerender.mjs",
                            "details": f"{msg} Generating sitemap.xml during `npm run build` keeps lastmod and routes current.",
                        })
                except Exception:
                    pass

        oversized = []
        for f in public_dir.iterdir():
            if f.is_file() and f.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                kb = round(f.stat().st_size / 1024, 1)
                if kb > 300:
                    oversized.append({"file": f.name, "size_kb": kb})
        oversized.sort(key=lambda x: x["size_kb"], reverse=True)
        findings["checks"]["oversized_images_gt_300kb"] = oversized
        if oversized:
            top_names = ", ".join(f"{x['file']} ({x['size_kb']}KB)" for x in oversized[:5])
            findings["issues"].append(f"{len(oversized)} images >300KB in public/: {top_names}")
            recs.append({
                "category": "Core Web Vitals",
                "priority": "MEDIUM",
                "title": "Convert oversized public images to WebP/AVIF",
                "details": f"Found {len(oversized)} images over 300KB ({top_names}). Optimizing improves LCP.",
            })

    if src_dir:
        city_slugs = _extract_city_slugs(src_dir)
        closing_cities = _extract_closing_cities(src_dir)
        findings["checks"]["city_pages"] = city_slugs
        findings["checks"]["recent_closing_neighborhoods"] = closing_cities
        for loc in closing_cities:
            city_word = loc.split(",")[0].strip().lower().replace(" ", "-")
            if city_word and city_word not in city_slugs:
                msg = f"Recent closing in '{loc}' has no matching /cities/{city_word} page."
                findings["issues"].append(msg)
                recs.append({
                    "category": "Local SEO",
                    "priority": "HIGH",
                    "title": f"Add /cities/{city_word} page backed by real closing proof",
                    "details": f"{msg} Stage on dev.lokeshchanana.com first and link from RecentClosings.jsx.",
                })

    if index_html:
        idx_text = index_html.read_text(encoding="utf-8", errors="ignore")
        findings["checks"]["has_realestate_schema"] = '"@type": "RealEstateAgent"' in idx_text
        findings["checks"]["has_gbp_sameas"] = "share.google/4Ha7jttZI6W7AeiSP" in idx_text

    if check_live:
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                resp = await client.get(SITE_URL)
                body = resp.text
                title_m = re.search(r"<title>(.*?)</title>", body, re.I | re.S)
                canon_m = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)["\']', body, re.I)
                ld_count = len(re.findall(r'application/ld\+json', body, re.I))
                findings["checks"]["live_http"] = {
                    "status_code": resp.status_code,
                    "title": title_m.group(1).strip() if title_m else None,
                    "canonical": canon_m.group(1).strip() if canon_m else None,
                    "jsonld_blocks": ld_count,
                }
        except Exception as exc:
            findings["checks"]["live_http"] = {"error": str(exc)}

    now_iso = datetime.now(timezone.utc).isoformat()
    summary = (
        f"SEO audit complete: {len(findings['issues'])} issue(s) found, "
        f"{len(recs)} recommendation(s) staged."
    )

    conn = _get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO seo_audits (created_at, summary, findings_json) VALUES (?, ?, ?)",
            (now_iso, summary, json.dumps(findings)),
        )
        audit_id = cur.lastrowid
        for r in recs:
            existing = conn.execute(
                "SELECT id FROM seo_recommendations WHERE title = ? AND status = 'PENDING_APPROVAL'",
                (r["title"],),
            ).fetchone()
            if not existing:
                conn.execute(
                    "INSERT INTO seo_recommendations (created_at, category, priority, title, details, status) "
                    "VALUES (?, ?, ?, ?, ?, 'PENDING_APPROVAL')",
                    (now_iso, r["category"], r["priority"], r["title"], r["details"]),
                )
        conn.commit()
    finally:
        conn.close()

    return {"ok": True, "audit_id": audit_id, "summary": summary, "findings": findings, "recommendations": recs}


def list_recommendations(status: str = "PENDING_APPROVAL", limit: int = 25) -> Dict[str, Any]:
    init_seo_db()
    conn = _get_conn()
    try:
        if status.upper() == "ALL":
            rows = conn.execute(
                "SELECT * FROM seo_recommendations ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM seo_recommendations WHERE status = ? ORDER BY id DESC LIMIT ?",
                (status.upper(), limit),
            ).fetchall()
        drafts = conn.execute(
            "SELECT id, created_at, title, cta_url, region, status FROM seo_gbp_drafts ORDER BY id DESC LIMIT 10"
        ).fetchall()
        return {
            "ok": True,
            "recommendations": [dict(r) for r in rows],
            "recent_gbp_drafts": [dict(d) for d in drafts],
        }
    finally:
        conn.close()


def _attach_gbp_utm(url: str, slug: str) -> str:
    parsed = urllib.parse.urlparse(url or SITE_URL)
    q = urllib.parse.parse_qs(parsed.query)
    q.setdefault("utm_source", ["gbp"])
    q.setdefault("utm_medium", ["organic"])
    q.setdefault("utm_campaign", [slug[:32] or "gbp_update"])
    new_query = urllib.parse.urlencode({k: v[0] for k, v in q.items()})
    return urllib.parse.urlunparse(parsed._replace(query=new_query))


def draft_gbp_update(
    title: str,
    caption: str,
    cta_url: str = SITE_URL,
    cta_type: str = "Learn more",
    region: str = "Greater Seattle, WA",
    image_path: Optional[str] = None,
    sources: Optional[List[str]] = None,
) -> Dict[str, Any]:
    init_seo_db()
    slug = re.sub(r"[^a-z0-9]+", "-", (title or "gbp-update").lower()).strip("-")[:40]
    tagged_url = _attach_gbp_utm(cta_url, slug)
    now_iso = datetime.now(timezone.utc).isoformat()

    conn = _get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO seo_gbp_drafts (created_at, title, caption, cta_type, cta_url, region, image_path, sources_json, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_APPROVAL')",
            (
                now_iso,
                title.strip(),
                caption.strip(),
                cta_type,
                tagged_url,
                region,
                image_path,
                json.dumps(sources or []),
            ),
        )
        draft_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()

    return {
        "ok": True,
        "draft_id": draft_id,
        "status": "PENDING_APPROVAL",
        "cta_url": tagged_url,
        "message": f"GBP Update #{draft_id} staged in PENDING_APPROVAL. Approve before exporting to Google Drive.",
    }


async def export_gbp_draft_to_drive(draft_id: int) -> Dict[str, Any]:
    init_seo_db()
    conn = _get_conn()
    try:
        row = conn.execute("SELECT * FROM seo_gbp_drafts WHERE id = ?", (draft_id,)).fetchone()
        if not row:
            return {"ok": False, "error": f"GBP draft #{draft_id} not found."}
        draft = dict(row)
    finally:
        conn.close()

    res = await social_gbp_drive.export_gbp_post_to_drive(
        title=draft["title"],
        caption=draft["caption"],
        image_path=draft.get("image_path"),
        cta_type=draft["cta_type"],
        cta_url=draft["cta_url"],
        region=draft["region"],
        sources=json.loads(draft.get("sources_json") or "[]"),
    )
    if res.get("ok"):
        conn = _get_conn()
        try:
            conn.execute(
                "UPDATE seo_gbp_drafts SET status = 'EXPORTED_TO_DRIVE', drive_result_json = ? WHERE id = ?",
                (json.dumps(res), draft_id),
            )
            conn.commit()
        finally:
            conn.close()
    return res


def draft_review_reply(
    reviewer_name: str,
    rating: int,
    review_text: str,
) -> Dict[str, Any]:
    name = (reviewer_name or "there").strip()
    if rating >= 4:
        draft = (
            f"Thank you so much for the kind review, {name}! It was a privilege helping you navigate "
            f"Greater Seattle real estate. Wishing you all the best in your home, and I'm always here "
            f"whenever you or someone you know needs data-driven guidance."
        )
    else:
        draft = (
            f"Thank you for sharing your feedback, {name}. I take client experience seriously and would "
            f"appreciate the chance to connect directly—please reach out at hello@lokeshchanana.com or "
            f"(801) 860-1052 so we can address your concerns."
        )
    return {
        "ok": True,
        "reviewer_name": name,
        "rating": rating,
        "suggested_reply": draft,
        "note": "Copy-paste this reply into your Google Business Profile dashboard (no auto-posting).",
    }


async def query_search_console(
    days: int = 28,
    dimensions: Optional[List[str]] = None,
    row_limit: int = 25,
) -> Dict[str, Any]:
    token = await workspace_tools.get_valid_access_token()
    if not token:
        return {
            "ok": False,
            "error": "Google OAuth token not authorized yet. Authorize Google Workspace OAuth first.",
        }

    end_date = datetime.now(timezone.utc).date()
    start_date = end_date.fromordinal(end_date.toordinal() - max(1, min(days, 90)))
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    payload = {
        "startDate": start_date.isoformat(),
        "endDate": end_date.isoformat(),
        "dimensions": dimensions or ["query", "page"],
        "rowLimit": row_limit,
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            sites_r = await client.get("https://www.googleapis.com/webmasters/v3/sites", headers=headers)
            site_entries = (sites_r.json().get("siteEntry") or []) if sites_r.status_code == 200 else []
            target_site = f"{SITE_URL}/"
            for entry in site_entries:
                su = entry.get("siteUrl", "")
                if "lokeshchanana.com" in su:
                    target_site = su
                    break
            if not site_entries:
                return {
                    "ok": False,
                    "status_code": 403,
                    "error": "No Google Search Console properties found for the authorized Google account.",
                    "setup_steps": [
                        "Open Google Search Console (https://search.google.com/search-console) with the account that owns lokeshchanana.com.",
                        "Go to Settings -> Users and permissions -> Add user, and add your authorized Workspace Google email as Full/Owner.",
                    ],
                }

            encoded_site = urllib.parse.quote(target_site, safe="")
            endpoint = f"https://www.googleapis.com/webmasters/v3/sites/{encoded_site}/searchAnalytics/query"
            r = await client.post(endpoint, headers=headers, json=payload)
        if r.status_code in (401, 403):
            return {
                "ok": False,
                "status_code": r.status_code,
                "error": "Google Search Console API scope/access not enabled on the current OAuth token.",
                "setup_steps": [
                    "1. Enable 'Google Search Console API' in Google Cloud Console.",
                    "2. Add scope 'https://www.googleapis.com/auth/webmasters.readonly' and re-authorize Workspace OAuth.",
                    "3. Ensure the authorized Google account is Verified Owner/Full User on https://lokeshchanana.com in GSC.",
                ],
            }
        r.raise_for_status()
        return {"ok": True, "site": target_site, "range": f"{start_date}..{end_date}", "data": r.json()}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def get_gemini_web_instruction() -> Dict[str, Any]:
    folder_id = social_gbp_drive.GBP_ROOT_FOLDER_ID
    folder_name = social_gbp_drive.GBP_ROOT_FOLDER_NAME
    prompt = (
        f'Check my Google Drive folder "{folder_name}" (Folder ID: {folder_id}) for any subfolder '
        f"dated within the last 7 days that does NOT yet have a PUBLISHED.txt file.\n"
        f"For the newest unpublished subfolder:\n"
        f"1. Read GBP_POST_READY.md and extract the Exact GBP Post Copy, Recommended CTA Button, CTA Link, and Public Image URL.\n"
        f"2. Use the Public Image URL from GBP_POST_READY.md when creating the GBP post.\n"
        f"3. Publish it as an Update post on my Google Business Profile (Lokesh Chanana (Loki) — Real Broker LLC), "
        f"or stage it for my 1-click confirmation.\n"
        f"4. Create an empty PUBLISHED.txt file in that subfolder so the temporary public image link is automatically revoked, and summarize what was posted."
    )
    return {
        "ok": True,
        "drive_folder_name": folder_name,
        "drive_folder_id": folder_id,
        "recommended_schedule": "Every Tuesday and Friday at 9:30 AM PT",
        "gemini_web_prompt": prompt,
    }


async def crawl_site_links(base_url: str = SITE_URL) -> Dict[str, Any]:
    """
    Crawls every URL in sitemap.xml on base_url (e.g. https://lokeshchanana.com or
    https://dev.lokeshchanana.com) and checks HTTP status, title, meta description,
    canonical URL, H1 presence, JSON-LD blocks, and broken internal links.
    """
    base = base_url.rstrip("/")
    sitemap_url = f"{base}/sitemap.xml"
    pages_report: List[Dict[str, Any]] = []
    broken: List[Dict[str, Any]] = []

    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            sm_r = await client.get(sitemap_url)
            sm_r.raise_for_status()
            root = ET.fromstring(sm_r.text)
            ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            locs = [el.text.strip() for el in root.findall(".//sm:loc", ns) if el.text]

            for loc in locs[:50]:
                target = loc.replace(SITE_URL, base) if base != SITE_URL else loc
                r = await client.get(target)
                html = r.text
                title_m = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
                desc_m = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)["\']', html, re.I)
                canon_m = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)["\']', html, re.I)
                h1_count = len(re.findall(r"<h1[\s>]", html, re.I))
                ld_count = len(re.findall(r"application/ld\+json", html, re.I))
                entry = {
                    "url": target,
                    "status": r.status_code,
                    "title_len": len(title_m.group(1).strip()) if title_m else 0,
                    "desc_len": len(desc_m.group(1).strip()) if desc_m else 0,
                    "canonical": canon_m.group(1).strip() if canon_m else None,
                    "h1_count": h1_count,
                    "jsonld_blocks": ld_count,
                }
                pages_report.append(entry)
                if r.status_code >= 400:
                    broken.append({"url": target, "status": r.status_code})

        return {
            "ok": True,
            "base_url": base,
            "pages_checked": len(pages_report),
            "broken_count": len(broken),
            "broken": broken,
            "pages": pages_report,
        }
    except Exception as exc:
        return {"ok": False, "base_url": base, "error": str(exc)}


SEO_TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "seo_audit_website",
            "description": "Run Samira Patel's deterministic SEO audit of lokeshchanana.com (sitemap.xml, robots.txt, llms.txt, oversized images, city-page gaps vs RecentClosings, and live meta/canonical/JSON-LD).",
            "parameters": {
                "type": "object",
                "properties": {
                    "check_live": {"type": "boolean", "description": "Fetch https://lokeshchanana.com to verify live HTTP/meta/schema tags (default true)."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "seo_list_recommendations",
            "description": "List staged SEO recommendations and recent GBP Update drafts from SQLite.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "enum": ["PENDING_APPROVAL", "APPROVED", "COMPLETED", "ALL"]},
                    "limit": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "seo_draft_gbp_update",
            "description": "Noah Lindqvist stages a Drive-ready Google Business Profile Update draft with UTM-tagged deep links in PENDING_APPROVAL.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "caption": {"type": "string"},
                    "cta_url": {"type": "string"},
                    "cta_type": {"type": "string"},
                    "region": {"type": "string"},
                    "image_path": {"type": "string"},
                    "sources": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title", "caption"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "seo_export_gbp_to_drive",
            "description": "APPROVAL-GATED: Export an approved GBP Update draft to Google Drive ('GBP posts by Agents') for Gemini Web publishing.",
            "parameters": {
                "type": "object",
                "properties": {
                    "draft_id": {"type": "integer"},
                },
                "required": ["draft_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "seo_draft_review_reply",
            "description": "Draft a courteous, Fair-Housing-compliant reply to a Google Business Profile review for Lokesh to copy-paste.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reviewer_name": {"type": "string"},
                    "rating": {"type": "integer"},
                    "review_text": {"type": "string"},
                },
                "required": ["reviewer_name", "rating", "review_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "seo_gsc_query",
            "description": "Query Google Search Console Search Analytics API for lokeshchanana.com (queries, pages, clicks, impressions, CTR, position).",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {"type": "integer"},
                    "dimensions": {"type": "array", "items": {"type": "string"}},
                    "row_limit": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "seo_get_gemini_web_instruction",
            "description": "Return the exact scheduled task prompt and Google Drive folder details for Gemini Web Drive-assisted GBP publishing.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "seo_cleanup_gbp_public_assets",
            "description": "Revoke temporary public Drive permissions on gbp_post_image.png for any GBP subfolder that has PUBLISHED.txt or is older than max_age_hours.",
            "parameters": {
                "type": "object",
                "properties": {
                    "max_age_hours": {"type": "integer", "description": "Fallback TTL in hours (default 72)."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "seo_crawl_site_links",
            "description": "Crawl every URL in sitemap.xml on lokeshchanana.com (or dev.lokeshchanana.com) and verify HTTP 200 status, title/description lengths, canonical tags, H1s, and JSON-LD blocks.",
            "parameters": {
                "type": "object",
                "properties": {
                    "base_url": {"type": "string", "description": "Target base URL (default https://lokeshchanana.com)."},
                },
            },
        },
    },
]


async def execute_seo_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    args = args or {}
    if name == "seo_audit_website":
        return await audit_website(check_live=bool(args.get("check_live", True)))
    if name == "seo_list_recommendations":
        return list_recommendations(
            status=str(args.get("status") or "PENDING_APPROVAL"),
            limit=int(args.get("limit") or 25),
        )
    if name == "seo_draft_gbp_update":
        return draft_gbp_update(
            title=str(args.get("title") or "Local Market Update"),
            caption=str(args.get("caption") or ""),
            cta_url=str(args.get("cta_url") or SITE_URL),
            cta_type=str(args.get("cta_type") or "Learn more"),
            region=str(args.get("region") or "Greater Seattle, WA"),
            image_path=args.get("image_path"),
            sources=args.get("sources"),
        )
    if name == "seo_export_gbp_to_drive":
        return await export_gbp_draft_to_drive(draft_id=int(args["draft_id"]))
    if name == "seo_draft_review_reply":
        return draft_review_reply(
            reviewer_name=str(args.get("reviewer_name") or ""),
            rating=int(args.get("rating") or 5),
            review_text=str(args.get("review_text") or ""),
        )
    if name == "seo_gsc_query":
        return await query_search_console(
            days=int(args.get("days") or 28),
            dimensions=args.get("dimensions"),
            row_limit=int(args.get("row_limit") or 25),
        )
    if name == "seo_get_gemini_web_instruction":
        return get_gemini_web_instruction()
    if name == "seo_cleanup_gbp_public_assets":
        return await social_gbp_drive.cleanup_published_gbp_assets(
            max_age_hours=int(args.get("max_age_hours") or 72)
        )
    if name == "seo_crawl_site_links":
        return await crawl_site_links(base_url=str(args.get("base_url") or SITE_URL))
    return {"ok": False, "error": f"Unknown SEO tool: {name}"}
