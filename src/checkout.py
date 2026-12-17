"""Session-scoped cart, order preview, atomic checkout, and idempotency service."""

from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import sqlite3
from typing import Any, Optional
import uuid

from pydantic import ValidationError

from src.schemas import (
    CartAddInput,
    CartUpdateInput,
    ConfirmOrderInput,
    PreviewOrderInput,
    SessionInput,
    format_validation_error,
)
import src.setup_db as setup_db

MAX_CART_QTY_PER_ITEM = 20


def _utcnow_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _open_conn(manual_tx: bool = False) -> sqlite3.Connection:
    if manual_tx:
        conn = sqlite3.connect(setup_db.DB_PATH, isolation_level=None, timeout=10.0)
    else:
        conn = sqlite3.connect(setup_db.DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def ensure_session(session_id: str) -> dict[str, Any]:
    """Create or touch a shopping session row in SQLite."""
    try:
        validated = SessionInput(session_id=session_id)
    except ValidationError as exc:
        return format_validation_error(exc)

    with closing(_open_conn()) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO sessions (session_id)
                VALUES (?)
                ON CONFLICT(session_id) DO UPDATE SET updated_at = datetime('now')
                """,
                (validated.session_id,),
            )
    return {"success": True, "session_id": validated.session_id}


def get_cart(session_id: str) -> dict[str, Any]:
    """Return all cart items for a session with authoritative SQLite prices and stock."""
    try:
        validated = SessionInput(session_id=session_id)
    except ValidationError as exc:
        return format_validation_error(exc)

    with closing(_open_conn()) as conn:
        rows = conn.execute(
            """
            SELECT
                c.product_id,
                c.quantity,
                p.name AS product_name,
                p.category,
                p.price AS unit_price,
                p.is_organic,
                p.stock_quantity
            FROM cart_items c
            JOIN products p ON p.id = c.product_id
            WHERE c.session_id = ?
            ORDER BY c.id ASC
            """,
            (validated.session_id,),
        ).fetchall()

    items: list[dict[str, Any]] = []
    total_amount = 0.0
    total_units = 0
    for row in rows:
        unit_price = float(row["unit_price"])
        qty = int(row["quantity"])
        stock = int(row["stock_quantity"])
        subtotal = round(unit_price * qty, 2)
        total_amount += subtotal
        total_units += qty
        items.append(
            {
                "product_id": int(row["product_id"]),
                "product_name": row["product_name"],
                "category": row["category"],
                "unit_price": unit_price,
                "quantity": qty,
                "subtotal": subtotal,
                "is_organic": bool(row["is_organic"]),
                "stock_quantity": stock,
                "in_stock": stock >= qty,
            }
        )

    return {
        "success": True,
        "session_id": validated.session_id,
        "items": items,
        "item_count": len(items),
        "total_units": total_units,
        "total_amount": round(total_amount, 2),
    }


def add_to_cart(session_id: str, product_id: int, quantity: int = 1) -> dict[str, Any]:
    """Validate and add a product quantity to the session-scoped cart."""
    try:
        validated = CartAddInput(
            session_id=session_id,
            product_id=product_id,
            quantity=quantity,
        )
    except ValidationError as exc:
        return format_validation_error(exc)

    with closing(_open_conn()) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO sessions (session_id)
                VALUES (?)
                ON CONFLICT(session_id) DO UPDATE SET updated_at = datetime('now')
                """,
                (validated.session_id,),
            )

            product = conn.execute(
                "SELECT id, name, price, stock_quantity FROM products WHERE id = ?",
                (validated.product_id,),
            ).fetchone()
            if product is None:
                return {
                    "success": False,
                    "error": f"No product found with ID {validated.product_id}.",
                }

            existing = conn.execute(
                "SELECT quantity FROM cart_items WHERE session_id = ? AND product_id = ?",
                (validated.session_id, validated.product_id),
            ).fetchone()
            new_qty = (int(existing["quantity"]) if existing else 0) + validated.quantity

            if new_qty > MAX_CART_QTY_PER_ITEM:
                return {
                    "success": False,
                    "error": (
                        f"Cannot hold more than {MAX_CART_QTY_PER_ITEM} units of "
                        f"{product['name']} in cart (requested total: {new_qty})."
                    ),
                }

            stock = int(product["stock_quantity"])
            if new_qty > stock:
                return {
                    "success": False,
                    "error": (
                        f"Insufficient stock for {product['name']}: "
                        f"requested {new_qty}, available {stock}."
                    ),
                }

            conn.execute(
                """
                INSERT INTO cart_items (session_id, product_id, quantity)
                VALUES (?, ?, ?)
                ON CONFLICT(session_id, product_id) DO UPDATE SET
                    quantity = excluded.quantity,
                    updated_at = datetime('now')
                """,
                (validated.session_id, validated.product_id, new_qty),
            )

    cart = get_cart(validated.session_id)
    cart["message"] = f"Added {validated.quantity} x {product['name']} to cart."
    return cart


