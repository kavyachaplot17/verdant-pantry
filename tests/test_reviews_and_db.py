"""Unit tests for database initialization, reviews aggregation, and UI data helpers."""

import os
import shutil
import sqlite3
import tempfile
import unittest

import src.agent as agent_mod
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
        conn.execute(
            "INSERT INTO orders (product_id, product_name, price) VALUES (?, ?, ?)",
            (1, "Himalayan Raw Forest Honey", 349.0),
        )
        conn.execute(
            "INSERT INTO reviews (id, product_id, rating, reviewer_name, review_text) VALUES (?, ?, ?, ?, ?)",
            (999, 1, 1.0, "Stale", "Should be cleaned up"),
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
        orders = conn.execute("SELECT id, product_id, product_name, price FROM orders").fetchall()
        conn.close()

        self.assertEqual(p_cnt, 168)
        self.assertEqual(c_cnt, 14)
        self.assertEqual(r_cnt, 471)
        self.assertEqual(max_r_id, 471)
        self.assertEqual(orders, [(1, 1, "Himalayan Raw Forest Honey", 349.0)])

    def test_reviews_api_single_batch_and_invalid_inputs(self) -> None:
        single = reviews_api.get_product_rating(1)
        self.assertEqual(single["product_id"], 1)
        self.assertEqual(single["review_count"], 4)
        self.assertEqual(single["average_rating"], 4.75)

        unrated = reviews_api.get_product_rating(12)
        self.assertEqual(unrated, {"product_id": 12, "average_rating": 0.0, "review_count": 0})

        invalid = reviews_api.get_product_rating(-1)
        self.assertEqual(invalid, {"product_id": -1, "average_rating": 0.0, "review_count": 0})

        batch = reviews_api.get_ratings_for_products([1, 12, 9999, 1])
        self.assertEqual(len(batch), 4)
        self.assertEqual(batch[0]["average_rating"], 4.75)
        self.assertEqual(batch[1]["review_count"], 0)
        self.assertEqual(batch[2]["review_count"], 0)
        self.assertEqual(batch[3]["average_rating"], 4.75)
        self.assertEqual(reviews_api.get_ratings_for_products([]), [])

    def test_ui_data_helpers_summary_catalog_and_orders(self) -> None:
        self.assertEqual(ui_data.format_inr(1499), "₹1,499.00")
        self.assertEqual(ui_data.format_inr(349.5), "₹349.50")

        summary = ui_data.get_store_summary()
        self.assertEqual(summary["total_products"], 168)
        self.assertEqual(summary["category_count"], 14)
        self.assertEqual(summary["review_count"], 471)
        self.assertEqual(summary["order_count"], 0)

        featured = ui_data.get_featured_products(limit=3)
        self.assertEqual(len(featured), 3)
        self.assertTrue(all(item["is_organic"] for item in featured))

        bounds = ui_data.get_catalog_bounds()
        self.assertEqual(len(bounds["categories"]), 14)
        self.assertEqual(bounds["min_price"], 95.0)
        self.assertEqual(bounds["max_price"], 1699.0)

        spices = ui_data.get_catalog_products(
            category="spices", organic_only=True, max_price=200.0, min_rating=4.5, sort_by="price_asc"
        )
        self.assertTrue(len(spices) >= 2)
        self.assertEqual(spices[0]["price"], min(p["price"] for p in spices))

        reviews_map = ui_data.get_reviews_for_products([1, 12])
        self.assertEqual(len(reviews_map[1]), 4)
        self.assertEqual(reviews_map[12], [])

        tools.place_order.invoke({"product_ids": [1, 109]})
        all_orders = ui_data.get_all_orders()
        self.assertEqual(len(all_orders), 2)
        self.assertEqual(all_orders[0]["id"], 2)
        self.assertEqual(len(ui_data.get_recent_orders(limit=1)), 1)


if __name__ == "__main__":
    unittest.main()
