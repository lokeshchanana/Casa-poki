"""
Read-Only Cloudflare Edge Analytics Module for Casa-poki SEO Team
=================================================================
Queries Cloudflare GraphQL Analytics API for zone `lokeshchanana.com` and
Worker `lokeshchanana-site` using scoped read-only credentials from
`/tank/agents/.env` (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`).

Safety Guarantees:
- 100% READ-ONLY (GraphQL POST queries only — zero DNS, cache purge, route, or Worker edits).
- Never logs, prints, or returns the API token.
- Zero-Spend Policy: uses Cloudflare's free included GraphQL Analytics API.
"""

import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx

CF_GRAPHQL_URL = "https://api.cloudflare.com/client/v4/graphql"
DEFAULT_ZONE_ID = "b6ce1c1f9d04ac4261073324264bc002"
DEFAULT_APEX_HOST = "lokeshchanana.com"
DEFAULT_WORKER_NAME = "lokeshchanana-site"


def _get_cf_config() -> Dict[str, str]:
    return {
        "token": os.environ.get("CLOUDFLARE_API_TOKEN", "").strip(),
        "account_id": os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip(),
        "zone_id": os.environ.get("CLOUDFLARE_ZONE_ID", "").strip() or DEFAULT_ZONE_ID,
    }


def is_configured() -> bool:
    cfg = _get_cf_config()
    return bool(cfg["token"] and cfg["account_id"] and cfg["zone_id"])