def update_cart_item(session_id: str, product_id: int, quantity: int) -> dict[str, Any]:
    """Set a cart item's quantity (0 removes the item)."""
    try:
        validated = CartUpdateInput(
            session_id=session_id,
            product_id=product_id,
            quantity=quantity,
        )
    except ValidationError as exc:
        return format_validation_error(exc)

    with closing(_open_conn()) as conn:
        with conn:
            if validated.quantity == 0:
                conn.execute(
                    "DELETE FROM cart_items WHERE session_id = ? AND product_id = ?",
                    (validated.session_id, validated.product_id),
                )
            else:
                product = conn.execute(
                    "SELECT name, stock_quantity FROM products WHERE id = ?",
                    (validated.product_id,),
                ).fetchone()
                if product is None:
                    return {
                        "success": False,
                        "error": f"No product found with ID {validated.product_id}.",
                    }
                stock = int(product["stock_quantity"])
                if validated.quantity > stock:
                    return {
                        "success": False,
                        "error": (
                            f"Insufficient stock for {product['name']}: "
                            f"requested {validated.quantity}, available {stock}."
                        ),
                    }
                conn.execute(
                    """
                    UPDATE cart_items
                    SET quantity = ?, updated_at = datetime('now')
                    WHERE session_id = ? AND product_id = ?
                    """,
                    (validated.quantity, validated.session_id, validated.product_id),
                )

    return get_cart(validated.session_id)


def clear_cart(session_id: str) -> dict[str, Any]:
    """Remove all cart items and pending previews for the given session."""
    try:
        validated = SessionInput(session_id=session_id)
    except ValidationError as exc:
        return format_validation_error(exc)

    with closing(_open_conn()) as conn:
        with conn:
            conn.execute(
                "DELETE FROM cart_items WHERE session_id = ?",
                (validated.session_id,),
            )
            conn.execute(
                "UPDATE order_previews SET status = 'cancelled' WHERE session_id = ? AND status = 'pending'",
                (validated.session_id,),
            )

    return get_cart(validated.session_id)


def preview_order(session_id: str, ttl_seconds: int = 600) -> dict[str, Any]:
    """Build and persist a non-destructive order preview from the session cart.

    Does NOT deduct stock and does NOT create an order.
    """
    try:
        validated = PreviewOrderInput(session_id=session_id, ttl_seconds=ttl_seconds)
    except ValidationError as exc:
        return format_validation_error(exc)

    cart = get_cart(validated.session_id)
    if not cart.get("success"):
        return cart

    items = cart["items"]
    if not items:
        return {
            "success": False,
            "error": "Your cart is empty. Add at least one product before previewing an order.",
        }

    unavailable = [
        f"{item['product_name']} (requested {item['quantity']}, available {item['stock_quantity']})"
        for item in items
        if not item["in_stock"]
    ]
    if unavailable:
        return {
            "success": False,
            "error": f"Insufficient stock for: {', '.join(unavailable)}.",
        }

    preview_id = f"prev_{uuid.uuid4().hex[:16]}"
    idempotency_key = str(uuid.uuid4())
    expires_at = (
        datetime.now(timezone.utc) + timedelta(seconds=validated.ttl_seconds)
    ).strftime("%Y-%m-%d %H:%M:%S")

    snapshot = [
        {
            "product_id": item["product_id"],
            "product_name": item["product_name"],
            "unit_price": item["unit_price"],
            "quantity": item["quantity"],
            "subtotal": item["subtotal"],
            "stock_at_preview": item["stock_quantity"],
        }
        for item in items
    ]
    total_amount = round(sum(i["subtotal"] for i in snapshot), 2)

    with closing(_open_conn()) as conn:
        with conn:
            conn.execute(
                "UPDATE order_previews SET status = 'superseded' WHERE session_id = ? AND status = 'pending'",
                (validated.session_id,),
            )
            conn.execute(
                """
                INSERT INTO order_previews (
                    preview_id, session_id, idempotency_key, snapshot_json, total_amount, expires_at, status
                )
                VALUES (?, ?, ?, ?, ?, ?, 'pending')
                """,
                (
                    preview_id,
                    validated.session_id,
                    idempotency_key,
                    json.dumps(snapshot, ensure_ascii=False),
                    total_amount,
                    expires_at,
                ),
            )

    return {
        "success": True,
        "preview_id": preview_id,
        "idempotency_key": idempotency_key,
        "session_id": validated.session_id,
        "items": snapshot,
        "total_amount": total_amount,
        "expires_at": expires_at,
        "status": "pending",
    }


