import asyncio
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import social_critic
import social_db
import social_html_studio
import social_pipeline
import social_research
import social_tools


class TestSocialMediaV3Overhaul(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._orig_db = social_db.DB_PATH
        self._orig_social_dir = social_db.SOCIAL_DIR
        social_db.DB_PATH = os.path.join(self._tmp.name, "test_social_v3.db")
        social_db.SOCIAL_DIR = self._tmp.name
        os.makedirs(os.path.join(self._tmp.name, "avatars"), exist_ok=True)
        os.makedirs(os.path.join(self._tmp.name, "photos"), exist_ok=True)
        social_db.init_social_db()

    def tearDown(self):
        social_db.DB_PATH = self._orig_db
        social_db.SOCIAL_DIR = self._orig_social_dir
        self._tmp.cleanup()

    def test_prioritized_rss_registry_seeded_across_all_wa_counties(self):
        feeds = social_db.list_rss_feeds()
        self.assertGreaterEqual(len(feeds), 20)
        p1 = [f for f in feeds if f["priority"] == 1]
        p2 = [f for f in feeds if f["priority"] == 2]
        self.assertGreaterEqual(len(p1), 6)
        self.assertGreaterEqual(len(p2), 8)
        all_counties = {c for f in feeds for c in f["counties"]}
        for required in ("WA State", "King", "Pierce", "Thurston", "Snohomish"):
            self.assertIn(required, all_counties, f"Missing coverage for {required}")

    def test_strict_rss_date_parsing_and_freshness_ttl(self):
        now = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc)

        # Undated item -> ALWAYS rejected
        ok, _, _ = social_research.check_item_freshness(None, 168, now_utc=now)
        self.assertFalse(ok)

        # 2025 stale article -> REJECTED
        dt_2025 = social_research.parse_rss_datetime("Mon, 15 Sep 2025 14:00:00 GMT")
        ok, _, _ = social_research.check_item_freshness(dt_2025, 168, now_utc=now)
        self.assertFalse(ok)

        # 72h-old mortgage rate article -> REJECTED under 48h rate TTL
        dt_72h = now - timedelta(hours=72)
        ok, _, _ = social_research.check_item_freshness(dt_72h, 48, now_utc=now)
        self.assertFalse(ok)

        # 12h-old mortgage rate article -> ACCEPTED
        dt_12h = now - timedelta(hours=12)
        ok, _, _ = social_research.check_item_freshness(dt_12h, 48, now_utc=now)
        self.assertTrue(ok)

        # 25-day-old official NWMLS monthly snapshot -> ACCEPTED under 35d (840h) TTL
        dt_25d = now - timedelta(days=25)
        ok, _, _ = social_research.check_item_freshness(dt_25d, 840, now_utc=now)
        self.assertTrue(ok)

    def test_county_tagging_and_relevance_filter(self):
        self.assertEqual(
            social_research.detect_wa_counties("Olympia City Council reviews rental housing registry"),
            ["Thurston"],
        )
        self.assertEqual(
            social_research.detect_wa_counties("Tacoma and Gig Harbor home prices rise in Pierce County"),
            ["Pierce"],
        )
        self.assertEqual(
            social_research.detect_wa_counties("Everett and Lynnwood Light Rail boosts Snohomish townhomes"),
            ["Snohomish"],
        )
        # Noise exclusion: obituaries / sports rejected even on local paper feeds
        feed = {"id": "feed_everett_herald", "priority": 2, "feed_category": "local_news_filtered", "requires_re_filter": True}
        is_rel, _, _ = social_research.evaluate_relevance("Death notices for Dec. 2", "Local notices", feed)
        self.assertFalse(is_rel)
        is_rel2, score2, _ = social_research.evaluate_relevance(
            "Everett home inventory rises 12% as buyers gain leverage",
            "Snohomish County median home price reaches $745,000",
            feed,
        )
        self.assertTrue(is_rel2)
        self.assertGreater(score2, 7.0)

    def test_audrey_blocks_unsourced_hallucinated_and_stale_market_posts(self):
        now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        stale_iso = (datetime.now(timezone.utc) - timedelta(days=4)).replace(microsecond=0).isoformat().replace("+00:00", "Z")

        # 1. Market update with NO RSS item -> HARD FAIL
        lint0 = social_critic.lint_social_draft(
            caption="Seattle mortgage rates just dropped to 5.5% today!",
            platform="twitter",
            rss_items=[],
            post_category="market_update",
        )
        self.assertFalse(lint0["passed"])

        # 2. Stale 4-day-old mortgage rate RSS item -> HARD FAIL (>48h TTL)
        stale_rate_item = {
            "id": "rss_stale",
            "source_name": "Mortgage News Daily — Daily Rates",
            "feed_category": "mortgage_rates",
            "published_at": stale_iso,
            "title": "Mortgage Rates Hold Near 6.45%",
            "summary": "30-year fixed rates averaged 6.45%.",
            "full_text": "30-year fixed rates averaged 6.45% per Mortgage News Daily.",
        }
        lint_stale = social_critic.lint_social_draft(
            caption="30-year mortgage rates sit near 6.45% per Mortgage News Daily.",
            platform="twitter",
            rss_items=[stale_rate_item],
            post_category="market_update",
        )
        self.assertFalse(lint_stale["passed"])

        # 3. Fresh RSS item, BUT draft hallucinates "$999,000" & "5.1%" not in source -> HARD FAIL
        fresh_item = {
            "id": "rss_fresh",
            "source_name": "NWMLS (Northwest MLS)",
            "feed_category": "market_data",
            "published_at": now_iso,
            "title": "Market Snapshot October 2026",
            "summary": "King County median residential price reached $895,000, up 3.2% year-over-year.",
            "full_text": "NWMLS reported King County median price at $895,000 (+3.2% YoY) with 34 days on market.",
        }
        lint_hallucinated = social_critic.lint_social_draft(
            caption="King County median home price hit $999,000 with rates at 5.1% per NWMLS.",
            platform="twitter",
            rss_items=[fresh_item],
            post_category="market_update",
        )
        self.assertFalse(lint_hallucinated["passed"])
        self.assertIn("$999,000", lint_hallucinated["provenance"]["unsupported_numbers"])

        # 4. Fresh RSS item, missing source citation -> HARD FAIL
        lint_uncited = social_critic.lint_social_draft(
            caption="King County median home price reached $895,000, up 3.2% year-over-year.",
            platform="twitter",
            rss_items=[fresh_item],
            post_category="market_update",
        )
        self.assertFalse(lint_uncited["passed"])

        # 5. Fresh RSS item, exact verified stats + source citation + clean X rules -> PASS!
        lint_ok = social_critic.lint_social_draft(
            caption="King County median price reached $895,000 (+3.2% YoY) in the Oct 2026 NWMLS Market Snapshot. Buyers have more room to negotiate.",
            platform="twitter",
            rss_items=[fresh_item],
            post_category="market_update",
        )
        self.assertTrue(lint_ok["passed"], f"Unexpected lint failures: {lint_ok['issues']}")

    def test_audrey_blocks_unbacked_cta_and_x_signature(self):
        lint_cta = social_critic.lint_social_draft(
            caption="Comment GUIDE for my sheet! Lokesh Chanana (Loki) | Real Broker LLC",
            platform="instagram_post",
            post_category="ig_reminder_humor",
        )
        self.assertFalse(lint_cta["passed"])

        lint_x_sig = social_critic.lint_social_draft(
            caption="Seattle home tours in the rain hit different. Lokesh Chanana | Real Broker LLC",
            platform="twitter",
            post_category="custom",
        )
        self.assertFalse(lint_x_sig["passed"])

    def test_fair_avatar_rotation_and_anti_monotony_visual_styles(self):
        # Seed 3 dummy avatars: 1 MASTER (used 5x) and 2 APPROVED (used 0x)
        for fname, st, uses in [
            ("loki_vec_master_pointing_left.png", "MASTER", 5),
            ("loki_vec_laughing_humor.png", "APPROVED", 0),
            ("loki_vec_tablet_charts.png", "APPROVED", 0),
        ]:
            fp = os.path.join(self._tmp.name, "avatars", fname)
            with open(fp, "wb") as f:
                f.write(b"fake_png")
            a = social_db.register_media_asset("avatar", fname, fp, pose_or_tags=fname, approval_status=st)
            if uses:
                with social_db._conn() as c:
                    c.execute("UPDATE social_media_assets SET usage_count = ? WHERE id = ?", (uses, a["id"]))

        # Even though MASTER exists, rotation MUST pick least-used APPROVED avatar (not starve others!)
        pick_general = social_tools.pick_visual_asset_v2("animated_avatar")
        self.assertNotIn("master_pointing_left", pick_general["primary"])

        # Mood preference picks laughing_humor specifically
        pick_humor = social_tools.pick_visual_asset_v2("animated_avatar", mood_preference="laughing")
        self.assertIn("laughing_humor", pick_humor["primary"])

        # Anti-monotony visual style selector never repeats the last 4 styles
        recent = ["pnw_magazine_editorial", "warm_newsprint_pullquote", "emerald_swiss_data", "puget_fog_minimalist"]
        chosen = social_html_studio.pick_fresh_visual_style(recent_styles=recent)
        self.assertNotIn(chosen["id"], recent)

    def test_ig_cadence_guard_and_reminder_cooldown(self):
        # Initially 0 IG posts -> cadence check triggers reminder post when no RSS items exist
        with patch.object(social_pipeline, "_render_non_monotonous_media", new=AsyncMock(return_value=([], "bespoke_html", []))):
            res1 = asyncio.run(social_pipeline.run_ig_cadence_reminder_check(target_min_per_week=2, use_agy=False))
            self.assertTrue(res1["ok"])
            self.assertEqual(len(res1["posts_created"]), 1)
            self.assertEqual(res1["posts_created"][0]["post_category"], "ig_reminder_humor")

            # Immediate second check hits 5-day reminder cooldown ("far and few in-between")!
            res2 = asyncio.run(social_pipeline.run_ig_cadence_reminder_check(target_min_per_week=2, reminder_cooldown_days=5.0, use_agy=False))
            self.assertEqual(res2["action"], "SKIP_REMINDER_COOLDOWN")
            self.assertEqual(len(res2["posts_created"]), 0)

            # Once 2 IG posts exist in last 7d -> skips cleanly on target
            social_db.create_social_post(
                platform="instagram_post",
                title="Second IG Post",
                caption="Test IG post.\n\nLokesh Chanana (Loki) | Real Broker LLC",
                status="PENDING_APPROVAL",
            )
            res3 = asyncio.run(social_pipeline.run_ig_cadence_reminder_check(target_min_per_week=2, use_agy=False))
            self.assertEqual(res3["action"], "SKIP_ON_TARGET")

    def test_revision_intent_negation_and_ref_edit(self):
        post = {
            "platform": "instagram_post",
            "title": "South Sound Eats Head North to Seattle",
            "visual_mode": "real_photo",
            "visual_style": "polaroid_pnw_scrapbook",
            "caption": "South Sound food favorites are expanding into Seattle.",
        }
        # Negation: "Poki or my picture is not relevant" + food dish -> scratch AI image, NO Poki/Loki, keep layout
        intent_neg = social_pipeline._fallback_revision_intent(
            post,
            "find a picture of related food dish and use it in this pose, Poki or my picture is not relevant to the post",
        )
        self.assertEqual(intent_neg["visual_mode"], "ai_generated")
        self.assertEqual(intent_neg["ai_image_source"], "scratch")
        self.assertTrue(intent_neg["exclude_owner_or_poki"])
        self.assertTrue(intent_neg["keep_layout"])
        self.assertEqual(intent_neg["subject_preference"], "none")
        self.assertNotIn("Pacific Northwest home", intent_neg["image_prompt"])

        # Reference edit: "create an image of Poki in a yellow raincoat" -> edit_poki_photo
        intent_poki = social_pipeline._fallback_revision_intent(
            post,
            "create an image of Poki in a yellow raincoat at Pike Place Market",
        )
        self.assertEqual(intent_poki["visual_mode"], "ai_generated")
        self.assertEqual(intent_poki["ai_image_source"], "edit_poki_photo")
        self.assertFalse(intent_poki["exclude_owner_or_poki"])

        # Avatar edit: "generate an illustration modifying my avatar holding espresso" -> edit_avatar
        intent_av = social_pipeline._fallback_revision_intent(
            post,
            "generate an illustration modifying my avatar holding espresso",
        )
        self.assertEqual(intent_av["visual_mode"], "ai_generated")
        self.assertEqual(intent_av["ai_image_source"], "edit_avatar")
        self.assertFalse(intent_av["exclude_owner_or_poki"])

        # End-to-end revise_social_post keeps layout & never passes a Loki/Poki ref image on exclusion
        saved = social_db.create_social_post(
            platform="instagram_post",
            title="South Sound Eats Head North to Seattle",
            caption="South Sound food favorites are expanding into Seattle.",
            visual_mode="real_photo",
            status="PENDING_APPROVAL",
        )
        social_db.update_social_post(saved["id"], visual_style="polaroid_pnw_scrapbook")
        fake_draft = {
            "headline": "South Sound Eats Head North to Seattle",
            "hook": "South Sound food favorites move north.",
            "storyline": "Auburn and Tacoma spots expand into Seattle.",
            "caption": "South Sound food favorites are expanding into Seattle.\n\nLokesh Chanana (Loki) | Real Broker LLC",
            "hashtags": "#SeattleFood",
            "bullets": ["Sonora Carne Asada House"],
        }
        render_mock = AsyncMock(return_value=(["/tmp/fake.png"], "ai_generated", ["ast_gen_1"]))
        with (
            patch.object(social_pipeline, "_call_agy_json", new=AsyncMock(side_effect=[
                {
                    "visual_mode": "ai_generated",
                    "ai_image_source": "scratch",
                    "image_prompt": "50mm food photography of carne asada tacos and Vietnamese BBQ skewers",
                    "subject_preference": "none",
                    "exclude_owner_or_poki": True,
                    "keep_layout": True,
                },
                fake_draft,
            ])),
            patch.object(social_critic, "verify_claims_against_rss_with_llm", new=AsyncMock(return_value={"verified": True, "notes": ""})),
            patch.object(social_critic, "score_social_draft", return_value={"passed": True, "overall_score": 9.2, "lint": {}, "feedback": []}),
            patch.object(social_pipeline, "_render_non_monotonous_media", new=render_mock),
        ):
            res = asyncio.run(social_pipeline.revise_social_post(
                saved["id"],
                "find a picture of related food dish and use it in this pose, Poki or my picture is not relevant to the post",
                use_agy=True,
            ))
        self.assertTrue(res["ok"])
        self.assertEqual(res["post"]["visual_mode"], "ai_generated")
        self.assertEqual(res["post"]["visual_style"], "polaroid_pnw_scrapbook")
        self.assertEqual(res["post"]["asset_ids"], ["ast_gen_1"])
        call_kwargs = render_mock.call_args.kwargs
        self.assertIsNone(call_kwargs["ref_image_path"])
        self.assertIn("carne asada", call_kwargs["ai_image_prompt"])


if __name__ == "__main__":
    unittest.main()
