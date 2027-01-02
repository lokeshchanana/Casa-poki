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

    def test_full_16_agent_fanout_and_persistence(self) -> None:
        captured_prompts = {}

        async def fake_llm(**kwargs):
            agent_name = kwargs["agent_name"]
            captured_prompts[agent_name] = kwargs["messages"][0]["content"]
            if agent_name == "innovation_scout":
                payload = {
                    "vote": "Option B",
                    "scores": {"Option A": 4, "Option B": 8},
                    "key_insight": "Counter-thesis: Option A hides ongoing maintenance drag",
                    "caveat": "Run a 7-day A/B holdout before full rollout",
                    "hard_block": False,
                    "abstain": False,
                }
            elif agent_name in ("marketing", "content_producer"):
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

        self.assertEqual(len(result["votes"]), 16)
        self.assertEqual(result["winning_option"], "Option A")
        self.assertEqual(result["vote_tally"]["Option A"], 12)
        self.assertEqual(result["vote_tally"]["Option B"], 3)
        self.assertEqual(result["vote_tally"]["ABSTAIN"], 1)
        self.assertFalse(result["hard_blocked"])
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["minority_dissent"]), 3)
        self.assertIn("DEVIL'S ADVOCATE", captured_prompts["innovation_scout"])
        self.assertIsNotNone(result["devils_advocate"])
        self.assertEqual(result["devils_advocate"]["agent_id"], "innovation_scout")
        self.assertFalse(result["groupthink_warning"])
        self.assertEqual(result["tokens_used"], 15 * 25 + 12)

        # SQLite round-trip check
        sessions = state_store.list_quorum_sessions(limit=5)
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["quorum_id"], result["quorum_id"])

        loaded = state_store.get_quorum_session(result["quorum_id"])
        self.assertIsNotNone(loaded)
        self.assertEqual(len(loaded["votes"]), 16)
        self.assertEqual(loaded["winning_option"], "Option A")

    def test_groupthink_warning_triggers_on_uniform_convergence(self) -> None:
        async def uniform_llm(**kwargs):
            agent_name = kwargs["agent_name"]
            if agent_name == "innovation_scout":
                payload = {
                    "vote": "Option B",
                    "scores": {"Option A": 4, "Option B": 7},
                    "key_insight": "Everyone is rubber-stamping Option A without testing cost",
                    "caveat": "Run small canary first",
                    "hard_block": False,
                    "abstain": False,
                }
            else:
                payload = {
                    "vote": "Option A",
                    "scores": {"Option A": 9, "Option B": 3},
                    "key_insight": "Looks great",
                    "caveat": "None",
                    "hard_block": False,
                    "abstain": False,
                }
            return {"content": json.dumps(payload), "metrics": {"total_tokens": 15}}

        with (
            patch.object(quorum, "call_llm_chat", side_effect=uniform_llm),
            patch.object(quorum.vector_memory, "query_memories", return_value=[]),
        ):
            result = asyncio.run(
                quorum.run_quorum(
                    decision="Rubber-stamp check",
                    options=["Option A", "Option B"],
                )
            )
        self.assertTrue(result["groupthink_warning"])
        self.assertEqual(result["winner_score_std_dev"], 0.0)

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
