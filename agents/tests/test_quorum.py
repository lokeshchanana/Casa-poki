import asyncio
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

AGENTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AGENTS_DIR not in sys.path:
    sys.path.insert(0, AGENTS_DIR)

import quorum
import state_store


class TestQuorumEngine(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_db_path = state_store.DB_PATH
        state_store.DB_PATH = os.path.join(self._tmpdir.name, "test_agent_system.db")
        state_store.init_store()

    def tearDown(self) -> None:
        state_store.DB_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def test_full_15_agent_fanout_and_persistence(self) -> None:
        async def fake_llm(**kwargs):
            agent_name = kwargs["agent_name"]
            if agent_name in ("marketing", "content_producer"):
                payload = {
                    "vote": "Option B",
                    "scores": {"Option A": 5, "Option B": 9},
                    "key_insight": f"{agent_name} prefers Option B",
                    "caveat": "Watch brand consistency",
                    "hard_block": False,
                    "abstain": False,
                }
            elif agent_name == "cma":
                # Test unparseable JSON fallback
                return {"content": "Not valid JSON at all", "metrics": {"total_tokens": 12}}
            else:
                payload = {
                    "vote": "Option A",
                    "scores": {"Option A": 8, "Option B": 6},
                    "key_insight": f"{agent_name} prefers Option A",
                    "caveat": "Verify rollout checklist",
                    "hard_block": False,
                    "abstain": False,
                }
            return {"content": json.dumps(payload), "metrics": {"total_tokens": 25}}

        with (
            patch.object(quorum, "call_llm_chat", side_effect=fake_llm),
            patch.object(quorum.vector_memory, "query_memories", return_value=[]),
        ):
            result = asyncio.run(
                quorum.run_quorum(
                    decision="Choose launch architecture",
                    options=["Option A", "Option B"],
                    context_data="Zero-spend constraint applies.",
                )
            )

        self.assertEqual(len(result["votes"]), 15)
        self.assertEqual(result["winning_option"], "Option A")
        self.assertEqual(result["vote_tally"]["Option A"], 12)
        self.assertEqual(result["vote_tally"]["Option B"], 2)
        self.assertEqual(result["vote_tally"]["ABSTAIN"], 1)
        self.assertFalse(result["hard_blocked"])
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["minority_dissent"]), 2)
        self.assertAlmostEqual(result["avg_scores"]["Option A"], round((12 * 8 + 2 * 5) / 14, 2))
        self.assertEqual(result["tokens_used"], 14 * 25 + 12)

        # SQLite round-trip check
        sessions = state_store.list_quorum_sessions(limit=5)
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["quorum_id"], result["quorum_id"])

        loaded = state_store.get_quorum_session(result["quorum_id"])
        self.assertIsNotNone(loaded)
        self.assertEqual(len(loaded["votes"]), 15)
        self.assertEqual(loaded["winning_option"], "Option A")

    def test_hard_block_authority_only_auditors(self) -> None:
        async def fake_llm(**kwargs):
            agent_name = kwargs["agent_name"]
            payload = {
                "vote": "Option A",
                "scores": {"Option A": 7, "Option B": 4},
                "key_insight": "Test vote",
                "caveat": "Paid API risk detected" if agent_name in ("it", "tax_auditor") else "",
                "hard_block": agent_name in ("it", "tax_auditor"),
                "abstain": False,
            }
            return {"content": f"```json\n{json.dumps(payload)}\n```", "metrics": {"total_tokens": 10}}

        with (
            patch.object(quorum, "call_llm_chat", side_effect=fake_llm),
            patch.object(quorum.vector_memory, "query_memories", return_value=[]),
        ):
            result = asyncio.run(
                quorum.run_quorum(
                    decision="Enable paid API tier",
                    options=["Option A", "Option B"],
                    agent_ids=["it", "tax_auditor", "marketing"],
                )
            )

        self.assertTrue(result["hard_blocked"])
        self.assertEqual(result["status"], "hard_blocked")
        # Only tax_auditor (not it) may hard block
        self.assertEqual(len(result["hard_block_reasons"]), 1)
        self.assertIn("Victor Sterling", result["hard_block_reasons"][0])

    def test_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            asyncio.run(quorum.run_quorum(decision="", options=["A", "B"]))
        with self.assertRaises(ValueError):
            asyncio.run(quorum.run_quorum(decision="Pick one", options=["Only one"]))


if __name__ == "__main__":
    unittest.main()
