"""Comprehensive tests for Pydantic validation, transactions, idempotency, HITL, isolation, and logging."""

import json
import os
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from src import checkout
import src.agent as agent_mod
import src.reviews_api as reviews_api
from src.schemas import CartAddInput, ProductSearchInput
import src.setup_db as setup_db
from src.tool_logging import get_recent_tool_logs
import src.tools as tools
import src.ui.data as ui_data


class TestCheckoutAndGuardrails(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.mkdtemp()
        self.orig_paths = (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            setup_db.DB_PATH,
        )
        self.tmp_db = os.path.join(self.tmpdir, "checkout_test.db")
        setup_db.DB_PATH = self.tmp_db
        tools.DB_PATH = self.tmp_db
        reviews_api.DB_PATH = self.tmp_db
        agent_mod.DB_PATH = self.tmp_db
        setup_db.create_database()

    def tearDown(self) -> None:
        (
            tools.DB_PATH,
            reviews_api.DB_PATH,
            agent_mod.DB_PATH,
            setup_db.DB_PATH,
        ) = self.orig_paths
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    # --- Input Validation ---
    def test_input_validation_rejects_invalid_quantities_ids_and_sessions(self) -> None:
        res_neg = checkout.add_to_cart("sess-valid-1", 1, -2)
        self.assertFalse(res_neg["success"])

        res_zero = checkout.add_to_cart("sess-valid-1", 1, 0)
        self.assertFalse(res_zero["success"])

        res_over = checkout.add_to_cart("sess-valid-1", 1, 21)
        self.assertFalse(res_over["success"])

        res_bad_pid = checkout.add_to_cart("sess-valid-1", -5, 1)
        self.assertFalse(res_bad_pid["success"])

        res_missing_pid = checkout.add_to_cart("sess-valid-1", 9999, 1)
        self.assertFalse(res_missing_pid["success"])

        res_bad_sess = checkout.add_to_cart("bad session; DROP TABLE", 1, 1)
        self.assertFalse(res_bad_sess["success"])

        with self.assertRaises(ValidationError):
            ProductSearchInput(min_price=500, max_price=100)

    # --- Price Protection ---
    def test_llm_supplied_price_or_discount_is_rejected_and_sqlite_price_used(self) -> None:
        with self.assertRaises(ValidationError):
            CartAddInput(session_id="sess-price-1", product_id=1, quantity=2, price=1.0)  # type: ignore[call-arg]

        checkout.add_to_cart("sess-price-1", 1, 2)  # Product #1 = ₹349.00
        preview = checkout.preview_order("sess-price-1")
        self.assertTrue(preview["success"])
        self.assertEqual(preview["total_amount"], 698.0)

        receipt = checkout.confirm_order(
            "sess-price-1", preview["preview_id"], preview["idempotency_key"]
        )
        self.assertTrue(receipt["success"])
        self.assertEqual(receipt["total"], 698.0)

    # --- Human-in-the-Loop & Stale/Expired Previews ---
    def test_preview_is_non_destructive_and_rejects_expired_or_stale_previews(self) -> None:
        checkout.add_to_cart("sess-hitl-1", 1, 2)
        preview = checkout.preview_order("sess-hitl-1")
        self.assertTrue(preview["success"])

        # Preview must NOT create orders or deduct stock
        conn = sqlite3.connect(self.tmp_db)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)
        self.assertEqual(
            conn.execute("SELECT stock_quantity FROM products WHERE id = 1").fetchone()[0],
            25,
        )
        conn.close()

        # Expired preview rejected
        conn = sqlite3.connect(self.tmp_db)
        conn.execute(
            "UPDATE order_previews SET expires_at = '2000-01-01 00:00:00' WHERE preview_id = ?",
            (preview["preview_id"],),
        )
        conn.commit()
        conn.close()
        exp_res = checkout.confirm_order(
            "sess-hitl-1", preview["preview_id"], preview["idempotency_key"]
        )
        self.assertFalse(exp_res["success"])
        self.assertIn("expired", exp_res["error"].lower())

        # Stale price preview rejected
        preview2 = checkout.preview_order("sess-hitl-1")
        conn = sqlite3.connect(self.tmp_db)
        conn.execute("UPDATE products SET price = 399.0 WHERE id = 1")
        conn.commit()
        conn.close()
        stale_price = checkout.confirm_order(
            "sess-hitl-1", preview2["preview_id"], preview2["idempotency_key"]
        )
        self.assertFalse(stale_price["success"])
        self.assertIn("price changed", stale_price["error"].lower())

        # Stale stock preview rejected
        preview3 = checkout.preview_order("sess-hitl-1")
        conn = sqlite3.connect(self.tmp_db)
        conn.execute("UPDATE products SET stock_quantity = 1 WHERE id = 1")
        conn.commit()
        conn.close()
        stale_stock = checkout.confirm_order(
            "sess-hitl-1", preview3["preview_id"], preview3["idempotency_key"]
        )
        self.assertFalse(stale_stock["success"])
        self.assertIn("insufficient stock", stale_stock["error"].lower())

    # --- Atomic Transaction & Rollback ---
    def test_multi_item_checkout_and_atomic_rollback_on_insufficient_stock(self) -> None:
        # Empty cart rejected
        empty_prev = checkout.preview_order("sess-tx-empty")
        self.assertFalse(empty_prev["success"])

        # Add item 1 (qty 3, stock 25) and item 2 (qty 3, stock 25)
        checkout.add_to_cart("sess-tx-1", 1, 3)
        checkout.add_to_cart("sess-tx-1", 2, 3)
        preview = checkout.preview_order("sess-tx-1")
        self.assertTrue(preview["success"])

        # Simulate stock drop on item 2 ONLY -> item 1 stock MUST NOT be deducted
        conn = sqlite3.connect(self.tmp_db)
        conn.execute("UPDATE products SET stock_quantity = 2 WHERE id = 2")
        conn.commit()
        conn.close()

        failed = checkout.confirm_order(
            "sess-tx-1", preview["preview_id"], preview["idempotency_key"]
        )
        self.assertFalse(failed["success"])

        conn = sqlite3.connect(self.tmp_db)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM order_items").fetchone()[0], 0)
        self.assertEqual(
            conn.execute("SELECT stock_quantity FROM products WHERE id = 1").fetchone()[0],
            25,
        )
        self.assertEqual(
            conn.execute("SELECT stock_quantity FROM products WHERE id = 2").fetchone()[0],
            2,
        )
        conn.close()

        # Reduce item 2 qty to 2, re-preview, and confirm -> atomic success
        checkout.update_cart_item("sess-tx-1", 2, 2)
        preview_ok = checkout.preview_order("sess-tx-1")
        ok = checkout.confirm_order(
            "sess-tx-1", preview_ok["preview_id"], preview_ok["idempotency_key"]
        )
        self.assertTrue(ok["success"])
        self.assertEqual(len(ok["order"]["items"]), 2)
        self.assertEqual(ok["total"], round(3 * 349.0 + 2 * 479.0, 2))

        conn = sqlite3.connect(self.tmp_db)
        self.assertEqual(
            conn.execute("SELECT stock_quantity FROM products WHERE id = 1").fetchone()[0],
            22,
        )
        self.assertEqual(
            conn.execute("SELECT stock_quantity FROM products WHERE id = 2").fetchone()[0],
            0,
        )
        self.assertEqual(
            conn.execute("SELECT COUNT(*) FROM cart_items WHERE session_id = 'sess-tx-1'").fetchone()[0],
            0,
        )
        conn.close()

    # --- Idempotency ---
    def test_idempotency_replay_returns_original_receipt_and_new_key_creates_new_order(self) -> None:
        checkout.add_to_cart("sess-idem-1", 1, 1)
        prev1 = checkout.preview_order("sess-idem-1")
        r1 = checkout.confirm_order("sess-idem-1", prev1["preview_id"], prev1["idempotency_key"])
        self.assertTrue(r1["success"])
        self.assertFalse(r1["idempotent_replay"])

        # Replay with same idempotency_key
        r1_replay = checkout.confirm_order("sess-idem-1", prev1["preview_id"], prev1["idempotency_key"])
        self.assertTrue(r1_replay["success"])
        self.assertTrue(r1_replay["idempotent_replay"])
        self.assertEqual(r1_replay["order"]["id"], r1["order"]["id"])

        # New checkout with new key creates a second order
        checkout.add_to_cart("sess-idem-1", 1, 1)
        prev2 = checkout.preview_order("sess-idem-1")
        self.assertNotEqual(prev1["idempotency_key"], prev2["idempotency_key"])
        r2 = checkout.confirm_order("sess-idem-1", prev2["preview_id"], prev2["idempotency_key"])
        self.assertTrue(r2["success"])
        self.assertFalse(r2["idempotent_replay"])
        self.assertNotEqual(r2["order"]["id"], r1["order"]["id"])

        conn = sqlite3.connect(self.tmp_db)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 2)
        conn.close()

    def test_cross_session_idempotency_replay_rejected_without_exposing_receipt(self) -> None:
        checkout.add_to_cart("session-owner", 1, 1)
        prev = checkout.preview_order("session-owner")
        ok = checkout.confirm_order("session-owner", prev["preview_id"], prev["idempotency_key"])
        self.assertTrue(ok["success"])

        # Another session tries to replay owner's idempotency_key -> generic failure, no receipt
        hijack = checkout.confirm_order("session-attacker", prev["preview_id"], prev["idempotency_key"])
        self.assertFalse(hijack["success"])
        self.assertNotIn("order", hijack)
        self.assertNotIn("total", hijack)
        self.assertEqual(hijack["error"], "Checkout confirmation is not valid for this session.")

    def test_cross_session_integrity_error_recovery_does_not_leak_receipt(self) -> None:
        # Owner completes an order first
        checkout.add_to_cart("session-owner", 1, 1)
        prev_owner = checkout.preview_order("session-owner")
        ok = checkout.confirm_order("session-owner", prev_owner["preview_id"], prev_owner["idempotency_key"])
        self.assertTrue(ok["success"])

        # Attacker has their own valid cart + preview; simulate a concurrent key collision
        # where session-owner's order with that idempotency_key exists when IntegrityError fires.
        checkout.add_to_cart("session-attacker", 2, 1)
        prev_attacker = checkout.preview_order("session-attacker")
        # Link attacker's preview row to owner's key in DB to reach INSERT INTO orders
        conn_setup = sqlite3.connect(self.tmp_db)
        conn_setup.execute(
            "UPDATE order_previews SET idempotency_key = ? WHERE preview_id = ?",
            (prev_owner["idempotency_key"], prev_attacker["preview_id"]),
        )
        conn_setup.commit()
        conn_setup.close()

        real_conn = checkout._open_conn(manual_tx=True)

        class _CollisionConnProxy:
            def __init__(self, inner: sqlite3.Connection) -> None:
                self._inner = inner
                self._first_order_lookup = True

            def execute(self, sql: str, params=()):
                # Bypass initial replay check once so execution reaches INSERT INTO orders -> IntegrityError
                if self._first_order_lookup and "FROM orders WHERE idempotency_key = ?" in sql:
                    self._first_order_lookup = False
                    return self._inner.execute(sql, ("nonexistent-key-once",))
                if "INSERT INTO orders" in sql:
                    raise sqlite3.IntegrityError("UNIQUE constraint failed: orders.idempotency_key")
                return self._inner.execute(sql, params)

            def close(self) -> None:
                self._inner.close()

        with patch.object(checkout, "_open_conn", return_value=_CollisionConnProxy(real_conn)):
            res = checkout.confirm_order(
                "session-attacker", prev_attacker["preview_id"], prev_owner["idempotency_key"]
            )

        self.assertFalse(res["success"])
        self.assertNotIn("order", res)
        self.assertEqual(res["error"], "Checkout confirmation is not valid for this session.")

    def test_cart_modified_after_preview_rejects_checkout_and_preserves_cart(self) -> None:
        # 1. Extra item added after preview
        checkout.add_to_cart("sess-cart-mod", 1, 1)
        prev1 = checkout.preview_order("sess-cart-mod")
        checkout.add_to_cart("sess-cart-mod", 2, 1)  # unpreviewed extra item

        res_extra = checkout.confirm_order("sess-cart-mod", prev1["preview_id"], prev1["idempotency_key"])
        self.assertFalse(res_extra["success"])
        self.assertIn("cart changed", res_extra["error"].lower())
        # Verify unpreviewed item was NOT silently deleted
        cart_after = checkout.get_cart("sess-cart-mod")
        self.assertEqual({i["product_id"]: i["quantity"] for i in cart_after["items"]}, {1: 1, 2: 1})

        # 2. Quantity changed after preview
        prev2 = checkout.preview_order("sess-cart-mod")
        checkout.update_cart_item("sess-cart-mod", 2, 3)
        res_qty = checkout.confirm_order("sess-cart-mod", prev2["preview_id"], prev2["idempotency_key"])
        self.assertFalse(res_qty["success"])
        self.assertIn("cart changed", res_qty["error"].lower())

        # 3. Item removed after preview
        prev3 = checkout.preview_order("sess-cart-mod")
        checkout.update_cart_item("sess-cart-mod", 2, 0)
        res_removed = checkout.confirm_order("sess-cart-mod", prev3["preview_id"], prev3["idempotency_key"])
        self.assertFalse(res_removed["success"])
        self.assertIn("cart changed", res_removed["error"].lower())

        # Verify no order was created
        conn = sqlite3.connect(self.tmp_db)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)
        conn.close()

    # --- Session Isolation ---
    def test_sessions_have_isolated_carts_and_cannot_confirm_each_others_previews(self) -> None:
        checkout.add_to_cart("session-alpha", 1, 2)
        checkout.add_to_cart("session-beta", 3, 1)

        cart_a = checkout.get_cart("session-alpha")
        cart_b = checkout.get_cart("session-beta")
        self.assertEqual([i["product_id"] for i in cart_a["items"]], [1])
        self.assertEqual([i["product_id"] for i in cart_b["items"]], [3])

        prev_a = checkout.preview_order("session-alpha")
        cross_confirm = checkout.confirm_order(
            "session-beta", prev_a["preview_id"], prev_a["idempotency_key"]
        )
        self.assertFalse(cross_confirm["success"])
        self.assertIn("not found for this session", cross_confirm["error"].lower())

    # --- Legacy Schema Safe Migration ---
    def test_legacy_orders_schema_migrates_without_losing_orders(self) -> None:
        legacy_db = os.path.join(self.tmpdir, "legacy.db")
        conn = sqlite3.connect(legacy_db)
        conn.execute(
            "CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT, price REAL, description TEXT, is_organic INTEGER DEFAULT 0)"
        )
        conn.execute(
            "INSERT INTO products VALUES (1, 'Himalayan Raw Forest Honey', 'honey', 349.0, 'desc', 1)"
        )
        conn.execute(
            "CREATE TABLE orders (id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL, product_name TEXT NOT NULL, price REAL NOT NULL, ordered_at TEXT NOT NULL DEFAULT (datetime('now')))"
        )
        conn.execute(
            "INSERT INTO orders (id, product_id, product_name, price, ordered_at) VALUES (7, 1, 'Himalayan Raw Forest Honey', 349.0, '2026-12-01 10:00:00')"
        )
        conn.commit()
        conn.close()

        setup_db.DB_PATH = legacy_db
        setup_db.create_database()

        conn = sqlite3.connect(legacy_db)
        migrated_orders = conn.execute("SELECT id, session_id, total_amount, status, created_at FROM orders").fetchall()
        migrated_items = conn.execute("SELECT order_id, product_id, product_name, unit_price, quantity, subtotal FROM order_items").fetchall()
        stock = conn.execute("SELECT stock_quantity FROM products WHERE id = 1").fetchone()[0]
        conn.close()

        self.assertEqual(migrated_orders, [(7, "legacy-session", 349.0, "confirmed", "2026-12-01 10:00:00")])
        self.assertEqual(migrated_items, [(7, 1, "Himalayan Raw Forest Honey", 349.0, 1, 349.0)])
        self.assertEqual(stock, 25)

    # --- Tool Logging ---
    def test_tool_execution_logging_records_success_and_error_with_duration(self) -> None:
        class DummyReq:
            def __init__(self, cid: str, name: str, args: dict) -> None:
                self.tool_call = {"id": cid, "name": name, "args": args}

        mw = agent_mod.ensure_valid_tool_message
        token = agent_mod._active_session_id.set("sess-log-1")
        try:
            mw.wrap_tool_call(
                DummyReq("c1", "search_products", {"category": "honey"}),
                lambda req: tools.search_products.invoke(req.tool_call["args"]),
            )
            mw.wrap_tool_call(
                DummyReq("c2", "add_to_cart", {"product_id": -1, "quantity": 1}),
                lambda req: tools.add_to_cart.invoke(req.tool_call["args"]),
            )
        finally:
            agent_mod._active_session_id.reset(token)

        logs = get_recent_tool_logs(session_id="sess-log-1", limit=10)
        self.assertGreaterEqual(len(logs), 2)
        names_statuses = {(row["tool_name"], row["status"]) for row in logs}
        self.assertIn(("search_products", "success"), names_statuses)
        self.assertIn(("add_to_cart", "error"), names_statuses)
        self.assertTrue(all(row["execution_time_ms"] >= 0 for row in logs))


if __name__ == "__main__":
    unittest.main()