def get_latest_pending_preview(session_id: str) -> Optional[dict[str, Any]]:
    """Fetch the latest non-expired pending preview for a session, if any."""
    try:
        validated = SessionInput(session_id=session_id)
    except ValidationError:
        return None

    now_str = _utcnow_str()
    with closing(_open_conn()) as conn:
        row = conn.execute(
            """
            SELECT preview_id, session_id, idempotency_key, snapshot_json, total_amount, expires_at, status
            FROM order_previews
            WHERE session_id = ? AND status = 'pending' AND expires_at > ?
            ORDER BY created_at DESC, rowid DESC
            LIMIT 1
            """,
            (validated.session_id, now_str),
        ).fetchone()

    if row is None:
        return None

    return {
        "success": True,
        "preview_id": row["preview_id"],
        "session_id": row["session_id"],
        "idempotency_key": row["idempotency_key"],
        "items": json.loads(row["snapshot_json"]),
        "total_amount": float(row["total_amount"]),
        "expires_at": row["expires_at"],
        "status": row["status"],
    }


def cancel_preview(session_id: str, preview_id: str) -> dict[str, Any]:
    """Cancel a pending preview for the given session without touching the cart."""
    with closing(_open_conn()) as conn:
        with conn:
            cur = conn.execute(
                "UPDATE order_previews SET status = 'cancelled' WHERE session_id = ? AND preview_id = ? AND status = 'pending'",
                (session_id, preview_id),
            )
    return {"success": True, "cancelled": cur.rowcount > 0, "preview_id": preview_id}


def _fetch_order_receipt(conn: sqlite3.Connection, order_row: sqlite3.Row) -> dict[str, Any]:
    items = [
        dict(r)
        for r in conn.execute(
            """
            SELECT id, order_id, product_id, product_name, unit_price, quantity, subtotal
            FROM order_items
            WHERE order_id = ?
            ORDER BY id ASC
            """,
            (order_row["id"],),
        ).fetchall()
    ]
    return {
        "id": int(order_row["id"]),
        "session_id": order_row["session_id"],
        "idempotency_key": order_row["idempotency_key"],
        "total_amount": float(order_row["total_amount"]),
        "status": order_row["status"],
        "created_at": order_row["created_at"],
        "items": items,
    }


def _idempotent_replay_response(
    conn: sqlite3.Connection,
    order_row: sqlite3.Row,
    session_id: str,
) -> dict[str, Any]:
    """Return the original receipt only if the order belongs to `session_id`."""
    if order_row["session_id"] != session_id:
        return {
            "success": False,
            "error": "Checkout confirmation is not valid for this session.",
        }
    receipt = _fetch_order_receipt(conn, order_row)
    return {
        "success": True,
        "idempotent_replay": True,
        "order": receipt,
        "total": receipt["total_amount"],
    }


