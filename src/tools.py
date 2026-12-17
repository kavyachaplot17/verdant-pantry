"""LangChain shopping tools and atomic checkout helpers for Verdant Pantry."""

from contextlib import closing
import json
import sqlite3
from typing import Any, Optional
import uuid

from langchain_core.tools import tool
from pydantic import ValidationError

from src import checkout
from src.catalog_lookup import normalize_text, resolve_product_match
from src.reviews_api import get_ratings_for_products
from src.schemas import (
    CartAddInput,
    DirectOrderInput,
    ProductSearchInput,
    format_validation_error,
)
import src.setup_db as setup_db

DB_PATH = setup_db.DB_PATH


def _open_connection() -> sqlite3.Connection:
    # Respect either tools.DB_PATH or setup_db.DB_PATH if tests override one of them.
    db_path = DB_PATH if DB_PATH != setup_db.DB_PATH and DB_PATH else setup_db.DB_PATH
    conn = sqlite3.connect(db_path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _to_tool_json(payload: Any) -> str:
    """Serialize any tool result to a non-empty JSON string for Groq tool messages."""
    return json.dumps(payload, ensure_ascii=False)


@tool
def search_products(
    keyword: Optional[str] = None,
    category: Optional[str] = None,
    max_price: Optional[float] = None,
    min_price: Optional[float] = None,
    organic_only: bool = False,
    min_rating: Optional[float] = None,
) -> str:
    """Search the Verdant Pantry catalog in INR with stock availability.

    Args:
        keyword: Product type or name term (e.g. "honey", "turmeric", "coffee").
            Do not include "organic" here; use `organic_only=True` instead.
        category: Exact aisle slug. One of: honey, oil, nuts, seeds, grains, tea,
            coffee, snacks, dairy-alt, spices, legumes, condiments, pasta, sweeteners.
        max_price: Maximum price in INR (inclusive).
        min_price: Minimum price in INR (inclusive).
        organic_only: True to restrict results to organic products.
        min_rating: Minimum average demo rating (0-5), inclusive.

    Returns:
        JSON string containing count and matching products sorted by highest rating
        then lowest price, including stock_quantity and in_stock status.
    """
    try:
        validated = ProductSearchInput(
            keyword=keyword,
            category=category,
            max_price=max_price,
            min_price=min_price,
            organic_only=organic_only,
            min_rating=min_rating,
        )
    except ValidationError as exc:
        err_payload = format_validation_error(exc)
        return _to_tool_json(
            {"count": 0, "products": [], "message": err_payload["error"], **err_payload}
        )

    try:
        clauses: list[str] = []
        params: list[Any] = []

        if validated.category and validated.category.strip():
            clauses.append("LOWER(category) = LOWER(?)")
            params.append(validated.category.strip())
        if validated.max_price is not None:
            clauses.append("price <= ?")
            params.append(float(validated.max_price))
        if validated.min_price is not None:
            clauses.append("price >= ?")
            params.append(float(validated.min_price))
        if validated.organic_only:
            clauses.append("is_organic = 1")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = (
            "SELECT id, name, category, price, description, is_organic, stock_quantity "
            f"FROM products {where_sql}"
        )

        with closing(_open_connection()) as conn:
            candidates = [dict(row) for row in conn.execute(query, params).fetchall()]

        if validated.keyword and validated.keyword.strip():
            kw_norm = normalize_text(validated.keyword)
            kw_tokens = set(kw_norm.split())
            filtered_candidates: list[dict[str, Any]] = []
            for row in candidates:
                name_norm = normalize_text(row["name"])
                cat_norm = normalize_text(row["category"] or "")
                haystack_tokens = set(name_norm.split()) | set(cat_norm.split())
                if (
                    kw_norm in name_norm
                    or kw_norm in cat_norm
                    or (kw_tokens and kw_tokens.issubset(haystack_tokens))
                ):
                    filtered_candidates.append(row)
            candidates = filtered_candidates

        if not candidates:
            return _to_tool_json(
                {
                    "count": 0,
                    "products": [],
                    "message": "No matching products found for the requested filters.",
                }
            )

        ratings_by_id = {
            entry["product_id"]: entry
            for entry in get_ratings_for_products([item["id"] for item in candidates])
        }

        matched: list[dict[str, Any]] = []
        for item in candidates:
            rating_info = ratings_by_id.get(item["id"], {})
            avg_rating = float(rating_info.get("average_rating", 0.0))
            rev_count = int(rating_info.get("review_count", 0))

            if validated.min_rating is not None and avg_rating < float(validated.min_rating):
                continue

            stock = int(item.get("stock_quantity", 0))
            matched.append(
                {
                    "id": int(item["id"]),
                    "name": item["name"],
                    "category": item["category"],
                    "price": float(item["price"]),
                    "description": item["description"],
                    "is_organic": bool(item["is_organic"]),
                    "stock_quantity": stock,
                    "in_stock": stock > 0,
                    "average_rating": avg_rating,
                    "review_count": rev_count,
                }
            )

        if not matched:
            return _to_tool_json(
                {
                    "count": 0,
                    "products": [],
                    "message": "No matching products met the minimum rating filter.",
                }
            )

        matched.sort(key=lambda item: (-item["average_rating"], item["price"], item["id"]))
        return _to_tool_json({"count": len(matched), "products": matched})
    except sqlite3.Error as exc:
        return _to_tool_json(
            {
                "count": 0,
                "products": [],
                "error": f"Unable to search products: {exc}",
            }
        )
    except Exception as exc:
        return _to_tool_json(
            {
                "count": 0,
                "products": [],
                "error": f"Unexpected search error: {exc}",
            }
        )


@tool
def add_to_cart(
    product_id: Optional[int] = None,
    product_name: Optional[str] = None,
    quantity: int = 1,
    session_id: str = "default-session",
) -> str:
    """Add 1 to 20 units of a product to the active shopping cart.

    Provide either `product_id` (preferred if known) or `product_name` (exact,
    partial, or natural-language name to resolve against SQLite).
    Does NOT accept prices or discounts; prices are fetched from SQLite.
    """
    try:
        validated = CartAddInput(
            session_id=session_id,
            product_id=product_id,
            product_name=product_name,
            quantity=quantity,
        )
    except ValidationError as exc:
        return _to_tool_json(format_validation_error(exc))

    resolved_id = validated.product_id
    if resolved_id is None and validated.product_name:
        db_path = DB_PATH if DB_PATH != setup_db.DB_PATH and DB_PATH else setup_db.DB_PATH
        resolution = resolve_product_match(validated.product_name, db_path=db_path)
        status = resolution["status"]
        if status in {"exact", "unique_match"}:
            resolved_id = resolution["product"]["id"]
        elif status == "ambiguous":
            return _to_tool_json(
                {
                    "success": False,
                    "ambiguous": True,
                    "error": resolution["message"],
                    "candidates": resolution["candidates"],
                }
            )
        else:
            return _to_tool_json(
                {
                    "success": False,
                    "not_found": True,
                    "error": resolution["message"],
                    "alternatives": resolution.get("alternatives", []),
                }
            )

    result = checkout.add_to_cart(validated.session_id, int(resolved_id), validated.quantity)
    if result.get("success"):
        added_item = next(
            (i for i in result.get("items", []) if i["product_id"] == int(resolved_id)),
            None,
        )
        if added_item:
            result["resolved_product"] = {
                "id": added_item["product_id"],
                "name": added_item["product_name"],
                "unit_price": added_item["unit_price"],
                "quantity_added": validated.quantity,
            }
    return _to_tool_json(result)


@tool
def view_cart(session_id: str = "default-session") -> str:
    """View all items, quantities, authoritative INR prices, and total in the current cart."""
    return _to_tool_json(checkout.get_cart(session_id))


@tool
def update_cart_item(
    product_id: int,
    quantity: int,
    session_id: str = "default-session",
) -> str:
    """Update quantity (1-20) for an item in the cart, or pass quantity=0 to remove it."""
    return _to_tool_json(checkout.update_cart_item(session_id, product_id, quantity))


@tool
def preview_order(session_id: str = "default-session") -> str:
    """Generate a non-destructive order preview from the current cart.

    Checks stock availability and calculates authoritative INR subtotals and total.
    Does NOT deduct stock and does NOT place an order; the user must click
    'Confirm Purchase' in the UI to execute checkout.
    """
    return _to_tool_json(checkout.preview_order(session_id))


@tool
def place_order(
    product_ids: list[int],
    session_id: str = "direct-session",
    idempotency_key: Optional[str] = None,
) -> str:
    """Atomically place an order for product IDs (direct backend helper, not exposed to LLM)."""
    try:
        validated = DirectOrderInput(
            product_ids=product_ids,
            session_id=session_id,
            idempotency_key=idempotency_key,
        )
    except ValidationError as exc:
        return _to_tool_json(format_validation_error(exc))

    idem_key = validated.idempotency_key or str(uuid.uuid4())
    db_path = DB_PATH if DB_PATH != setup_db.DB_PATH and DB_PATH else setup_db.DB_PATH
    conn: Optional[sqlite3.Connection] = None

    try:
        conn = sqlite3.connect(db_path, isolation_level=None, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")

        existing = conn.execute(
            "SELECT id, session_id, idempotency_key, total_amount, status, created_at FROM orders WHERE idempotency_key = ?",
            (idem_key,),
        ).fetchone()
        if existing is not None:
            items = [
                dict(r)
                for r in conn.execute(
                    "SELECT id, order_id, product_id, product_name, unit_price, quantity, subtotal FROM order_items WHERE order_id = ?",
                    (existing["id"],),
                ).fetchall()
            ]
            conn.execute("ROLLBACK")
            return _to_tool_json(
                {
                    "success": True,
                    "idempotent_replay": True,
                    "orders": items,
                    "order": {**dict(existing), "items": items},
                    "total": float(existing["total_amount"]),
                }
            )

        conn.execute(
            "INSERT INTO sessions (session_id) VALUES (?) ON CONFLICT(session_id) DO UPDATE SET updated_at = datetime('now')",
            (validated.session_id,),
        )

        # Group repeated product IDs into quantities while validating stock & price from SQLite.
        qty_by_pid: dict[int, int] = {}
        for pid in validated.product_ids:
            qty_by_pid[pid] = qty_by_pid.get(pid, 0) + 1

        unique_ids = list(qty_by_pid.keys())
        placeholders = ", ".join("?" for _ in unique_ids)
        rows = conn.execute(
            f"SELECT id, name, price, stock_quantity FROM products WHERE id IN ({placeholders})",
            unique_ids,
        ).fetchall()
        products_by_id = {int(r["id"]): r for r in rows}

        missing = [pid for pid in unique_ids if pid not in products_by_id]
        if missing:
            conn.execute("ROLLBACK")
            return _to_tool_json(
                {
                    "success": False,
                    "error": f"No product with id {missing[0]}. Nothing was ordered.",
                }
            )

        lines: list[dict[str, Any]] = []
        for pid, qty in qty_by_pid.items():
            if qty > 20:
                conn.execute("ROLLBACK")
                return _to_tool_json(
                    {
                        "success": False,
                        "error": f"Quantity {qty} exceeds max 20 units per item.",
                    }
                )
            prod = products_by_id[pid]
            if int(prod["stock_quantity"]) < qty:
                conn.execute("ROLLBACK")
                return _to_tool_json(
                    {
                        "success": False,
                        "error": f"Insufficient stock for {prod['name']}: requested {qty}, available {prod['stock_quantity']}.",
                    }
                )
            unit_price = float(prod["price"])
            lines.append(
                {
                    "product_id": pid,
                    "product_name": prod["name"],
                    "unit_price": unit_price,
                    "quantity": qty,
                    "subtotal": round(unit_price * qty, 2),
                }
            )

        total_inr = round(sum(line["subtotal"] for line in lines), 2)

        for line in lines:
            cur = conn.execute(
                "UPDATE products SET stock_quantity = stock_quantity - ? WHERE id = ? AND stock_quantity >= ?",
                (line["quantity"], line["product_id"], line["quantity"]),
            )
            if cur.rowcount != 1:
                conn.execute("ROLLBACK")
                return _to_tool_json(
                    {"success": False, "error": f"Concurrent stock conflict for {line['product_name']}."}
                )

        ord_cur = conn.execute(
            "INSERT INTO orders (session_id, idempotency_key, total_amount, status) VALUES (?, ?, ?, 'confirmed')",
            (validated.session_id, idem_key, total_inr),
        )
        order_id = int(ord_cur.lastrowid)

        created_items: list[dict[str, Any]] = []
        for line in lines:
            item_cur = conn.execute(
                "INSERT INTO order_items (order_id, product_id, product_name, unit_price, quantity, subtotal) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    order_id,
                    line["product_id"],
                    line["product_name"],
                    line["unit_price"],
                    line["quantity"],
                    line["subtotal"],
                ),
            )
            created_items.append(
                dict(
                    conn.execute(
                        "SELECT id, order_id, product_id, product_name, unit_price, quantity, subtotal FROM order_items WHERE id = ?",
                        (item_cur.lastrowid,),
                    ).fetchone()
                )
            )

        conn.execute("COMMIT")
        order_row = dict(
            conn.execute(
                "SELECT id, session_id, idempotency_key, total_amount, status, created_at FROM orders WHERE id = ?",
                (order_id,),
            ).fetchone()
        )
        return _to_tool_json(
            {
                "success": True,
                "idempotent_replay": False,
                "orders": created_items,
                "order": {**order_row, "items": created_items},
                "total": total_inr,
            }
        )
    except sqlite3.Error as exc:
        if conn is not None:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
        return _to_tool_json({"success": False, "error": f"Database error while placing order: {exc}"})
    finally:
        if conn is not None:
            conn.close()


# Human-in-the-loop toolset exposed to the LangChain agent (no direct checkout bypass).
TOOLS = [search_products, add_to_cart, view_cart, update_cart_item, preview_order]
