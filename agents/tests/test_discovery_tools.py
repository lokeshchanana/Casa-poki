import asyncio
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

AGENTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AGENTS_DIR not in sys.path:
    sys.path.insert(0, AGENTS_DIR)

import discovery_tools
import quorum
import state_store


class TestDiscoveryTools(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_db_path = state_store.DB_PATH
        state_store.DB_PATH = os.path.join(self._tmpdir.name, "test_discovery.db")
        state_store.init_store()

    def tearDown(self) -> None:
        state_store.DB_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def test_ssrf_blocks_private_urls(self) -> None:
        res_web = asyncio.run(discovery_tools.inspect_website_visuals("http://127.0.0.1:8088", run_vision=False))
        self.assertFalse(res_web["ok"])
        self.assertIn("Blocked", res_web["error"])

        res_reel = asyncio.run(discovery_tools.inspect_reel_visuals(url="http://192.168.1.240/video.mp4", run_vision=False))
        self.assertFalse(res_reel["ok"])
        self.assertIn("Blocked", res_reel["error"])

    def test_contact_sheet_builder_creates_grid_png(self) -> None:
        frames = []
        for idx in range(6):
            p = os.path.join(self._tmpdir.name, f"f_{idx}.png")
            Image.new("RGB", (360, 640), (idx * 35, 80, 140)).save(p)
            frames.append(p)
        out = os.path.join(self._tmpdir.name, "sheet.png")
        discovery_tools._build_contact_sheet(frames, [f"t={i}.0s" for i in range(6)], out)
        self.assertTrue(os.path.exists(out))
        with Image.open(out) as im:
            self.assertEqual(im.size, (3 * 360, 2 * 640))

    def test_submit_discovery_runs_16_agent_quorum_and_persists(self) -> None:
        async def fake_llm(**kwargs):
            agent_name = kwargs["agent_name"]
            if agent_name == "innovation_scout":
                payload = {
                    "vote": "Do not implement",
                    "scores": {"Implement in full": 3, "Implement partially": 6, "Do not implement": 8},
                    "key_insight": "Counter-thesis: interactive widget could bloat JS bundle",
                    "caveat": "Benchmark LCP before shipping",
                    "hard_block": False,
                    "abstain": False,
                }
            else:
                payload = {
                    "vote": "Implement partially",
                    "scores": {"Implement in full": 5, "Implement partially": 8, "Do not implement": 3},
                    "key_insight": "Light version fits brand",
                    "caveat": "Stage on dev first",
                    "hard_block": False,
                    "abstain": False,
                }
            return {"content": json.dumps(payload), "metrics": {"total_tokens": 20}}

        with (
            patch.object(quorum, "call_llm_chat", side_effect=fake_llm),
            patch.object(quorum.vector_memory, "query_memories", return_value=[]),
        ):
            res = asyncio.run(
                discovery_tools.submit_discovery_for_quorum(
                    title="Interactive Commute Time Badge on City Pages",
                    target_team="seo",
                    category="website_feature",
                    proposal="Add a lightweight static transit/commute card on city pages.",
                    source_url="https://example.org/ux-pattern",
                    visual_summary="Clean 3-pill strip under hero H1.",
                )
            )

        self.assertTrue(res["ok"])
        self.assertEqual(res["idea"]["decision"], "implement_partial")
        self.assertEqual(len(res["quorum"]["votes"]), 16)
        self.assertEqual(res["quorum"]["winning_option"], "Implement partially")
        self.assertEqual(res["quorum"]["devils_advocate"]["agent_id"], "innovation_scout")

        listed = state_store.list_discovery_ideas(target_team="seo", limit=10)
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["title"], "Interactive Commute Time Badge on City Pages")
        self.assertEqual(listed[0]["decision"], "implement_partial")


if __name__ == "__main__":
    unittest.main()