def confirm_order(
    session_id: str,
    preview_id: str,
    idempotency_key: str,
) -> dict[str, Any]:
    """Atomically execute checkout for an explicit, non-expired preview using BEGIN IMMEDIATE."""
    try:
        validated = ConfirmOrderInput(
            session_id=session_id,
            preview_id=preview_id,
            idempotency_key=idempotency_key,
        )
    except ValidationError as exc:
        return format_validation_error(exc)

    now_str = _utcnow_str()
    conn = _open_conn(manual_tx=True)
    try:
        conn.execute("BEGIN IMMEDIATE")

        # 1. Idempotency replay check: if this key already completed, verify session and return original receipt.
        existing_order = conn.execute(
            "SELECT id, session_id, idempotency_key, total_amount, status, created_at FROM orders WHERE idempotency_key = ?",
            (validated.idempotency_key,),
        ).fetchone()
        if existing_order is not None:
            response = _idempotent_replay_response(conn, existing_order, validated.session_id)
            conn.execute("ROLLBACK")
            return response

        # 2. Verify preview belongs to session, matches key, is pending, and is not expired.
        preview_row = conn.execute(
            """
            SELECT preview_id, session_id, idempotency_key, snapshot_json, total_amount, expires_at, status
            FROM order_previews
            WHERE preview_id = ?
            """,
            (validated.preview_id,),
        ).fetchone()

        if preview_row is None or preview_row["session_id"] != validated.session_id:
            conn.execute("ROLLBACK")
            return {
                "success": False,
                "error": "Order preview not found for this session. Please generate a new preview.",
            }

        if preview_row["idempotency_key"] != validated.idempotency_key:
            conn.execute("ROLLBACK")
            return {
                "success": False,
                "error": "Idempotency key does not match the active preview.",
            }

        if preview_row["status"] != "pending":
            conn.execute("ROLLBACK")
            return {
                "success": False,
                "error": f"Order preview is no longer active (status: {preview_row['status']}). Please preview again.",
            }

        if preview_row["expires_at"] <= now_str:
            conn.execute(
                "UPDATE order_previews SET status = 'expired' WHERE preview_id = ?",
                (validated.preview_id,),
            )
            conn.execute("COMMIT")
            return {
                "success": False,
                "error": "Order preview has expired. Please generate a fresh order preview.",
            }

        snapshot_items = json.loads(preview_row["snapshot_json"])
        if not snapshot_items:
            conn.execute("ROLLBACK")
            return {"success": False, "error": "Preview contains no items."}

        # 3. Validate current cart matches preview snapshot exactly and recheck authoritative SQLite prices & stock.
        cart_rows = {
            int(r["product_id"]): int(r["quantity"])
            for r in conn.execute(
                "SELECT product_id, quantity FROM cart_items WHERE session_id = ?",
                (validated.session_id,),
            ).fetchall()
        }
        if not cart_rows:
            conn.execute("ROLLBACK")
            return {
                "success": False,
                "error": "Your cart is empty. Please add items and preview again.",
            }

        preview_qty_by_pid = {
            int(snap["product_id"]): int(snap["quantity"])
            for snap in snapshot_items
        }
        if cart_rows != preview_qty_by_pid:
            conn.execute("ROLLBACK")
            return {
                "success": False,
                "error": "Cart changed after preview was created. Please preview your order again.",
            }

        authoritative_lines: list[dict[str, Any]] = []
        for snap in snapshot_items:
            pid = int(snap["product_id"])
            qty = int(snap["quantity"])
            if qty <= 0 or qty > MAX_CART_QTY_PER_ITEM:
                conn.execute("ROLLBACK")
                return {"success": False, "error": f"Invalid quantity {qty} for product #{pid}."}

            prod = conn.execute(
                "SELECT id, name, price, stock_quantity FROM products WHERE id = ?",
                (pid,),
            ).fetchone()
            if prod is None:
                conn.execute("ROLLBACK")
                return {"success": False, "error": f"Product #{pid} is no longer available."}

            live_price = float(prod["price"])
            live_stock = int(prod["stock_quantity"])
            if live_price != float(snap["unit_price"]):
                conn.execute("ROLLBACK")
                return {
                    "success": False,
                    "error": (
                        f"Price changed for {prod['name']} since preview "
                        f"(₹{snap['unit_price']:.2f} -> ₹{live_price:.2f}). Please generate a new preview."
                    ),
                }

            if live_stock < qty:
                conn.execute("ROLLBACK")
                return {
                    "success": False,
                    "error": (
                        f"Insufficient stock for {prod['name']}: "
                        f"requested {qty}, available {live_stock}. Please update cart and preview again."
                    ),
                }

            authoritative_lines.append(
                {
                    "product_id": pid,
                    "product_name": prod["name"],
                    "unit_price": live_price,
                    "quantity": qty,
                    "subtotal": round(live_price * qty, 2),
                }
            )

        total_amount = round(sum(line["subtotal"] for line in authoritative_lines), 2)

        # 4. Deduct stock atomically for every item.
        for line in authoritative_lines:
            cur = conn.execute(
                """
                UPDATE products
                SET stock_quantity = stock_quantity - ?
                WHERE id = ? AND stock_quantity >= ?
                """,
                (line["quantity"], line["product_id"], line["quantity"]),
            )
            if cur.rowcount != 1:
                conn.execute("ROLLBACK")
                return {
                    "success": False,
                    "error": f"Concurrent stock conflict for {line['product_name']}. Please try again.",
                }

        # 5. Insert order header and line items.
        order_cur = conn.execute(
            """
            INSERT INTO orders (session_id, idempotency_key, total_amount, status)
            VALUES (?, ?, ?, 'confirmed')
            """,
            (validated.session_id, validated.idempotency_key, total_amount),
        )
        order_id = int(order_cur.lastrowid)

        for line in authoritative_lines:
            conn.execute(
                """
                INSERT INTO order_items (
                    order_id, product_id, product_name, unit_price, quantity, subtotal
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    line["product_id"],
                    line["product_name"],
                    line["unit_price"],
                    line["quantity"],
                    line["subtotal"],
                ),
            )

        # 6. Mark preview confirmed and clear purchased cart items.
        conn.execute(
            "UPDATE order_previews SET status = 'confirmed' WHERE preview_id = ?",
            (validated.preview_id,),
        )
        conn.execute(
            "DELETE FROM cart_items WHERE session_id = ?",
            (validated.session_id,),
        )

        conn.execute("COMMIT")

        order_row = conn.execute(
            "SELECT id, session_id, idempotency_key, total_amount, status, created_at FROM orders WHERE id = ?",
            (order_id,),
        ).fetchone()
        receipt = _fetch_order_receipt(conn, order_row)
        return {
            "success": True,
            "idempotent_replay": False,
            "order": receipt,
            "total": receipt["total_amount"],
        }
    except sqlite3.IntegrityError:
        conn.execute("ROLLBACK")
        existing = conn.execute(
            "SELECT id, session_id, idempotency_key, total_amount, status, created_at FROM orders WHERE idempotency_key = ?",
            (validated.idempotency_key,),
        ).fetchone()
        if existing is not None:
            return _idempotent_replay_response(conn, existing, validated.session_id)
        return {"success": False, "error": "Checkout failed due to integrity constraint."}
    except Exception as exc:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        return {"success": False, "error": f"Checkout failed: {exc}"}
    finally:
        conn.close()


def save_chat_message(
    session_id: str,
    role: str,
    content: str,
    max_messages: int = 8,
) -> None:
    """Persist a chat message for the session, keeping only the latest `max_messages`."""
    try:
        validated = SessionInput(session_id=session_id)
    except ValidationError:
        return

    with closing(_open_conn()) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO sessions (session_id)
                VALUES (?)
                ON CONFLICT(session_id) DO UPDATE SET updated_at = datetime('now')
                """,
                (validated.session_id,),
            )
            conn.execute(
                "INSERT INTO chat_messages (session_id, role, content) VALUES (?, ?, ?)",
                (validated.session_id, role, content),
            )
            conn.execute(
                """
                DELETE FROM chat_messages
                WHERE session_id = ?
                  AND id NOT IN (
                      SELECT id FROM chat_messages
                      WHERE session_id = ?
                      ORDER BY id DESC
                      LIMIT ?
                  )
                """,
                (validated.session_id, validated.session_id, max_messages),
            )


def load_chat_messages(session_id: str, limit: int = 8) -> list[dict[str, str]]:
    """Load the latest `limit` chat messages for a session."""
    try:
        validated = SessionInput(session_id=session_id)
    except ValidationError:
        return []

    with closing(_open_conn()) as conn:
        rows = conn.execute(
            """
            SELECT role, content
            FROM chat_messages
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (validated.session_id, limit),
        ).fetchall()

    return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]


def clear_chat_messages(session_id: str) -> None:
    """Clear persisted chat messages for a session."""
    try:
        validated = SessionInput(session_id=session_id)
    except ValidationError:
        return

    with closing(_open_conn()) as conn:
        with conn:
            conn.execute(
                "DELETE FROM chat_messages WHERE session_id = ?",
                (validated.session_id,),
            )
