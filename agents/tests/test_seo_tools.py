import os
import sys
import asyncio

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import seo_tools


def test_seo_audit_and_gbp_workflow(tmp_path, monkeypatch):
    monkeypatch.setattr(seo_tools, "SEO_DB_PATH", str(tmp_path / "test_seo.db"))
    seo_tools.init_seo_db()

    # 1. Website audit (offline mode)
    audit = asyncio.run(seo_tools.audit_website(check_live=False))
    assert audit["ok"] is True
    assert audit["findings"]["checks"]["robots_txt"] is True
    assert audit["findings"]["checks"]["llms_txt"] is True
    assert audit["findings"]["checks"]["sitemap_url_count"] >= 19

    # 2. List recommendations
    recs = seo_tools.list_recommendations("PENDING_APPROVAL")
    assert recs["ok"] is True
    assert len(recs["recommendations"]) >= 1

    # 3. Draft GBP Update with UTM tagging
    draft = seo_tools.draft_gbp_update(
        title="Puyallup Buyer Guide",
        caption="Exploring Puyallup homes near South Hill.",
        cta_url="https://lokeshchanana.com/cities/puyallup",
        region="Pierce County, WA",
    )
    assert draft["ok"] is True
    assert draft["status"] == "PENDING_APPROVAL"
    assert "utm_source=gbp" in draft["cta_url"]
    assert "utm_medium=organic" in draft["cta_url"]

    # 4. Review reply draft
    reply = seo_tools.draft_review_reply("Alex", 5, "Great experience!")
    assert reply["ok"] is True
    assert "Alex" in reply["suggested_reply"]

    # 5. Gemini Web instruction
    gw = seo_tools.get_gemini_web_instruction()
    assert gw["ok"] is True
    assert "GBP posts by Agents" in gw["gemini_web_prompt"]
    assert gw["drive_folder_id"] in gw["gemini_web_prompt"]


def test_seo_compare_performance_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(seo_tools, "SEO_DB_PATH", str(tmp_path / "test_seo_perf.db"))
    seo_tools.init_seo_db()

    async def fake_cf(days=14, hours=24):
        return {
            "ok": True,
            "flags": [{"severity": "HIGH", "code": "EDGE_5XX_ERRORS", "message": "Test 504 spike"}],
            "apex": {
                "cache_hit_pct": 97.3,
                "total_requests": 3300,
                "status_404": 20,
                "status_504": 5,
                "status_5xx": 5,
            },
            "worker": {
                "total_requests": 342,
                "total_errors": 0,
                "cpu_p50_ms": 0.57,
                "free_tier_usage_pct": 0.34,
            },
        }

    async def fake_gsc(days=28, dimensions=None, row_limit=25):
        if dimensions == ["page"]:
            return {
                "ok": True,
                "range": "2026-11-26..2026-12-24",
                "data": {"rows": [{"keys": ["https://lokeshchanana.com/cities/kirkland"], "impressions": 40, "clicks": 0, "ctr": 0.0, "position": 18.2}]},
            }
        return {
            "ok": True,
            "range": "2026-11-26..2026-12-24",
            "data": {"rows": [{"keys": ["kirkland real estate agent", "https://lokeshchanana.com/cities/kirkland"], "impressions": 15, "clicks": 0, "ctr": 0.0, "position": 19.5}]},
        }

    async def fake_ga4(days=28, row_limit=25):
        return {"ok": False, "configured": False, "error": "GA4 not yet authorized"}

    monkeypatch.setattr(seo_tools.cloudflare_analytics, "get_cloudflare_performance_summary", fake_cf)
    monkeypatch.setattr(seo_tools, "query_search_console", fake_gsc)
    monkeypatch.setattr(seo_tools, "query_ga4_report", fake_ga4)

    res = asyncio.run(seo_tools.compare_seo_performance(save_snapshot=True))
    assert res["ok"] is True
    assert res["snapshot_id"] == 1
    assert res["metrics"]["cloudflare"]["apex_cache_hit_pct"] == 97.3
    assert len(res["striking_distance_queries"]) == 1
    assert len(res["low_ctr_pages"]) == 1
    assert any(i["source"] == "cloudflare" for i in res["insights"])

    snaps = seo_tools.list_perf_snapshots(limit=5)
    assert snaps["ok"] is True
    assert len(snaps["snapshots"]) == 1
