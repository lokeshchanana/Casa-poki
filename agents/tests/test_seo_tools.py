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
