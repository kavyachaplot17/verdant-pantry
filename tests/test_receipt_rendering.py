"""Regression tests for Verdant Pantry multi-item receipt HTML rendering and escaping."""

import os
import shutil
import tempfile
import unittest

from streamlit.testing.v1 import AppTest

import src.agent as agent_mod
import src.reviews_api as reviews_api
import src.setup_db as setup_db
import src.tools as tools
import src.ui.data as ui_data
from src.ui.orders import _build_receipt_html


class TestReceiptRendering(unittest.TestCase):
    def test_non_organic_and_missing_category_produce_single_line_html(self) -> None:
        order = {
            "id": 10,
            "ordered_at": "2026-12-02 06:33:34 UTC",
            "total_amount": 295.0,
            "items": [
                {
                    "product_id": 3,
                    "product_name": "Nilgiri Wildflower Honey",
                    "unit_price": 295.0,
                    "quantity": 1,
                    "subtotal": 295.0,
                    "category": None,
                    "is_organic": False,
                }
            ],
        }
        markup = _build_receipt_html(order)
        self.assertNotIn("\n", markup)
        self.assertIn("Order #10", markup)
        self.assertIn("Item #03", markup)
        self.assertIn("1 &times; Nilgiri Wildflower Honey", markup)
        self.assertIn('<div class="vp-receipt-line-price">₹295.00</div>', markup)
        self.assertIn('<span class="vp-receipt-total-val">₹295.00</span>', markup)
        self.assertEqual(markup.count("<div"), markup.count("</div>"))

    def test_html_injection_is_escaped(self) -> None:
        order = {
            "id": 11,
            "ordered_at": "2026-12-02 06:35:00",
            "total_amount": 349.0,
            "items": [
                {
                    "product_id": 1,
                    "product_name": '<script>alert("xss")</script> & Honey',
                    "unit_price": 349.0,
                    "quantity": 1,
                    "subtotal": 349.0,
                    "category": "honey<img src=x>",
                    "is_organic": True,
                }
            ],
        }
        markup = _build_receipt_html(order)
        self.assertNotIn("<script>", markup)
        self.assertNotIn("<img", markup)
        self.assertIn("&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt; &amp; Honey", markup)
        self.assertIn('<span class="vp-badge-organic">Organic</span>', markup)

    def test_hitl_catalog_add_preview_confirm_renders_clean_receipt(self) -> None:
        tmpdir = tempfile.mkdtemp()
        orig_paths = (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            setup_db.DB_PATH,
            ui_data.DB_PATH,
        )
        try:
            tmp_db = os.path.join(tmpdir, "receipt_test.db")
            setup_db.DB_PATH = tmp_db
            tools.DB_PATH = tmp_db
            reviews_api.DB_PATH = tmp_db
            agent_mod.DB_PATH = tmp_db
            ui_data.DB_PATH = tmp_db
            setup_db.create_database()

            app_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app.py"))
            at = AppTest.from_file(app_path, default_timeout=30)
            at.run()
            at.button(key="nav_btn_Catalog").click().run()
            next(b for b in at.button if (b.key or "").startswith("add_to_cart_")).click().run()
            self.assertFalse(at.exception)

            at.button(key="catalog_go_preview").click().run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["active_view"], "Concierge")

            confirm_btn = next(
                b for b in at.button if (b.key or "").startswith("confirm_purchase_btn_")
            )
            confirm_btn.click().run()
            self.assertFalse(at.exception)

            at.button(key="nav_btn_Orders").click().run()
            self.assertFalse(at.exception)

            receipt_blocks = [
                m.value for m in at.markdown if '<div class="vp-receipt-card">' in m.value
            ]
            self.assertEqual(len(receipt_blocks), 1)
            self.assertNotIn("\n", receipt_blocks[0])
            self.assertEqual(receipt_blocks[0].count("<div"), receipt_blocks[0].count("</div>"))
        finally:
            (
                tools.DB_PATH,
                reviews_api.DB_PATH,
                agent_mod.DB_PATH,
                setup_db.DB_PATH,
                ui_data.DB_PATH,
            ) = orig_paths
            shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
