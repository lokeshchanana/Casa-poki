import os
import sqlite3
import sys
import tempfile
import unittest

AGENTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AGENTS_DIR not in sys.path:
    sys.path.insert(0, AGENTS_DIR)

import dream_loop
import state_store
import vector_memory


class TestDreamLoopTightening(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_db_path = state_store.DB_PATH
        self._orig_dream_db_path = dream_loop.DB_PATH
        self._orig_vec_db_path = vector_memory.VECTOR_DB_PATH

        new_sys_db = os.path.join(self._tmpdir.name, "agent_system.db")
        new_vec_db = os.path.join(self._tmpdir.name, "agent_memory.db")
        state_store.DB_PATH = new_sys_db
        dream_loop.DB_PATH = new_sys_db
        vector_memory.VECTOR_DB_PATH = new_vec_db

        state_store.init_store()
        # Create minimal social_feedback_memory table required by compaction
        conn = sqlite3.connect(new_sys_db)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS social_feedback_memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id TEXT,
                feedback_type TEXT,
                reason_tag TEXT,
                lesson TEXT
            )
            """
        )
        conn.commit()
        conn.close()
        vector_memory.init_vector_memory_db()

    def tearDown(self) -> None:
        state_store.DB_PATH = self._orig_db_path
        dream_loop.DB_PATH = self._orig_dream_db_path
        vector_memory.VECTOR_DB_PATH = self._orig_vec_db_path
        self._tmpdir.cleanup()

    def test_near_duplicate_detection(self) -> None:
        a = "IMPROVE: Establish a cross-agent feedback loop to monitor stalled remediations"
        b = "IMPROVE: Add a cross-agent feedback loop to monitor stalled remediations quickly"
        c = "IMPROVE: Verify MLS listing attribution before generating Instagram carousels"
        self.assertTrue(dream_loop._is_near_duplicate(a, b))
        self.assertFalse(dream_loop._is_near_duplicate(a, c))

    def test_compaction_caps_dream_loop_and_preserves_permanent_rules(self) -> None:
        conn = sqlite3.connect(state_store.DB_PATH)
        conn.execute(
            "INSERT INTO agent_lessons (agent_name, rule, source, created_at) VALUES (?, ?, ?, datetime('now'))",
            ("homeassistant", "PERMANENT: Never disable smoke alarm notifications", "owner_directive"),
        )
        distinct_topics = [
            "IMPROVE: Escalate offline Zigbee kitchen leak detectors immediately via push alert",
            "IMPROVE: Rotate PostgreSQL backup checksum verification logs on Sundays",
            "IMPROVE: Verify MLS listing attribution link before scheduling Instagram carousels",
            "IMPROVE: Cross-check Bigcapital vendor receipts against IRS Schedule C categories",
            "IMPROVE: Cache Google Search Console CTR queries to avoid redundant API calls",
            "IMPROVE: Flag stalled SMTP relay queues when bounce rate exceeds threshold",
            "IMPROVE: Compact stale Open House SMS intake drafts older than fourteen days",
            "IMPROVE: Validate Google Business Profile photo resolution before Drive staging",
        ]
        for rule in distinct_topics:
            conn.execute(
                "INSERT INTO agent_lessons (agent_name, rule, source, created_at) VALUES (?, ?, ?, datetime('now'))",
                ("homeassistant", rule, "dream_loop"),
            )
        # Add a near-duplicate of the latest lesson
        conn.execute(
            "INSERT INTO agent_lessons (agent_name, rule, source, created_at) VALUES (?, ?, ?, datetime('now'))",
            ("homeassistant", "IMPROVE: Validate Google Business Profile photo resolution prior to Drive staging", "dream_loop"),
        )
        conn.commit()
        conn.close()

        stats = dream_loop._deduplicate_feedback_and_compact_vectors()
        self.assertEqual(stats["pruned_lessons"], 3)

        conn = sqlite3.connect(state_store.DB_PATH)
        perm = conn.execute("SELECT COUNT(*) FROM agent_lessons WHERE source='owner_directive'").fetchone()[0]
        dream_cnt = conn.execute("SELECT COUNT(*) FROM agent_lessons WHERE source='dream_loop'").fetchone()[0]
        conn.close()
        self.assertEqual(perm, 1)
        self.assertEqual(dream_cnt, dream_loop.MAX_DREAM_LESSONS_PER_AGENT)

    def test_get_lessons_scoped_and_prioritizes_permanent(self) -> None:
        conn = sqlite3.connect(state_store.DB_PATH)
        conn.execute(
            "INSERT INTO agent_lessons (agent_name, rule, source, created_at) VALUES (?, ?, ?, datetime('now'))",
            ("intake", "PERMANENT: Use verified phone only", "owner_directive"),
        )
        conn.execute(
            "INSERT INTO agent_lessons (agent_name, rule, source, created_at) VALUES (?, ?, ?, datetime('now'))",
            ("global", "GLOBAL: Never expose secrets", "user_instruction"),
        )
        # Flood another agent with 60 dream_loop lessons
        for i in range(60):
            conn.execute(
                "INSERT INTO agent_lessons (agent_name, rule, source, created_at) VALUES (?, ?, ?, datetime('now'))",
                ("homeassistant", f"IMPROVE: Flood rule {i}", "dream_loop"),
            )
        conn.commit()
        conn.close()

        intake_lessons = state_store.get_lessons(agent_name="intake")
        rules = [r["rule"] for r in intake_lessons]
        self.assertIn("PERMANENT: Use verified phone only", rules)
        self.assertIn("GLOBAL: Never expose secrets", rules)
        self.assertEqual(len(intake_lessons), 2)

    def test_post_run_invariants_detect_cap_breach_and_permanent_drop(self) -> None:
        conn = sqlite3.connect(state_store.DB_PATH)
        for i in range(dream_loop.MAX_DREAM_LESSONS_PER_AGENT + 2):
            conn.execute(
                "INSERT INTO agent_lessons (agent_name, rule, source, created_at) VALUES (?, ?, ?, datetime('now'))",
                ("it", f"IMPROVE: Uncapped rule {i} topic {i}", "dream_loop"),
            )
        conn.commit()
        conn.close()

        violations = dream_loop._check_post_run_invariants(
            perm_lessons_before=dream_loop._count_permanent_lessons() + 1
        )
        self.assertTrue(any("permanent_lessons_dropped" in v for v in violations))
        self.assertTrue(any("lesson_cap_exceeded:it=" in v for v in violations))


if __name__ == "__main__":
    unittest.main()
