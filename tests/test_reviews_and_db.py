"""Unit tests for database initialization, reviews aggregation, and UI data helpers."""

import os
import shutil
import sqlite3
import tempfile
import unittest

import src.agent as agent_mod
from src.catalog_seed import get_seed_reviews
import src.reviews_api as reviews_api
import src.setup_db as setup_db
import src.tools as tools
import src.ui.data as ui_data


class TestReviewsDbAndUiData(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.mkdtemp()
        self.orig_paths = (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            setup_db.DB_PATH,
            ui_data.DB_PATH,
        )
        self.tmp_db = os.path.join(self.tmpdir, "db_unit.db")
        setup_db.DB_PATH = self.tmp_db
        tools.DB_PATH = self.tmp_db
        reviews_api.DB_PATH = self.tmp_db
        agent_mod.DB_PATH = self.tmp_db
        ui_data.DB_PATH = self.tmp_db
        setup_db.create_database()

    def tearDown(self) -> None:
        (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            setup_db.DB_PATH,
            ui_data.DB_PATH,
        ) = self.orig_paths
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_idempotent_seeding_stale_review_cleanup_and_order_preservation(self) -> None:
        conn = sqlite3.connect(self.tmp_db)
        conn.execute("INSERT OR IGNORE INTO sessions (session_id) VALUES ('sess-keep-1')")
        conn.execute(
            "INSERT INTO orders (id, session_id, idempotency_key, total_amount, status) VALUES (1, 'sess-keep-1', 'key-keep-1', 349.0, 'confirmed')"
        )
        conn.execute(
            "INSERT INTO order_items (order_id, product_id, product_name, unit_price, quantity, subtotal) VALUES (1, 1, 'Himalayan Raw Forest Honey', 349.0, 1, 349.0)"
        )
        conn.execute(
            "INSERT INTO reviews (id, product_id, rating, reviewer_name, review_text, is_sample) VALUES (?, ?, ?, ?, ?, 1)",
            (999, 1, 1, "Stale", "Should be cleaned up"),
        )
        conn.commit()
        conn.close()

        setup_db.create_database()
        setup_db.create_database()

        conn = sqlite3.connect(self.tmp_db)
        p_cnt = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        c_cnt = conn.execute("SELECT COUNT(DISTINCT category) FROM products").fetchone()[0]
        r_cnt = conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
        max_r_id = conn.execute("SELECT MAX(id) FROM reviews").fetchone()[0]
        orders = conn.execute("SELECT id, session_id, total_amount, status FROM orders").fetchall()
        order_items = conn.execute("SELECT order_id, product_id, quantity, subtotal FROM order_items").fetchall()
        conn.close()

        expected_seed_reviews = len(get_seed_reviews())
        self.assertEqual(p_cnt, 168)
        self.assertEqual(c_cnt, 14)
        self.assertEqual(r_cnt, expected_seed_reviews)
        self.assertEqual(max_r_id, expected_seed_reviews)
        self.assertEqual(orders, [(1, "sess-keep-1", 349.0, "confirmed")])
        self.assertEqual(order_items, [(1, 1, 1, 349.0)])

    def test_reviews_api_single_batch_and_invalid_inputs(self) -> None:
        # Demo mode (default) includes seeded demo reviews
        single = reviews_api.get_product_rating(1)
        self.assertEqual(single["product_id"], 1)
        self.assertEqual(single["review_count"], 4)
        self.assertEqual(single["average_rating"], 4.75)

        # Production mode (include_sample=False) excludes seeded demo reviews
        prod_only = reviews_api.get_product_rating(1, include_sample=False)
        self.assertEqual(
            prod_only,
            {
                "product_id": 1,
                "average_rating": 0.0,
                "review_count": 0,
                "distribution": {1: 0, 2: 0, 3: 0, 4: 0, 5: 0},
            },
        )

        # Adding a genuine review updates production-mode aggregation without including sample rows
        sub = reviews_api.submit_review(
            "sess-api-1", 1, 5, "Rich raw honey with great natural aroma.", "Asha"
        )
        self.assertTrue(sub["success"])
        prod_after = reviews_api.get_product_rating(1, include_sample=False)
        self.assertEqual(prod_after["review_count"], 1)
        self.assertEqual(prod_after["average_rating"], 5.0)
        self.assertEqual(prod_after["distribution"], {1: 0, 2: 0, 3: 0, 4: 0, 5: 1})

        unrated = reviews_api.get_product_rating(12)
        self.assertEqual(
            unrated,
            {
                "product_id": 12,
                "average_rating": 0.0,
                "review_count": 0,
                "distribution": {1: 0, 2: 0, 3: 0, 4: 0, 5: 0},
            },
        )

        invalid = reviews_api.get_product_rating(-1)
        self.assertEqual(
            invalid,
            {
                "product_id": -1,
                "average_rating": 0.0,
                "review_count": 0,
                "distribution": {1: 0, 2: 0, 3: 0, 4: 0, 5: 0},
            },
        )

        batch = reviews_api.get_ratings_for_products([1, 12, 9999, 1])
        self.assertEqual(len(batch), 4)
        self.assertEqual(batch[0]["review_count"], 5)
        self.assertEqual(batch[1]["review_count"], 0)
        self.assertEqual(batch[2]["review_count"], 0)
        self.assertEqual(batch[3]["review_count"], 5)
        self.assertEqual(reviews_api.get_ratings_for_products([]), [])

    def test_ui_data_helpers_summary_catalog_and_orders(self) -> None:
        self.assertEqual(ui_data.format_inr(1499), "₹1,499.00")
        self.assertEqual(ui_data.format_inr(349.5), "₹349.50")

        summary = ui_data.get_store_summary()
        self.assertEqual(summary["total_products"], 168)
        self.assertEqual(summary["category_count"], 14)
        self.assertEqual(summary["review_count"], len(get_seed_reviews()))
        self.assertEqual(ui_data.get_store_summary(include_sample=False)["review_count"], 0)
        self.assertEqual(summary["order_count"], 0)

        featured = ui_data.get_featured_products(limit=3)
        self.assertEqual(len(featured), 3)
        self.assertTrue(all(item["is_organic"] for item in featured))

        bounds = ui_data.get_catalog_bounds()
        self.assertEqual(len(bounds["categories"]), 14)
        self.assertEqual(bounds["min_price"], 95.0)
        self.assertEqual(bounds["max_price"], 1699.0)

        spices = ui_data.get_catalog_products(
            category="spices", organic_only=True, max_price=200.0, sort_by="price_asc"
        )
        self.assertTrue(len(spices) >= 1)
        self.assertEqual(spices[0]["price"], min(p["price"] for p in spices))

        # Submit a genuine review on an unrated spice and verify production-mode filtering
        sub = reviews_api.submit_review(
            "sess-ui-spice", spices[0]["id"], 5, "Fresh aroma and clean packaging.", "Rohan"
        )
        self.assertTrue(sub["success"])
        self.assertEqual(ui_data.get_store_summary(include_sample=False)["review_count"], 1)

        reviews_map = ui_data.get_reviews_for_products([1, spices[0]["id"], 12])
        self.assertEqual(len(reviews_map[1]), 4)
        self.assertGreaterEqual(len(reviews_map[spices[0]["id"]]), 1)
        self.assertEqual(reviews_map[12], [])

        tools.place_order.invoke({"product_ids": [1, 109]})
        all_orders = ui_data.get_all_orders()
        self.assertEqual(len(all_orders), 1)
        self.assertEqual(len(all_orders[0]["items"]), 2)
        self.assertEqual(all_orders[0]["total_amount"], 528.0)
        self.assertEqual(len(ui_data.get_recent_orders(limit=1)), 1)


if __name__ == "__main__":
    unittest.main()
