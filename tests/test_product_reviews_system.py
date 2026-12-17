"""Tests for product review distribution, validation, verified purchase, editing, and UI."""

import os
import shutil
import sqlite3
import tempfile
import unittest

from streamlit.testing.v1 import AppTest

from src import checkout
import src.agent as agent_mod
from src.catalog_seed import get_seed_reviews
import src.reviews_api as reviews_api
import src.setup_db as setup_db
import src.tools as tools
import src.ui.data as ui_data


class TestProductReviewsSystem(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.mkdtemp()
        self.orig_paths = (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            setup_db.DB_PATH,
            ui_data.DB_PATH,
        )
        self.tmp_db = os.path.join(self.tmpdir, "reviews_sys.db")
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

    def test_sample_reviews_excluded_from_customer_ratings_and_preserved_in_db(self) -> None:
        # Demo mode (default) shows ~25% multi, ~25% 1-2, ~50% unrated
        all_prods = ui_data.get_catalog_products()
        self.assertEqual(len(all_prods), 168)
        multi = sum(1 for p in all_prods if p["review_count"] >= 3)
        one_two = sum(1 for p in all_prods if 1 <= p["review_count"] <= 2)
        unrated = sum(1 for p in all_prods if p["review_count"] == 0)
        self.assertEqual(multi, 42)
        self.assertEqual(one_two, 42)
        self.assertEqual(unrated, 84)

        # Production mode (VERDANT_DEMO_MODE=false) excludes all sample fixtures
        old_mode = os.environ.get("VERDANT_DEMO_MODE")
        os.environ["VERDANT_DEMO_MODE"] = "false"
        try:
            for pid in (1, 6, 12):
                r_prod = reviews_api.get_product_rating(pid)
                self.assertEqual(r_prod["review_count"], 0)
                self.assertEqual(r_prod["average_rating"], 0.0)
                self.assertEqual(r_prod["distribution"], {1: 0, 2: 0, 3: 0, 4: 0, 5: 0})

            # Genuine reviews drive production-mode average and distribution without sample interference
            self.assertTrue(
                reviews_api.submit_review("sess-r1", 1, 4, "Good texture and mild sweetness.", "Meera")["success"]
            )
            self.assertTrue(
                reviews_api.submit_review("sess-r2", 1, 5, "Excellent raw honey for morning tea.", "Arjun")["success"]
            )
            r_after = reviews_api.get_product_rating(1)
            self.assertEqual(r_after["review_count"], 2)
            self.assertEqual(r_after["average_rating"], 4.5)
            self.assertEqual(r_after["distribution"], {1: 0, 2: 0, 3: 0, 4: 1, 5: 1})
            self.assertEqual(len(ui_data.get_reviews_for_products([1])[1]), 2)
        finally:
            if old_mode is None:
                os.environ.pop("VERDANT_DEMO_MODE", None)
            else:
                os.environ["VERDANT_DEMO_MODE"] = old_mode

    def test_review_validation_rejects_bad_ratings_and_text_lengths(self) -> None:
        for bad_rating in (0, 6, -1, 4.5, True, "5"):
            res = reviews_api.submit_review(
                "sess-val-1", 12, bad_rating, "Valid length review text here."  # type: ignore[arg-type]
            )
            self.assertFalse(res["success"], f"Should reject rating {bad_rating!r}")

        # Backend validation returns friendly message without Pydantic internals
        short_res = reviews_api.submit_review("sess-val-1", 12, 5, "its good")
        self.assertFalse(short_res["success"])
        self.assertIn("at least 10 characters", short_res["error"])
        self.assertNotIn("Validation error:", short_res["error"])
        self.assertNotIn("review_text", short_res["error"])

        # Empty, whitespace, too short, and too long text
        for bad_text in ("", "   ", "Too short", "a" * 601):
            res = reviews_api.submit_review("sess-val-1", 12, 5, bad_text)
            self.assertFalse(res["success"], f"Should reject text length {len(bad_text)}")

        # Invalid product ID
        res_missing = reviews_api.submit_review("sess-val-1", 9999, 5, "Great product in my pantry.")
        self.assertFalse(res_missing["success"])

    def test_duplicate_prevention_editing_and_cross_session_protection(self) -> None:
        # Submit initial review on unrated product #12
        r1 = reviews_api.submit_review(
            "sess-owner-1", 12, 4, "Mild floral aroma, nice for winter tea.", "Kavya"
        )
        self.assertTrue(r1["success"])
        rev_id = r1["review"]["id"]
        self.assertFalse(bool(r1["review"]["is_sample"]))

        # Duplicate review by same session for same product rejected
        dup = reviews_api.submit_review(
            "sess-owner-1", 12, 5, "Trying to submit a second review for same product."
        )
        self.assertFalse(dup["success"])
        self.assertIn("already reviewed", dup["error"].lower())

        # Cross-session edit rejected
        hijack = reviews_api.update_review(
            rev_id, "sess-other-2", 12, 1, "Attempted edit from another session."
        )
        self.assertFalse(hijack["success"])
        self.assertIn("only edit your own", hijack["error"].lower())

        # Owner edit succeeds & updates rating/average
        edited = reviews_api.update_review(
            rev_id, "sess-owner-1", 12, 5, "Updated after trying it in chamomile tea.", "Kavya"
        )
        self.assertTrue(edited["success"])
        self.assertEqual(edited["review"]["rating"], 5)
        self.assertIsNotNone(edited["review"]["updated_at"])
        self.assertEqual(reviews_api.get_product_rating(12)["average_rating"], 5.0)

        # User reviews survive re-running setup_db.create_database()
        setup_db.create_database()
        agg = reviews_api.get_product_rating(12)
        self.assertEqual(agg["review_count"], 1)
        self.assertEqual(agg["average_rating"], 5.0)

    def test_verified_purchase_requires_confirmed_order_not_cart_or_preview(self) -> None:
        # Cart & preview alone must NOT grant Verified Purchase
        checkout.add_to_cart("sess-buyer-1", 12, 1)
        prev = checkout.preview_order("sess-buyer-1")
        self.assertFalse(reviews_api.has_verified_purchase("sess-buyer-1", 12))

        non_purchaser = reviews_api.submit_review(
            "sess-nonbuyer", 12, 4, "Reviewed without purchasing in this session."
        )
        self.assertTrue(non_purchaser["success"])
        self.assertEqual(non_purchaser["review"]["is_verified_purchase"], 0)

        # Confirmed order grants Verified Purchase
        conf = checkout.confirm_order("sess-buyer-1", prev["preview_id"], prev["idempotency_key"])
        self.assertTrue(conf["success"])
        self.assertTrue(reviews_api.has_verified_purchase("sess-buyer-1", 12))

        buyer_rev = reviews_api.submit_review(
            "sess-buyer-1", 12, 5, "Confirmed purchase review after trying the honey."
        )
        self.assertTrue(buyer_rev["success"])
        self.assertEqual(buyer_rev["review"]["is_verified_purchase"], 1)

        # Aggregate rating & distribution reflect both user reviews (4 and 5 -> avg 4.5)
        agg = reviews_api.get_product_rating(12)
        self.assertEqual(agg["review_count"], 2)
        self.assertEqual(agg["average_rating"], 4.5)
        self.assertEqual(agg["distribution"], {1: 0, 2: 0, 3: 0, 4: 1, 5: 1})

    def test_catalog_ui_clean_empty_state_genuine_review_and_verified_badge(self) -> None:
        at = AppTest.from_file(self.app_path, default_timeout=20)
        at.run()
        sid = at.session_state["session_id"]

        # Confirm purchase of product #12 so UI review shows Verified Purchase
        checkout.add_to_cart(sid, 12, 1)
        prev = checkout.preview_order(sid)
        checkout.confirm_order(sid, prev["preview_id"], prev["idempotency_key"])

        at.button(key="nav_btn_Catalog").click().run()
        self.assertFalse(at.exception)

        # Filter to #12 ("Coriander Blossom Honey") -> initially 0 reviews
        at.text_input(key="cat_search").set_value("Coriander Blossom Honey").run()
        self.assertTrue(
            any("no reviews yet. be the first to share your experience." in c.value.lower() for c in at.caption)
        )

        # Short review disables Submit Review button and shows character guidance while preserving text
        at.text_area(key="rev_text_12").set_value("its good").run()
        self.assertTrue(at.button(key="submit_rev_btn_12").disabled)
        self.assertTrue(any("8 / 600 characters" in c.value for c in at.caption))
        self.assertEqual(at.text_area(key="rev_text_12").value, "its good")

        # Valid review enables Submit Review and publishes
        at.text_area(key="rev_text_12").set_value("Lovely mild spiced-floral honey from this order.").run()
        self.assertFalse(at.button(key="submit_rev_btn_12").disabled)
        at.button(key="submit_rev_btn_12").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Verified Purchase" in m.value for m in at.markdown))

        # Check #1 ("Himalayan Raw Forest Honey", which has 4 demo reviews in Demo Mode)
        at.text_input(key="cat_search").set_value("Himalayan Raw Forest Honey").run()
        self.assertTrue(any(e.label == "Product Reviews (4)" for e in at.expander))
        all_text = "\n".join([c.value for c in at.caption] + [m.value for m in at.markdown])
        self.assertIn("Your everyday grocery companion.", all_text)
        self.assertIn("This experience uses illustrative product and review data.", all_text)
        self.assertIn("Neha Agarwal", all_text)
        self.assertNotIn("Organic Grocery Concierge", all_text)
        self.assertNotIn("168 curated items", all_text)
        self.assertNotIn("Demo Store", all_text)
        self.assertNotIn("Demo shopper", all_text)
        self.assertNotIn("Sample Data", all_text)
        self.assertNotIn("Sample Reviewer", all_text)
        self.assertNotIn("Sample note:", all_text)
        self.assertNotIn("not verified buyer", all_text.lower())
        self.assertEqual(ui_data.get_store_summary()["review_count"], 224 + 1)

    def test_catalog_ui_edit_own_review_populates_updates_and_isolates_sessions(self) -> None:
        at = AppTest.from_file(self.app_path, default_timeout=20)
        at.run()
        sid_owner = at.session_state["session_id"]

        at.button(key="nav_btn_Catalog").click().run()
        at.text_input(key="cat_search").set_value("Coriander Blossom Honey").run()

        # Submit one genuine review
        at.selectbox(key="rev_rating_12").set_value(4).run()
        at.text_input(key="rev_name_12").set_value("Ananya Gupta").run()
        at.text_area(key="rev_text_12").set_value("Original genuine review text for honey.").run()
        at.button(key="submit_rev_btn_12").click().run()
        self.assertFalse(at.exception)

        # Edit Review button appears for owner; click it to populate the edit form
        edit_btn = at.button(key="edit_rev_btn_12")
        edit_btn.click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.selectbox(key="rev_rating_12").value, 4)
        self.assertEqual(at.text_input(key="rev_name_12").value, "Ananya Gupta")
        self.assertEqual(at.text_area(key="rev_text_12").value, "Original genuine review text for honey.")

        # Short edited review disables Update Review while preserving entered fields
        at.selectbox(key="rev_rating_12").set_value(2).run()
        at.text_area(key="rev_text_12").set_value("its good").run()
        self.assertTrue(at.button(key="submit_rev_btn_12").disabled)
        self.assertEqual(at.selectbox(key="rev_rating_12").value, 2)
        self.assertEqual(at.text_input(key="rev_name_12").value, "Ananya Gupta")
        self.assertEqual(at.text_area(key="rev_text_12").value, "its good")

        # Update rating and text -> saves to existing row without creating duplicate
        at.text_area(key="rev_text_12").set_value("Updated genuine review text after second tasting.").run()
        self.assertFalse(at.button(key="submit_rev_btn_12").disabled)
        at.button(key="submit_rev_btn_12").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("updated" in s.value.lower() for s in at.success))

        revs = ui_data.get_reviews_for_products([12])[12]
        self.assertEqual(len(revs), 1)
        self.assertEqual(revs[0]["rating"], 2)
        self.assertEqual(revs[0]["review_text"], "Updated genuine review text after second tasting.")
        self.assertIsNotNone(revs[0]["updated_at"])
        self.assertEqual(revs[0]["session_id"], sid_owner)

        # Demo reviews on product #1 must NOT show Edit Review button
        at.text_input(key="cat_search").set_value("Himalayan Raw Forest Honey").run()
        self.assertFalse(any((b.key or "") == "edit_rev_btn_1" for b in at.button))

        # Another session cannot see Edit Review for sid_owner's review on #12
        at_other = AppTest.from_file(self.app_path, default_timeout=20)
        at_other.run()
        self.assertNotEqual(at_other.session_state["session_id"], sid_owner)
        at_other.button(key="nav_btn_Catalog").click().run()
        at_other.text_input(key="cat_search").set_value("Coriander Blossom Honey").run()
        self.assertFalse(any((b.key or "") == "edit_rev_btn_12" for b in at_other.button))

        # Demo review ID 1 cannot be edited via backend either
        demo_edit = reviews_api.update_review(1, sid_owner, 1, 5, "Trying to edit demo review.")
        self.assertFalse(demo_edit["success"])


if __name__ == "__main__":
    unittest.main()