async def _graphql_query(query: str, variables: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = _get_cf_config()
    if not cfg["token"]:
        return {
            "ok": False,
            "configured": False,
            "error": "CLOUDFLARE_API_TOKEN is not loaded in agent-hub environment.",
        }
    headers = {
        "Authorization": f"Bearer {cfg['token']}",
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.post(
                CF_GRAPHQL_URL,
                headers=headers,
                json={"query": query, "variables": variables or {}},
            )
        if r.status_code in (401, 403):
            return {
                "ok": False,
                "status_code": r.status_code,
                "error": "Cloudflare API token lacks analytics read permission or is invalid.",
            }
        r.raise_for_status()
        payload = r.json()
        if payload.get("errors"):
            return {
                "ok": False,
                "error": payload["errors"][0].get("message", "Cloudflare GraphQL error"),
                "errors": payload["errors"],
            }
        return {"ok": True, "data": payload.get("data") or {}}
    except Exception as exc:
        return {"ok": False, "error": f"Cloudflare GraphQL request failed: {exc}"}


async def get_zone_daily_trend(days: int = 14) -> Dict[str, Any]:
    """Daily zone-wide request/byte/cache trend across lokeshchanana.com."""
    cfg = _get_cf_config()
    days = max(1, min(int(days or 14), 30))
    now = datetime.now(timezone.utc)
    since = (now - timedelta(days=days)).strftime("%Y-%m-%d")
    until = now.strftime("%Y-%m-%d")

    query = """
    query($zone: String!, $since: Date!, $until: Date!) {
      viewer {
        zones(filter: {zoneTag: $zone}) {
          httpRequests1dGroups(limit: 35, filter: {date_geq: $since, date_leq: $until}, orderBy: [date_ASC]) {
            dimensions { date }
            sum {
              requests
              cachedRequests
              bytes
              cachedBytes
              pageViews
              threats
            }
            uniq { uniques }
          }
        }
      }
    }
    """
    res = await _graphql_query(query, {"zone": cfg["zone_id"], "since": since, "until": until})
    if not res.get("ok"):
        return res

    zones = ((res.get("data") or {}).get("viewer") or {}).get("zones") or []
    rows = zones[0].get("httpRequests1dGroups") if zones else []
    trend: List[Dict[str, Any]] = []
    for row in rows or []:
        s = row.get("sum") or {}
        reqs = int(s.get("requests") or 0)
        cached_reqs = int(s.get("cachedRequests") or 0)
        b = int(s.get("bytes") or 0)
        cached_b = int(s.get("cachedBytes") or 0)
        trend.append({
            "date": (row.get("dimensions") or {}).get("date"),
            "requests": reqs,
            "cached_requests": cached_reqs,
            "request_hit_pct": round((cached_reqs / reqs) * 100, 2) if reqs else 0.0,
            "bytes": b,
            "cached_bytes": cached_b,
            "byte_hit_pct": round((cached_b / b) * 100, 2) if b else 0.0,
            "page_views": int(s.get("pageViews") or 0),
            "threats": int(s.get("threats") or 0),
            "uniques": int((row.get("uniq") or {}).get("uniques") or 0),
        })

    return {"ok": True, "range": f"{since}..{until}", "days": trend}


async def get_apex_breakdown(hours: int = 24, host: str = DEFAULT_APEX_HOST) -> Dict[str, Any]:
    """Cache status and HTTP status breakdown for apex host (lokeshchanana.com)."""
    cfg = _get_cf_config()
    hours = max(1, min(int(hours or 24), 168))
    now = datetime.now(timezone.utc)
    since = (now - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    until = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    query = """
    query($zone: String!, $since: Time!, $until: Time!, $host: String!) {
      viewer {
        zones(filter: {zoneTag: $zone}) {
          httpRequestsAdaptiveGroups(
            limit: 50,
            filter: {datetime_geq: $since, datetime_leq: $until, clientRequestHttpHost: $host}
          ) {
            count
            dimensions { cacheStatus edgeResponseStatus }
            sum { edgeResponseBytes }
          }
        }
      }
    }
    """
    res = await _graphql_query(query, {"zone": cfg["zone_id"], "since": since, "until": until, "host": host})
    if not res.get("ok"):
        return res

    zones = ((res.get("data") or {}).get("viewer") or {}).get("zones") or []
    groups = zones[0].get("httpRequestsAdaptiveGroups") if zones else []

    by_cache: Dict[str, int] = {}
    by_status: Dict[str, int] = {}
    total_reqs = 0
    total_bytes = 0
    cacheable_hits = 0
    cacheable_total = 0
    status_404 = 0
    status_504 = 0
    status_5xx = 0

    for g in groups or []:
        cnt = int(g.get("count") or 0)
        dims = g.get("dimensions") or {}
        cache_status = str(dims.get("cacheStatus") or "unknown")
        edge_status = int(dims.get("edgeResponseStatus") or 0)
        b = int((g.get("sum") or {}).get("edgeResponseBytes") or 0)

        total_reqs += cnt
        total_bytes += b
        by_cache[cache_status] = by_cache.get(cache_status, 0) + cnt
        by_status[str(edge_status)] = by_status.get(str(edge_status), 0) + cnt

        if edge_status in (200, 206, 304) and cache_status in ("hit", "miss", "revalidated", "stale"):
            cacheable_total += cnt
            if cache_status == "hit":
                cacheable_hits += cnt
        if edge_status == 404:
            status_404 += cnt
        if edge_status == 504:
            status_504 += cnt
        if 500 <= edge_status <= 599:
            status_5xx += cnt

    cache_hit_pct = round((cacheable_hits / cacheable_total) * 100, 2) if cacheable_total else 0.0

    return {
        "ok": True,
        "host": host,
        "window_hours": hours,
        "range": f"{since}..{until}",
        "total_requests": total_reqs,
        "total_bytes": total_bytes,
        "cacheable_requests": cacheable_total,
        "cache_hits": cacheable_hits,
        "cache_hit_pct": cache_hit_pct,
        "status_404": status_404,
        "status_504": status_504,
        "status_5xx": status_5xx,
        "by_cache_status": by_cache,
        "by_status_code": by_status,
    }


async def get_worker_health(hours: int = 24, script_name: str = DEFAULT_WORKER_NAME) -> Dict[str, Any]:
    """Worker invocation count, errors, CPU & duration quantiles for lokeshchanana-site."""
    cfg = _get_cf_config()
    if not cfg["account_id"]:
        return {"ok": False, "configured": False, "error": "CLOUDFLARE_ACCOUNT_ID is not set."}

    hours = max(1, min(int(hours or 24), 168))
    now = datetime.now(timezone.utc)
    since = (now - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    until = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    query = """
    query($acct: String!, $since: Time!, $until: Time!, $script: String!) {
      viewer {
        accounts(filter: {accountTag: $acct}) {
          workersInvocationsAdaptive(
            limit: 20,
            filter: {datetime_geq: $since, datetime_leq: $until, scriptName: $script}
          ) {
            dimensions { scriptName status }
            sum { requests errors subrequests }
            quantiles { cpuTimeP50 cpuTimeP99 durationP50 durationP99 }
          }
        }
      }
    }
    """
    res = await _graphql_query(
        query,
        {"acct": cfg["account_id"], "since": since, "until": until, "script": script_name},
    )
    if not res.get("ok"):
        return res

    accts = ((res.get("data") or {}).get("viewer") or {}).get("accounts") or []
    rows = accts[0].get("workersInvocationsAdaptive") if accts else []

    total_reqs = 0
    total_errors = 0
    total_subreqs = 0
    breakdown: List[Dict[str, Any]] = []
    cpu_p50 = None
    cpu_p99 = None
    dur_p50_ms = None
    dur_p99_ms = None

    for row in rows or []:
        st = (row.get("dimensions") or {}).get("status")
        s = row.get("sum") or {}
        q = row.get("quantiles") or {}
        reqs = int(s.get("requests") or 0)
        errs = int(s.get("errors") or 0)
        subs = int(s.get("subrequests") or 0)
        total_reqs += reqs
        total_errors += errs
        total_subreqs += subs
        item = {
            "status": st,
            "requests": reqs,
            "errors": errs,
            "subrequests": subs,
            "cpu_time_p50_us": q.get("cpuTimeP50"),
            "cpu_time_p99_us": q.get("cpuTimeP99"),
            "duration_p50_ms": round(float(q.get("durationP50") or 0) * 1000, 2),
            "duration_p99_ms": round(float(q.get("durationP99") or 0) * 1000, 2),
        }
        breakdown.append(item)
        if st == "success":
            cpu_p50 = round(float(q.get("cpuTimeP50") or 0) / 1000, 2)
            cpu_p99 = round(float(q.get("cpuTimeP99") or 0) / 1000, 2)
            dur_p50_ms = item["duration_p50_ms"]
            dur_p99_ms = item["duration_p99_ms"]

    # Free tier is 100,000 invocations/day
    daily_free_limit = 100_000 * max(1.0, hours / 24.0)
    free_tier_pct = round((total_reqs / daily_free_limit) * 100, 3)

    return {
        "ok": True,
        "script_name": script_name,
        "window_hours": hours,
        "total_requests": total_reqs,
        "total_errors": total_errors,
        "total_subrequests": total_subreqs,
        "cpu_p50_ms": cpu_p50,
        "cpu_p99_ms": cpu_p99,
        "duration_p50_ms": dur_p50_ms,
        "duration_p99_ms": dur_p99_ms,
        "free_tier_usage_pct": free_tier_pct,
        "breakdown": breakdown,
    }


def _rate_cwv(metric: str, value: Optional[float]) -> Optional[str]:
    if value is None:
        return None
    thresholds = {
        "lcp_ms": (2500.0, 4000.0),
        "inp_ms": (200.0, 500.0),
        "cls": (0.1, 0.25),
        "fcp_ms": (1800.0, 3000.0),
        "ttfb_ms": (800.0, 1800.0),
    }
    if metric not in thresholds:
        return None
    good, poor = thresholds[metric]
    if value <= good:
        return "good"
    if value <= poor:
        return "needs_improvement"
    return "poor"


async def get_web_vitals(days: int = 7, host: str = DEFAULT_APEX_HOST) -> Dict[str, Any]:
    """Real-user Core Web Vitals & RUM pageloads from Cloudflare Web Analytics (free tier)."""
    cfg = _get_cf_config()
    if not cfg["account_id"]:
        return {"ok": False, "configured": False, "error": "CLOUDFLARE_ACCOUNT_ID is not set."}

    days = max(1, min(int(days or 7), 30))
    now = datetime.now(timezone.utc)
    since = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    until = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    query = """
    query($acct: String!, $since: Time!, $until: Time!, $host: String!) {
      viewer {
        accounts(filter: {accountTag: $acct}) {
          rumPageloadEventsAdaptiveGroups(
            limit: 5,
            filter: {datetime_geq: $since, datetime_leq: $until, requestHost: $host}
          ) {
            count
            sum { visits }
          }
          rumWebVitalsEventsAdaptiveGroups(
            limit: 5,
            filter: {datetime_geq: $since, datetime_leq: $until, requestHost: $host}
          ) {
            count
            quantiles {
              largestContentfulPaintP75
              interactionToNextPaintP75
              cumulativeLayoutShiftP75
              firstContentfulPaintP75
              timeToFirstByteP75
            }
          }
        }
      }
    }
    """
    res = await _graphql_query(
        query,
        {"acct": cfg["account_id"], "since": since, "until": until, "host": host},
    )
    if not res.get("ok"):
        return res

    accts = ((res.get("data") or {}).get("viewer") or {}).get("accounts") or []
    acct = accts[0] if accts else {}
    pageloads = acct.get("rumPageloadEventsAdaptiveGroups") or []
    vitals_rows = acct.get("rumWebVitalsEventsAdaptiveGroups") or []

    page_views = int(pageloads[0].get("count") or 0) if pageloads else 0
    visits = int(((pageloads[0].get("sum") or {}).get("visits")) or 0) if pageloads else 0

    samples = 0
    lcp_ms = inp_ms = cls_val = fcp_ms = ttfb_ms = None
    if vitals_rows:
        samples = int(vitals_rows[0].get("count") or 0)
        q = vitals_rows[0].get("quantiles") or {}

        def _us_to_ms(val: Any) -> Optional[float]:
            if val is None:
                return None
            return round(float(val) / 1000.0, 1)

        lcp_ms = _us_to_ms(q.get("largestContentfulPaintP75"))
        inp_ms = _us_to_ms(q.get("interactionToNextPaintP75"))
        fcp_ms = _us_to_ms(q.get("firstContentfulPaintP75"))
        ttfb_ms = _us_to_ms(q.get("timeToFirstByteP75"))
        if q.get("cumulativeLayoutShiftP75") is not None:
            cls_val = round(float(q["cumulativeLayoutShiftP75"]), 4)

    return {
        "ok": True,
        "host": host,
        "window_days": days,
        "range": f"{since}..{until}",
        "page_views": page_views,
        "visits": visits,
        "cwv_samples": samples,
        "lcp_p75_ms": lcp_ms,
        "inp_p75_ms": inp_ms,
        "cls_p75": cls_val,
        "fcp_p75_ms": fcp_ms,
        "ttfb_p75_ms": ttfb_ms,
        "ratings": {
            "lcp": _rate_cwv("lcp_ms", lcp_ms),
            "inp": _rate_cwv("inp_ms", inp_ms),
            "cls": _rate_cwv("cls", cls_val),
            "fcp": _rate_cwv("fcp_ms", fcp_ms),
            "ttfb": _rate_cwv("ttfb_ms", ttfb_ms),
        },
    }


async def get_cloudflare_performance_summary(days: int = 14, hours: int = 24) -> Dict[str, Any]:
    """Unified read-only Cloudflare summary with SEO/reliability anomaly flags."""
    if not is_configured():
        return {
            "ok": False,
            "configured": False,
            "error": "CLOUDFLARE_API_TOKEN or CLOUDFLARE_ACCOUNT_ID missing from agent-hub environment.",
        }

    daily = await get_zone_daily_trend(days=days)
    apex = await get_apex_breakdown(hours=hours)
    worker = await get_worker_health(hours=hours)
    web_vitals = await get_web_vitals(days=min(days, 30), host=DEFAULT_APEX_HOST)

    flags: List[Dict[str, str]] = []
    if apex.get("ok"):
        if apex["cacheable_requests"] >= 20 and apex["cache_hit_pct"] < 75.0:
            flags.append({
                "severity": "MEDIUM",
                "code": "LOW_CACHE_HIT_RATE",
                "message": f"Apex cache hit rate is {apex['cache_hit_pct']}% (target >= 85% for static assets/R2).",
            })
        if apex["status_5xx"] >= 5:
            flags.append({
                "severity": "HIGH",
                "code": "EDGE_5XX_ERRORS",
                "message": (
                    f"{apex['status_5xx']} HTTP 5xx responses (including {apex['status_504']} x 504) "
                    f"on {apex['host']} in the last {hours}h. Check Tunnel/origin stability or recent cutover timing."
                ),
            })
        if apex["status_404"] >= 100:
            flags.append({
                "severity": "LOW",
                "code": "HIGH_404_COUNT",
                "message": (
                    f"{apex['status_404']} HTTP 404 responses on {apex['host']} in the last {hours}h "
                    "(often bot scanners, but verify sitemap/backlinks for real broken URLs)."
                ),
            })
    if worker.get("ok"):
        if worker["total_errors"] > 0:
            flags.append({
                "severity": "HIGH",
                "code": "WORKER_ERRORS",
                "message": f"Worker {worker['script_name']} recorded {worker['total_errors']} errors in the last {hours}h.",
            })
        if worker["free_tier_usage_pct"] > 50.0:
            flags.append({
                "severity": "MEDIUM",
                "code": "WORKER_QUOTA_HEADROOM",
                "message": f"Worker invocations at {worker['free_tier_usage_pct']}% of free-tier allowance.",
            })
    if web_vitals.get("ok") and web_vitals.get("cwv_samples", 0) >= 5:
        ratings = web_vitals.get("ratings") or {}
        if ratings.get("lcp") in ("needs_improvement", "poor"):
            flags.append({
                "severity": "MEDIUM" if ratings["lcp"] == "needs_improvement" else "HIGH",
                "code": "CWV_LCP_SLOW",
                "message": f"Real-user LCP P75 is {web_vitals['lcp_p75_ms']} ms ({ratings['lcp']}; target <= 2500 ms).",
            })
        if ratings.get("inp") in ("needs_improvement", "poor"):
            flags.append({
                "severity": "MEDIUM" if ratings["inp"] == "needs_improvement" else "HIGH",
                "code": "CWV_INP_SLOW",
                "message": f"Real-user INP P75 is {web_vitals['inp_p75_ms']} ms ({ratings['inp']}; target <= 200 ms).",
            })
        if ratings.get("cls") in ("needs_improvement", "poor"):
            flags.append({
                "severity": "MEDIUM" if ratings["cls"] == "needs_improvement" else "HIGH",
                "code": "CWV_CLS_HIGH",
                "message": f"Real-user CLS P75 is {web_vitals['cls_p75']} ({ratings['cls']}; target <= 0.1).",
            })

    return {
        "ok": bool(daily.get("ok") or apex.get("ok") or worker.get("ok") or web_vitals.get("ok")),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "flags": flags,
        "apex": apex,
        "worker": worker,
        "web_vitals": web_vitals,
        "daily_trend": daily,
        "note": "Read-only Cloudflare Free-tier analytics including RUM Web Analytics Core Web Vitals (LCP, INP, CLS, FCP, TTFB P75).",
    }
