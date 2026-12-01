import asyncio
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import state_store
from context_manager import inspect_artifact_data, store_or_inline_tool_output
from hooks import pre_tool_use_hook
from llm_gateway import parse_antigravity_output, select_model_tier
from multimodal import save_and_extract_attachment
from subagent_runtime import SPECIALIST_TOOL_MAP, get_tools_for_agent
from web_research import fetch_webpage


class TestAgentHubV2Parity(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._orig_db = state_store.DB_PATH
        state_store.DB_PATH = os.path.join(self._tmp.name, "test_agent_system.db")
        state_store.init_store()

    def tearDown(self):
        state_store.DB_PATH = self._orig_db
        self._tmp.cleanup()

    def test_parallel_tool_call_parser(self):
        raw = '```json\n{"tool_calls":[{"name":"web_search","arguments":{"query":"WA rates"}},{"name":"ha_health_check","arguments":{}}]}\n```'
        leading, calls = parse_antigravity_output(raw)
        self.assertEqual(leading, "")
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["function"]["name"], "web_search")
        self.assertEqual(calls[1]["function"]["name"], "ha_health_check")

    def test_model_tier_routing(self):
        self.assertIn("flash", select_model_tier(task_type="audit"))
        self.assertIn("carbon", select_model_tier(agent_name="tax_auditor"))
        self.assertIn("hydrogen", select_model_tier(agent_name="manager", user_message="hello"))

    def test_all_12_specialists_have_tools(self):
        for spec_id in SPECIALIST_TOOL_MAP:
            tools = get_tools_for_agent(spec_id)
            self.assertGreater(len(tools), 0, f"Specialist {spec_id} resolved 0 tools")

    def test_pre_tool_use_hook_keeps_add_update_automated_and_gates_deletes(self):
        self.assertEqual(
            pre_tool_use_hook("create_contact", {"name": "Lokesh", "email": "lokeshchanana@gmail.com"})["decision"],
            "ALLOW",
        )
        self.assertEqual(
            pre_tool_use_hook("update_contact", {"contact_id": "123", "market": "Bellevue"})["decision"],
            "ALLOW",
        )
        self.assertEqual(
            pre_tool_use_hook("finance_record_bill", {"vendor": "Test", "total": 10.0})["decision"],
            "ALLOW",
        )
        self.assertEqual(
            pre_tool_use_hook("delete_contact", {"contact_id": "123"})["decision"],
            "REQUIRE_APPROVAL",
        )
        self.assertEqual(
            pre_tool_use_hook("crm_entity_operation", {"entity": "people", "action": "delete", "id": "123"})["decision"],
            "REQUIRE_APPROVAL",
        )
        self.assertEqual(
            pre_tool_use_hook("create_contact", {"name": "Fake", "email": "foo@example.com"})["decision"],
            "BLOCK",
        )
        self.assertEqual(
            pre_tool_use_hook("infra_restart_container", {"container_name": "real-estate"})["decision"],
            "BLOCK",
        )

    def test_artifact_store_prevents_silent_truncation(self):
        big_payload = {"ok": True, "contacts": [{"id": i, "name": f"Client {i}"} for i in range(300)]}
        preview_str = store_or_inline_tool_output("sess_1", "search_contacts", big_payload, max_inline_chars=1500)
        preview = json.loads(preview_str)
        self.assertTrue(preview.get("stored_full_output"))
        art_id = preview["artifact_id"]
        page = inspect_artifact_data(art_id, query="Client 250", offset=0, limit=10)
        self.assertTrue(page["ok"])
        self.assertEqual(page["total_matching"], 1)
        self.assertEqual(page["items"][0]["id"], 250)

    def test_zero_spend_search_quota_hard_cap(self):
        res_ok = state_store.reserve_search_quota("tavily", credits=35, monthly_limit=900, daily_limit=35)
        self.assertTrue(res_ok["allowed"])
        res_blocked = state_store.reserve_search_quota("tavily", credits=1, monthly_limit=900, daily_limit=35)
        self.assertFalse(res_blocked["allowed"])
        self.assertEqual(res_blocked["reason"], "free_tier_cap_reached")

    def test_ssrf_guard_blocks_internal_ips(self):
        res1 = asyncio.run(fetch_webpage("http://127.0.0.1:8094/api/manager/health"))
        self.assertFalse(res1["ok"])
        res2 = asyncio.run(fetch_webpage("http://192.168.1.240:8085/"))
        self.assertFalse(res2["ok"])

    def test_multimodal_text_extraction(self):
        res = save_and_extract_attachment("sample.txt", b"Invoice #991 Total $42.50", "text/plain")
        self.assertTrue(res["ok"])
        self.assertIn("Invoice #991", res["extracted_text"])

    def test_brevo_blacklist_rule_buyer_vs_customer(self):
        from unittest.mock import AsyncMock, MagicMock
        import brevo_sync

        self.assertTrue(brevo_sync._is_buyer_or_past_client({"contactRole": "Buyer"}))
        self.assertTrue(brevo_sync._is_buyer_or_past_client({"contactRole": "Customer", "lifecycleStage": "Past Client"}))
        self.assertFalse(brevo_sync._is_buyer_or_past_client({"contactRole": "Customer", "lifecycleStage": "Lead"}))

        mock_client = MagicMock()
        mock_client.patch = AsyncMock(return_value=MagicMock(status_code=200))
        mock_client.delete = AsyncMock(return_value=MagicMock(status_code=200))

        # Buyer -> kept + PATCH canEmail=False
        act_buyer = asyncio.run(
            brevo_sync._apply_brevo_blacklist_to_person(
                mock_client,
                {"id": "p1", "contactRole": "Buyer", "canEmail": True},
                "lokeshchanana@gmail.com",
            )
        )
        self.assertIn("canEmail = false", act_buyer)
        mock_client.patch.assert_awaited_once()
        mock_client.delete.assert_not_awaited()

        # Customer -> deleted
        act_cust = asyncio.run(
            brevo_sync._apply_brevo_blacklist_to_person(
                mock_client,
                {"id": "p2", "contactRole": "Customer", "canEmail": True},
                "lokeshchanana@gmail.com",
            )
        )
        self.assertIn("Deleted Customer", act_cust)
        mock_client.delete.assert_awaited_once()

    def test_workspace_mcp_guardrails_and_auth_url(self):
        import workspace_tools

        # Never auto-send emails; calendar creates stay automated; calendar deletes require approval
        self.assertEqual(pre_tool_use_hook("gmail_send_message", {})["decision"], "BLOCK")
        self.assertEqual(
            pre_tool_use_hook("workspace_gmail_create_draft", {"to": "lokeshchanana@gmail.com", "subject": "Hi", "body": "Test"})["decision"],
            "ALLOW",
        )
        self.assertEqual(
            pre_tool_use_hook("workspace_calendar_create", {"summary": "Showing", "start_iso": "2026-12-01T10:00:00-08:00", "end_iso": "2026-12-01T11:00:00-08:00"})["decision"],
            "ALLOW",
        )
        self.assertEqual(
            pre_tool_use_hook("workspace_calendar_delete", {"event_id": "evt_1"})["decision"],
            "REQUIRE_APPROVAL",
        )
        status = workspace_tools.get_workspace_status()
        self.assertIn("gmail", status["mcp_endpoints"])
        self.assertIn("calendar", status["mcp_endpoints"])

    def test_ha_guardian_entity_cooldown(self):
        from ha_guardian import filter_cooldown_entities

        now = 1_700_000_000.0
        state = {"entity_last_refresh": {"light.off_1": now - 600, "light.off_2": now - 25000}}
        due = filter_cooldown_entities(["light.off_1", "light.off_2", "light.new"], state, now)
        self.assertEqual(due, ["light.off_2", "light.new"])


if __name__ == "__main__":
    unittest.main()
