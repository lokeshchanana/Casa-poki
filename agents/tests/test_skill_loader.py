import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import skill_loader
import subagent_runtime


class TestSkillLoader(unittest.TestCase):
    def setUp(self):
        skill_loader.clear_skill_cache()

    def tearDown(self):
        skill_loader.clear_skill_cache()

    def test_strip_yaml_frontmatter(self):
        raw = "---\nname: test-skill\ndescription: sample\n---\n\n# Rule 1\nAlways verify."
        self.assertEqual(skill_loader.strip_yaml_frontmatter(raw), "# Rule 1\nAlways verify.")

        no_fm = "# Direct Heading\nBody text."
        self.assertEqual(skill_loader.strip_yaml_frontmatter(no_fm), no_fm)

    def test_all_mapped_repo_skills_exist_and_load(self):
        resolved_dir = skill_loader.resolve_skills_dir()
        self.assertTrue(resolved_dir.is_dir(), f"Resolved skills dir does not exist: {resolved_dir}")
        for agent_id, expected_skills in skill_loader.SPECIALIST_SKILL_MAP.items():
            md, loaded = skill_loader.load_specialist_skills(agent_id)
            self.assertEqual(loaded, expected_skills, f"Missing skill(s) for specialist '{agent_id}'")
            self.assertTrue(len(md) > 100, f"Loaded contract too short for '{agent_id}'")
            self.assertNotIn("\n---\n", md[:60], f"Frontmatter not stripped for '{agent_id}'")

    def test_hot_reload_on_mtime_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = Path(tmp) / "casa-poki-ops"
            skill_dir.mkdir(parents=True)
            skill_file = skill_dir / "SKILL.md"
            skill_file.write_text("---\nname: casa-poki-ops\n---\nVersion 1 rule.", encoding="utf-8")

            md1, loaded1 = skill_loader.load_specialist_skills("it", skills_dir=tmp)
            self.assertEqual(loaded1, ["casa-poki-ops"])
            self.assertIn("Version 1 rule.", md1)

            # Update file and bump mtime explicitly to avoid filesystem timestamp granularity issues
            skill_file.write_text("---\nname: casa-poki-ops\n---\nVersion 2 updated rule.", encoding="utf-8")
            st = skill_file.stat()
            os.utime(skill_file, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))

            md2, loaded2 = skill_loader.load_specialist_skills("it", skills_dir=tmp)
            self.assertEqual(loaded2, ["casa-poki-ops"])
            self.assertIn("Version 2 updated rule.", md2)
            self.assertNotIn("Version 1 rule.", md2)

    def test_budget_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = Path(tmp) / "casa-poki-ops"
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text("A" * 5000, encoding="utf-8")

            md, loaded = skill_loader.load_specialist_skills("it", skills_dir=tmp, max_chars=400)
            self.assertEqual(loaded, ["casa-poki-ops"])
            self.assertLessEqual(len(md), 400)
            self.assertIn("[Skill contract truncated to preserve token budget]", md)

    def test_missing_or_unmapped_specialist_fails_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            md_missing, loaded_missing = skill_loader.load_specialist_skills("it", skills_dir=tmp)
            self.assertEqual(md_missing, "")
            self.assertEqual(loaded_missing, [])

        md_unmapped, loaded_unmapped = skill_loader.load_specialist_skills("unmapped_agent")
        self.assertEqual(md_unmapped, "")
        self.assertEqual(loaded_unmapped, [])

    def test_run_specialist_subagent_injects_live_skill_contracts(self):
        captured = {}

        async def fake_call_llm_chat(**kwargs):
            captured["messages"] = kwargs["messages"]
            return {"content": "Verified financial check.", "tool_calls": [], "metrics": {"total_tokens": 42}}

        personas = {
            "manager": {
                "name": "Marcus Vance",
                "role": "General Manager",
                "system_prompt": "You are Marcus Vance.",
            },
            "finance": {
                "name": "Fiona Banks",
                "role": "Financial Controller",
                "system_prompt": "You are Fiona Banks.",
            },
        }

        with patch.object(subagent_runtime, "call_llm_chat", side_effect=fake_call_llm_chat), \
             patch.object(subagent_runtime, "get_lessons", return_value=[]), \
             patch.object(subagent_runtime.vector_memory, "query_memories", return_value=[]), \
             patch.object(subagent_runtime.vector_memory, "store_memory", return_value=None):
            result = asyncio.run(
                subagent_runtime.run_specialist_subagent(
                    task_id="test_task",
                    session_id="test_sess",
                    target_agent="finance",
                    task_desc="Check status of compliance rules",
                    context_data="No external calls",
                    personas=personas,
                )
            )

        self.assertTrue(result["ok"])
        self.assertEqual(result["loaded_skills"], ["fiona-financial-controller", "all-agent-quorum"])
        sys_prompt = captured["messages"][0]["content"]
        self.assertIn("Active Skill Contracts (Live):", sys_prompt)
        self.assertIn("### Skill Contract: `fiona-financial-controller`", sys_prompt)


if __name__ == "__main__":
    unittest.main()
