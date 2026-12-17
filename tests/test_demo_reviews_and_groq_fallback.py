import os
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import src.agent as agent_mod
import src.checkout as checkout
import src.comparison as comparison
import src.reviews_api as reviews_api
import src.setup_db as setup_db
import src.tool_logging as tool_logging
import src.tools as tools
import src.ui.data as ui_data


class _FakeDailyRateLimitError(Exception):
    status_code = 429

    def __init__(self) -> None:
        super().__init__(
            "Error code: 429 - {'error': {'message': 'Rate limit reached for model openai/gpt-oss-120b "
            "in organization org_SECRETORG123 on tokens per day (TPD): Limit 200000, Used 199500', "
            "'type': 'tokens', 'code': 'rate_limit_exceeded'}}"
        )


class _FakeTempRateLimitError(Exception):
    status_code = 429

    def __init__(self, retry_after: str = "0.01") -> None:
        super().__init__("429 rate_limit_exceeded: Please try again in 0.01s.")
        self.response = type("Resp", (), {"headers": {"retry-after": retry_after}})()


class _DummyAIMessage:
    def __init__(self, content: str) -> None:
        self.content = content


class TestDemoReviewsAndGroqFallback(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.mkdtemp()
        self.tmp_db = os.path.join(self.tmpdir, "demo_rl_test.db")
        self.orig_paths = (
            setup_db.DB_PATH,
            reviews_api.DB_PATH,
            tools.DB_PATH,
            agent_mod.DB_PATH,
            ui_data.DB_PATH,
            comparison.DB_PATH,
        )
        setup_db.DB_PATH = self.tmp_db
        reviews_api.DB_PATH = self.tmp_db
        tools.DB_PATH = self.tmp_db
        agent_mod.DB_PATH = self.tmp_db
        ui_data.DB_PATH = self.tmp_db
        comparison.DB_PATH = self.tmp_db
        setup_db.create_database()
        self.old_demo = os.environ.get("VERDANT_DEMO_MODE")

    def tearDown(self) -> None:
        if self.old_demo is None:
            os.environ.pop("VERDANT_DEMO_MODE", None)
        else:
            os.environ["VERDANT_DEMO_MODE"] = self.old_demo
        (
            setup_db.DB_PATH,
            reviews_api.DB_PATH,
            tools.DB_PATH,
            agent_mod.DB_PATH,
            ui_data.DB_PATH,
            comparison.DB_PATH,
        ) = self.orig_paths
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_demo_and_production_modes_plus_idempotency_and_no_fake_verified(self) -> None:
        # Idempotent re-seeding never duplicates sample reviews
        setup_db.create_database()
        conn = sqlite3.connect(self.tmp_db)
        sample_count = conn.execute("SELECT COUNT(*) FROM reviews WHERE is_sample = 1").fetchone()[0]
        fake_verified = conn.execute(
            "SELECT COUNT(*) FROM reviews WHERE is_sample = 1 AND is_verified_purchase = 1"
        ).fetchone()[0]
        conn.close()
        self.assertEqual(sample_count, 224)
        self.assertEqual(fake_verified, 0)

        # Demo mode includes sample + genuine reviews
        os.environ["VERDANT_DEMO_MODE"] = "true"
        self.assertTrue(reviews_api.is_demo_mode())
        self.assertEqual(reviews_api.get_product_rating(1)["review_count"], 4)
        self.assertEqual(reviews_api.get_product_rating(12)["review_count"], 0)

        # Production mode excludes sample reviews, keeps genuine reviews
        reviews_api.submit_review("sess-prod", 1, 5, "Clean raw honey for daily tea.", "Ananya")
        os.environ["VERDANT_DEMO_MODE"] = "false"
        self.assertFalse(reviews_api.is_demo_mode())
        prod_r1 = reviews_api.get_product_rating(1)
        self.assertEqual(prod_r1["review_count"], 1)
        self.assertEqual(prod_r1["average_rating"], 5.0)
        self.assertEqual(len(ui_data.get_reviews_for_products([1])[1]), 1)

    def test_groq_daily_limit_raises_sanitized_error_without_infinite_retries(self) -> None:
        calls = {"count": 0}

        class _FakeAgent:
            def invoke(self, payload):
                calls["count"] += 1
                raise _FakeDailyRateLimitError()

        with self.assertRaises(agent_mod.GroqRateLimitError) as ctx:
            agent_mod.chat(
                _FakeAgent(),
                [{"role": "user", "content": "Suggest organic honey"}],
                session_id="sess-rl-1",
            )
        # Daily TPD limit must NOT retry
        self.assertEqual(calls["count"], 1)
        self.assertTrue(ctx.exception.is_daily_limit)
        msg = str(ctx.exception)
        self.assertEqual(msg, agent_mod.RATE_LIMIT_USER_MESSAGE)
        self.assertNotIn("org_SECRETORG123", msg)
        self.assertNotIn("rate_limit_exceeded", msg)

    def test_groq_temp_rate_limit_uses_retry_after_once(self) -> None:
        calls = {"count": 0}

        class _FlakyAgent:
            def invoke(self, payload):
                calls["count"] += 1
                if calls["count"] == 1:
                    raise _FakeTempRateLimitError("0.01")
                return {"messages": [_DummyAIMessage("Found Himalayan Raw Forest Honey at ₹349.")]}

        with patch("src.agent.time.sleep") as mock_sleep:
            reply = agent_mod.chat(
                _FlakyAgent(),
                [{"role": "user", "content": "Show me raw honey"}],
                session_id="sess-rl-2",
            )
        self.assertEqual(calls["count"], 2)
        mock_sleep.assert_called_once()
        self.assertIn("₹349", reply)

    def test_history_is_trimmed_to_max_messages(self) -> None:
        captured_len = {"n": 0}

        class _CaptureAgent:
            def invoke(self, payload):
                captured_len["n"] = len(payload["messages"])
                return {"messages": [_DummyAIMessage("Here are our pantry items.")]}

        long_history = [{"role": "user", "content": f"msg {i}"} for i in range(16)]
        agent_mod.chat(_CaptureAgent(), long_history, session_id="sess-trim")
        self.assertEqual(captured_len["n"], agent_mod.MAX_HISTORY_MESSAGES)

    def test_deterministic_product_comparison_fallback_when_groq_rate_limited(self) -> None:
        query = (
            "Tell me more about Spiced Chickpea Puffs (ID #92) "
            "and how it compares to similar items in the pantry."
        )

        class _Always429Agent:
            def invoke(self, payload):
                raise _FakeDailyRateLimitError()

        reply = agent_mod.chat(
            _Always429Agent(),
            [{"role": "user", "content": query}],
            session_id="sess-comp-1",
        )
        self.assertIn("Spiced Chickpea Puffs", reply)
        self.assertIn("#92", reply)
        self.assertIn("snacks", reply)
        self.assertIn("₹", reply)
        self.assertIn("Similar items in `snacks`", reply)
        self.assertNotIn("org_SECRETORG123", reply)

    def test_invalid_demo_mode_raises_and_unrelated_429_not_misclassified(self) -> None:
        os.environ["VERDANT_DEMO_MODE"] = "invalid_typo"
        with self.assertRaises(ValueError):
            reviews_api.is_demo_mode()
        os.environ["VERDANT_DEMO_MODE"] = "true"

        class _UnrelatedErrorAgent:
            def invoke(self, payload):
                raise ValueError("Lookup failed for SKU 4290")

        with self.assertRaises(ValueError):
            agent_mod.chat(
                _UnrelatedErrorAgent(),
                [{"role": "user", "content": "Hello"}],
                session_id="sess-err-1",
            )

    def test_comparison_edge_cases_nonexistent_unrated_and_null_category(self) -> None:
        self.assertIsNone(comparison.build_product_comparison(99999))
        self.assertIsNone(comparison.build_product_comparison(-5))

        comp_unrated = comparison.build_product_comparison(12)
        self.assertIsNotNone(comp_unrated)
        md_unrated = comparison.format_comparison_markdown(comp_unrated)
        self.assertIn("No reviews yet", md_unrated)

        conn = sqlite3.connect(self.tmp_db)
        conn.execute(
            "INSERT INTO products (id, name, category, price, description, is_organic, stock_quantity) "
            "VALUES (999, 'Mystery Grain', NULL, 250.0, '', 0, 5)"
        )
        conn.commit()
        conn.close()

        comp_null = comparison.build_product_comparison(999)
        self.assertIsNotNone(comp_null)
        self.assertEqual(comp_null["product"]["category"], "Uncategorized")
        self.assertEqual(comp_null["similar"], [])
        md_null = comparison.format_comparison_markdown(comp_null)
        self.assertIn("No similar items found in this category", md_null)

    def test_deterministic_indian_reviewer_names_and_genuine_preservation(self) -> None:
        from src.catalog_seed import _DEMO_REVIEWER_NAMES

        self.assertGreaterEqual(len(_DEMO_REVIEWER_NAMES), 50)
        self.assertLessEqual(len(_DEMO_REVIEWER_NAMES), 70)

        # Submit a genuine review with its own real reviewer name before re-running seed
        gen = reviews_api.submit_review(
            "sess-gen-1", 1, 5, "Great raw honey for daily breakfast.", "Kavya Chaplot"
        )
        self.assertTrue(gen["success"])

        conn = sqlite3.connect(self.tmp_db)
        before_rows = conn.execute(
            "SELECT id, product_id, reviewer_name, rating, is_verified_purchase "
            "FROM reviews WHERE is_sample = 1 ORDER BY id"
        ).fetchall()
        conn.close()

        # Re-run database initialization: demo names must stay identical and genuine review intact
        setup_db.create_database()
        conn = sqlite3.connect(self.tmp_db)
        after_rows = conn.execute(
            "SELECT id, product_id, reviewer_name, rating, is_verified_purchase "
            "FROM reviews WHERE is_sample = 1 ORDER BY id"
        ).fetchall()
        genuine_row = conn.execute(
            "SELECT reviewer_name, is_sample FROM reviews WHERE session_id = ?",
            ("sess-gen-1",),
        ).fetchone()
        conn.close()

        self.assertEqual(len(after_rows), 224)
        self.assertEqual(before_rows, after_rows)
        self.assertTrue(all(r[2] != "Demo shopper" for r in after_rows))
        self.assertTrue(all(r[4] == 0 for r in after_rows))
        self.assertEqual(genuine_row, ("Kavya Chaplot", 0))

        # Every multi-review product has distinct reviewer names across its demo reviews
        by_prod: dict[int, list[str]] = {}
        for _, pid, name, _, _ in after_rows:
            by_prod.setdefault(pid, []).append(name)
        for pid, names in by_prod.items():
            self.assertEqual(
                len(names),
                len(set(names)),
                f"Duplicate demo reviewer name on product #{pid}: {names}",
            )


if __name__ == "__main__":
    unittest.main()
