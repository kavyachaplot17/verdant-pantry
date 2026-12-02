"""Regression tests for Verdant Pantry receipt HTML rendering and escaping."""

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
            "product_id": 3,
            "product_name": "Nilgiri Wildflower Honey",
            "price": 295.0,
            "ordered_at": "2026-12-02 06:33:34 UTC",
            "category": None,
            "is_organic": False,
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
            "product_id": 1,
            "product_name": '<script>alert("xss")</script> & Honey',
            "price": 349.0,
            "ordered_at": "2026-12-02 06:35:00",
            "category": "honey<img src=x>",
            "is_organic": True,
        }
        markup = _build_receipt_html(order)
        self.assertNotIn("<script>", markup)
        self.assertNotIn("<img", markup)
        self.assertIn("&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt; &amp; Honey", markup)
        self.assertIn('<span class="vp-badge-organic">Organic</span>', markup)

    def test_quick_order_and_concierge_orders_render_cleanly_in_orders_view(self) -> None:
        tmpdir = tempfile.mkdtemp()
        orig_paths = (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            ui_data.DB_PATH,
            setup_db.DB_PATH,
        )
        try:
            tmp_db = os.path.join(tmpdir, "receipt_test.db")
            setup_db.DB_PATH = tmp_db
            tools.DB_PATH = tmp_db
            reviews_api.DB_PATH = tmp_db
            agent_mod.DB_PATH = tmp_db
            ui_data.DB_PATH = tmp_db
            setup_db.create_database()

            # Simulate 1 non-organic Quick Order (#3) and 1 organic order (#1)
            app_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app.py"))
            at = AppTest.from_file(app_path, default_timeout=30)
            at.run()
            at.segmented_control[0].set_value("Catalog").run()
            at.button(key="quick_order_3").click().run()
            self.assertFalse(at.exception)

            tools.place_order.invoke({"product_ids": [1]})

            at.segmented_control[0].set_value("Orders").run()
            self.assertFalse(at.exception)

            receipt_blocks = [
                m.value for m in at.markdown if '<div class="vp-receipt-card">' in m.value
            ]
            self.assertEqual(len(receipt_blocks), 2)
            for block in receipt_blocks:
                self.assertNotIn("\n", block)
                self.assertEqual(block.count("<div"), block.count("</div>"))
        finally:
            (
                tools.DB_PATH,
                reviews_api.DB_PATH,
                agent_mod.DB_PATH,
                ui_data.DB_PATH,
                setup_db.DB_PATH,
            ) = orig_paths
            shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
