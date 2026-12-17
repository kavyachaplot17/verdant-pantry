"""Streamlit AppTest regression tests for Cart Preview, Preview Sync, and Navigation."""

import os
import shutil
import sqlite3
import tempfile
import unittest

from streamlit.testing.v1 import AppTest

from src import checkout
import src.agent as agent_mod
import src.reviews_api as reviews_api
import src.setup_db as setup_db
import src.tools as tools
import src.ui.data as ui_data


class TestUiNavigationAndPreview(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.mkdtemp()
        self.orig_paths = (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            setup_db.DB_PATH,
            ui_data.DB_PATH,
        )
        self.tmp_db = os.path.join(self.tmpdir, "ui_nav_test.db")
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

    def test_empty_cart_preview_button_shows_validation_message(self) -> None:
        at = AppTest.from_file(self.app_path, default_timeout=20)
        at.run()
        self.assertFalse(at.exception)

        at.button(key="preview_order_btn").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("cart is empty" in err.value.lower() for err in at.error))

    def test_manual_preview_and_ai_preview_sync_and_single_confirm(self) -> None:
        at = AppTest.from_file(self.app_path, default_timeout=20)
        at.run()
        sid = at.session_state["session_id"]

        # Add multiple products without using AI chat
        checkout.add_to_cart(sid, 1, 2)  # 2 x 349 = 698
        checkout.add_to_cart(sid, 2, 1)  # 1 x 479 = 479 -> total 1177
        at.run()

        # Click manual Cart Preview Order
        at.button(key="preview_order_btn").click().run()
        self.assertFalse(at.exception)
        manual_prev = checkout.get_latest_pending_preview(sid)
        self.assertIsNotNone(manual_prev)
        self.assertEqual(manual_prev["total_amount"], 1177.0)
        self.assertTrue(any("₹1,177.00" in m.value for m in at.markdown))

        # Now add another item and trigger AI preview_order tool -> supersedes manual preview
        checkout.add_to_cart(sid, 3, 1)  # +295 -> total 1472
        tools.preview_order.invoke({"session_id": sid})
        at.run()
        ai_prev = checkout.get_latest_pending_preview(sid)
        self.assertIsNotNone(ai_prev)
        self.assertNotEqual(ai_prev["preview_id"], manual_prev["preview_id"])
        self.assertEqual(ai_prev["total_amount"], 1472.0)
        self.assertTrue(any("₹1,472.00" in m.value for m in at.markdown))

        # Confirm active preview -> creates exactly ONE order
        confirm_btn = next(
            b for b in at.button if (b.key or "").startswith("confirm_purchase_btn_")
        )
        confirm_btn.click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("confirmed" in s.value.lower() for s in at.success))

        conn = sqlite3.connect(self.tmp_db)
        orders = conn.execute("SELECT id, total_amount FROM orders").fetchall()
        conn.close()
        self.assertEqual(orders, [(1, 1472.0)])

    def test_cancel_preview_preserves_cart_and_long_names_render_without_clipping(self) -> None:
        at = AppTest.from_file(self.app_path, default_timeout=45)
        at.run()
        sid = at.session_state["session_id"]

        # Add a product with a long name (#109: Organic Lakadong Turmeric Powder)
        checkout.add_to_cart(sid, 109, 2)
        at.run()

        # 1. Create preview via manual Preview Order button
        at.button(key="preview_order_btn").click().run()
        self.assertFalse(at.exception)
        prev1 = checkout.get_latest_pending_preview(sid)
        self.assertIsNotNone(prev1)

        # Verify full product name, Product ID below, qty, unit price, subtotal, total
        preview_markup = " ".join(m.value for m in at.markdown if "vp-preview-item" in m.value)
        self.assertIn("Organic Lakadong Turmeric Powder", preview_markup)
        self.assertIn("Product #109", preview_markup)
        self.assertIn("Qty: 2", preview_markup)
        self.assertIn("₹179.00", preview_markup)
        self.assertIn("₹358.00", preview_markup)

        # 2. Cancel preview -> disappears, cart unchanged, confirmation message shown, no order/stock deduction
        cancel_btn = next(
            b for b in at.button if (b.key or "").startswith("cancel_preview_btn_")
        )
        cancel_btn.click().run()
        self.assertFalse(at.exception)
        self.assertIsNone(checkout.get_latest_pending_preview(sid))
        self.assertFalse(any((b.key or "").startswith("confirm_purchase_btn_") for b in at.button))
        self.assertFalse(any((b.key or "").startswith("cancel_preview_btn_") for b in at.button))
        self.assertTrue(any((b.key or "") == "preview_order_btn" for b in at.button))
        self.assertTrue(any((b.key or "") == "clear_cart_btn" for b in at.button))
        self.assertTrue(any("cancelled" in info.value.lower() for info in at.info))
        self.assertEqual(checkout.get_cart(sid)["total_units"], 2)

        # 3. Rerun does NOT restore cancelled preview
        at.run()
        self.assertIsNone(checkout.get_latest_pending_preview(sid))
        self.assertFalse(any((b.key or "").startswith("confirm_purchase_btn_") for b in at.button))

        # 4. Create another preview through AI (or fallback if Groq is rate-limited) and confirm it works
        if os.getenv("GROQ_API_KEY"):
            at.chat_input[0].set_value("Please preview my current order").run()
            self.assertFalse(at.exception)
            prev2 = checkout.get_latest_pending_preview(sid)
            if prev2 is None:
                # Live Groq may be rate-limited on TPD; verify fresh preview creation still works
                checkout.preview_order(sid)
                at.run()
                prev2 = checkout.get_latest_pending_preview(sid)
            self.assertIsNotNone(prev2)
            self.assertNotEqual(prev2["preview_id"], prev1["preview_id"])
            confirm_btn2 = next(
                b for b in at.button if (b.key or "").startswith("confirm_purchase_btn_")
            )
            confirm_btn2.click().run()
            self.assertFalse(at.exception)
            self.assertTrue(any("confirmed" in s.value.lower() for s in at.success))

    def test_repeated_navigation_preserves_cart_and_catalog_filters(self) -> None:
        at = AppTest.from_file(self.app_path, default_timeout=20)
        at.run()
        sid = at.session_state["session_id"]

        # Navigate Concierge -> Catalog
        at.button(key="nav_btn_Catalog").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["active_view"], "Catalog")

        # Apply Catalog filters & add an item to cart
        at.selectbox(key="cat_category").set_value("honey").run()
        at.toggle(key="cat_organic").set_value(True).run()
        at.text_input(key="cat_search").set_value("Acacia").run()
        self.assertTrue(any("<strong>1</strong>" in m.value for m in at.markdown))
        at.button(key="add_to_cart_2").click().run()

        # Navigate Catalog -> Concierge -> Catalog -> Orders -> Catalog repeatedly
        at.button(key="nav_btn_Concierge").click().run()
        self.assertEqual(at.session_state["active_view"], "Concierge")
        self.assertEqual(checkout.get_cart(sid)["total_units"], 1)

        at.button(key="nav_btn_Catalog").click().run()
        self.assertEqual(at.session_state["active_view"], "Catalog")
        # Filters must still be preserved!
        self.assertEqual(at.selectbox(key="cat_category").value, "honey")
        self.assertTrue(at.toggle(key="cat_organic").value)
        self.assertEqual(at.text_input(key="cat_search").value, "Acacia")
        self.assertTrue(any("<strong>1</strong>" in m.value for m in at.markdown))

        # Navigate Catalog -> Orders -> Concierge -> Catalog
        at.button(key="nav_btn_Orders").click().run()
        self.assertEqual(at.session_state["active_view"], "Orders")
        at.button(key="nav_btn_Concierge").click().run()
        self.assertEqual(at.session_state["active_view"], "Concierge")
        at.button(key="nav_btn_Catalog").click().run()
        self.assertEqual(at.session_state["active_view"], "Catalog")
        self.assertEqual(checkout.get_cart(sid)["total_units"], 1)


if __name__ == "__main__":
    unittest.main()
