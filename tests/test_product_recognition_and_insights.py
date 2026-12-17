"""Regression tests for natural-language product resolution and Product Insights UI."""

import json
import os
import shutil
import sqlite3
import tempfile
import unittest

from streamlit.testing.v1 import AppTest

from src import checkout
import src.agent as agent_mod
from src.catalog_lookup import resolve_product_match
import src.reviews_api as reviews_api
import src.setup_db as setup_db
import src.tools as tools
import src.ui.data as ui_data


class TestProductRecognitionAndInsights(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.mkdtemp()
        self.orig_paths = (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            setup_db.DB_PATH,
            ui_data.DB_PATH,
        )
        self.tmp_db = os.path.join(self.tmpdir, "recognition_test.db")
        setup_db.DB_PATH = self.tmp_db
        tools.DB_PATH = self.tmp_db
        reviews_api.DB_PATH = self.tmp_db
        agent_mod.DB_PATH = self.tmp_db
        ui_data.DB_PATH = self.tmp_db
        setup_db.create_database()
        self.app_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app.py"))

    def tearDown(self) -> None:
        (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            setup_db.DB_PATH,
            ui_data.DB_PATH,
        ) = self.orig_paths
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_exact_partial_case_insensitive_and_punctuation_resolution(self) -> None:
        # 1. Exact product name (in condiments, not oil!)
        r_exact = resolve_product_match("Crispy Roasted Garlic Chili Oil", db_path=self.tmp_db)
        self.assertEqual(r_exact["status"], "exact")
        self.assertEqual(r_exact["product"]["id"], 143)
        self.assertEqual(r_exact["product"]["price"], 359.0)

        # 2. Partial product name
        r_partial = resolve_product_match("garlic chili oil", db_path=self.tmp_db)
        self.assertEqual(r_partial["status"], "unique_match")
        self.assertEqual(r_partial["product"]["id"], 143)

        # 3. Case-insensitive + punctuation difference ("Sun-Dried Tomato & Basil Pesto")
        r_punct = resolve_product_match("sun dried tomato basil pesto", db_path=self.tmp_db)
        self.assertIn(r_punct["status"], {"exact", "unique_match"})
        self.assertEqual(r_punct["product"]["id"], 140)

        # 4. Product ID-based resolution
        r_id = resolve_product_match("product #143", db_path=self.tmp_db)
        self.assertEqual(r_id["status"], "exact")
        self.assertEqual(r_id["product"]["id"], 143)

    def test_add_to_cart_name_id_quantity_ambiguous_nonexistent_and_session_isolation(self) -> None:
        # Add by product_name with quantity=2 -> resolves #143, ₹359.00
        res_ok = json.loads(
            tools.add_to_cart.invoke(
                {"product_name": "roasted garlic chili oil", "quantity": 2, "session_id": "sess-rec-1"}
            )
        )
        self.assertTrue(res_ok["success"])
        self.assertEqual(res_ok["resolved_product"]["id"], 143)
        self.assertEqual(res_ok["resolved_product"]["unit_price"], 359.0)
        self.assertEqual(res_ok["total_amount"], 718.0)

        # Session isolation: sess-rec-2 cart must still be empty
        self.assertEqual(checkout.get_cart("sess-rec-2")["total_units"], 0)

        # Quantity validation (0 and >20 rejected)
        res_zero = json.loads(
            tools.add_to_cart.invoke({"product_id": 143, "quantity": 0, "session_id": "sess-rec-1"})
        )
        self.assertFalse(res_zero["success"])
        res_over = json.loads(
            tools.add_to_cart.invoke({"product_id": 143, "quantity": 21, "session_id": "sess-rec-1"})
        )
        self.assertFalse(res_over["success"])

        # Ambiguous product matching ("honey") -> must ask, not guess
        res_ambig = json.loads(
            tools.add_to_cart.invoke({"product_name": "honey", "quantity": 1, "session_id": "sess-rec-2"})
        )
        self.assertFalse(res_ambig["success"])
        self.assertTrue(res_ambig["ambiguous"])
        self.assertGreater(len(res_ambig["candidates"]), 1)

        # Nonexistent product -> not_found + relevant alternatives
        res_none = json.loads(
            tools.add_to_cart.invoke({"product_name": "truffle chili oil", "quantity": 1, "session_id": "sess-rec-2"})
        )
        self.assertFalse(res_none["success"])
        self.assertTrue(res_none["not_found"])
        self.assertTrue(len(res_none["alternatives"]) >= 1)

        # Existing checkout safeguards: add_to_cart did NOT create any order
        conn = sqlite3.connect(self.tmp_db)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)
        conn.close()

    def test_product_reviews_ui_shows_clean_header_footer_and_no_sample_badges(self) -> None:
        at = AppTest.from_file(self.app_path, default_timeout=20)
        at.run()
        # Check Verdant branding on landing view before switching to Catalog
        landing_text = "\n".join([c.value for c in at.caption] + [m.value for m in at.markdown])
        self.assertIn("Ask Verdant", landing_text)
        self.assertIn("Hi! I'm Verdant, your grocery shopping assistant.", landing_text)
        self.assertIn("Start a conversation with Verdant", landing_text)
        self.assertNotIn("Concierge", landing_text)
        self.assertEqual(at.button(key="nav_btn_Concierge").label, "Verdant")

        at.button(key="nav_btn_Catalog").click().run()
        self.assertFalse(at.exception)

        # Verify pagination Next -> Previous works cleanly
        at.button(key="cat_page_next").click().run()
        self.assertFalse(at.exception)
        at.button(key="cat_page_prev").click().run()
        self.assertFalse(at.exception)

        expander_labels = [e.label for e in at.expander]
        self.assertTrue(any(lbl.startswith("Product Reviews (") for lbl in expander_labels))
        self.assertFalse(any("Demo Ratings & Notes" in lbl for lbl in expander_labels))

        # Check unrated item (#12) shows empty-state prompt
        at.text_input(key="cat_search").set_value("Coriander Blossom Honey").run()
        self.assertTrue(
            any("no reviews yet. be the first to share your experience." in c.value.lower() for c in at.caption)
        )
        all_text = "\n".join([c.value for c in at.caption] + [m.value for m in at.markdown])
        self.assertIn("Verdant", all_text)
        self.assertIn("Your everyday grocery companion.", all_text)
        self.assertIn("This experience uses illustrative product and review data.", all_text)
        self.assertNotIn("Concierge", all_text)
        self.assertNotIn("Organic Grocery Concierge", all_text)
        self.assertNotIn("168 curated items", all_text)
        self.assertNotIn("Demo Store", all_text)
        self.assertNotIn("Sample Data", all_text)
        self.assertNotIn("Sample Reviewer", all_text)
        self.assertNotIn("Sample note:", all_text)
        self.assertNotIn("not verified buyer", all_text.lower())

    def test_live_groq_crispy_roasted_garlic_chili_oil_and_id_143(self) -> None:
        if not os.getenv("GROQ_API_KEY"):
            self.skipTest("GROQ_API_KEY not configured")

        ag = agent_mod.build_agent()

        try:
            # 1. Exact failing user query: "Crispy Roasted Garlic Chili Oil order it"
            reply1 = agent_mod.chat(
                ag,
                [{"role": "user", "content": "Crispy Roasted Garlic Chili Oil order it"}],
                session_id="live-rec-1",
            )
            self.assertIn("Crispy Roasted Garlic Chili Oil", reply1)
            self.assertIn("359", reply1)
            cart1 = checkout.get_cart("live-rec-1")
            self.assertEqual(len(cart1["items"]), 1)
            self.assertEqual(cart1["items"][0]["product_id"], 143)
            self.assertIsNotNone(checkout.get_latest_pending_preview("live-rec-1"))
            # Must NOT auto-confirm without explicit button click
            conn = sqlite3.connect(self.tmp_db)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)
            conn.close()

            # 2. Quantity + ID query: "Buy 2 of product 143."
            reply2 = agent_mod.chat(
                ag,
                [{"role": "user", "content": "Buy 2 of product 143."}],
                session_id="live-rec-2",
            )
            self.assertIn("Crispy Roasted Garlic Chili Oil", reply2)
            cart2 = checkout.get_cart("live-rec-2")
            self.assertEqual(cart2["items"][0]["product_id"], 143)
        except agent_mod.GroqRateLimitError as exc:
            self.skipTest(f"Live Groq rate limit active: {exc}")
        self.assertEqual(cart2["items"][0]["quantity"], 2)


if __name__ == "__main__":
    unittest.main()
