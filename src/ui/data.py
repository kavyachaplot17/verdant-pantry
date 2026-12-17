"""Read-only SQLite data helpers and INR formatter for the Verdant Pantry UI."""

from contextlib import closing
import sqlite3
from typing import Any

from src.agent import ensure_database
from src.reviews_api import get_ratings_for_products, is_demo_mode
import src.setup_db as setup_db

DB_PATH = setup_db.DB_PATH


def format_inr(amount: float) -> str:
    """Format a numeric INR price cleanly with the Rupee symbol."""
    return f"₹{float(amount):,.2f}"


def _connect() -> sqlite3.Connection:
    ensure_database()
    db_path = DB_PATH if DB_PATH != setup_db.DB_PATH and DB_PATH else setup_db.DB_PATH
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_store_summary(include_sample: bool | None = None) -> dict[str, Any]:
    """Return live catalog, review, and order counts from store.db."""
    show_sample = is_demo_mode() if include_sample is None else bool(include_sample)
    rev_sql = (
        "SELECT COUNT(*) FROM reviews"
        if show_sample
        else "SELECT COUNT(*) FROM reviews WHERE COALESCE(is_sample, 0) = 0"
    )
    with closing(_connect()) as conn:
        total_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        organic_products = conn.execute(
            "SELECT COUNT(*) FROM products WHERE is_organic = 1"
        ).fetchone()[0]
        review_count = conn.execute(rev_sql).fetchone()[0]
        order_row = conn.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(total_amount), 0.0) AS total FROM orders"
        ).fetchone()
        categories = [
            {"category": row["category"], "count": row["cnt"]}
            for row in conn.execute(
                "SELECT category, COUNT(*) AS cnt FROM products GROUP BY category ORDER BY cnt DESC, category ASC"
            ).fetchall()
        ]

    return {
        "total_products": total_products,
        "organic_products": organic_products,
        "category_count": len(categories),
        "review_count": review_count,
        "order_count": order_row["cnt"],
        "orders_total": round(float(order_row["total"]), 2),
        "categories": categories,
    }


def get_featured_products(limit: int = 3) -> list[dict[str, Any]]:
    """Return top-rated in-stock organic products directly from SQLite."""
    with closing(_connect()) as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, name, category, price, description, is_organic, stock_quantity
                FROM products
                WHERE is_organic = 1 AND stock_quantity > 0
                """
            ).fetchall()
        ]

    ratings = {
        r["product_id"]: r for r in get_ratings_for_products([p["id"] for p in rows])
    }
    for p in rows:
        rating_info = ratings.get(p["id"], {})
        p["is_organic"] = bool(p["is_organic"])
        p["average_rating"] = rating_info.get("average_rating", 0.0)
        p["review_count"] = rating_info.get("review_count", 0)
        p["rating_distribution"] = rating_info.get(
            "distribution", {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        )

    rows.sort(key=lambda p: (-p["average_rating"], p["price"]))
    return rows[:limit]


def get_recent_orders(limit: int = 5) -> list[dict[str, Any]]:
    """Return the most recent orders persisted in store.db with item summary."""
    with closing(_connect()) as conn:
        order_rows = conn.execute(
            """
            SELECT o.id, o.total_amount, o.status, o.created_at
            FROM orders o
            ORDER BY o.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

        results: list[dict[str, Any]] = []
        for o in order_rows:
            items = conn.execute(
                "SELECT product_name, quantity FROM order_items WHERE order_id = ? ORDER BY id ASC",
                (o["id"],),
            ).fetchall()
            if len(items) == 1:
                qty = int(items[0]["quantity"])
                summary_name = (
                    items[0]["product_name"]
                    if qty == 1
                    else f"{items[0]['product_name']} (x{qty})"
                )
            elif len(items) > 1:
                total_units = sum(int(i["quantity"]) for i in items)
                summary_name = f"{items[0]['product_name']} + {len(items) - 1} more ({total_units} items)"
            else:
                summary_name = "Order"
            results.append(
                {
                    "id": int(o["id"]),
                    "product_name": summary_name,
                    "price": float(o["total_amount"]),
                    "ordered_at": o["created_at"],
                }
            )
    return results


def get_all_orders() -> list[dict[str, Any]]:
    """Return all orders in reverse chronological order with line items and product metadata."""
    with closing(_connect()) as conn:
        order_rows = conn.execute(
            """
            SELECT id, session_id, idempotency_key, total_amount, status, created_at
            FROM orders
            ORDER BY id DESC
            """
        ).fetchall()

        order_ids = [int(r["id"]) for r in order_rows]
        items_by_order: dict[int, list[dict[str, Any]]] = {oid: [] for oid in order_ids}
        if order_ids:
            placeholders = ", ".join("?" for _ in order_ids)
            item_rows = conn.execute(
                f"""
                SELECT
                    oi.id,
                    oi.order_id,
                    oi.product_id,
                    oi.product_name,
                    oi.unit_price,
                    oi.quantity,
                    oi.subtotal,
                    p.category,
                    COALESCE(p.is_organic, 0) AS is_organic
                FROM order_items oi
                LEFT JOIN products p ON p.id = oi.product_id
                WHERE oi.order_id IN ({placeholders})
                ORDER BY oi.id ASC
                """,
                order_ids,
            ).fetchall()
            for item in item_rows:
                entry = dict(item)
                entry["unit_price"] = float(entry["unit_price"])
                entry["subtotal"] = float(entry["subtotal"])
                entry["quantity"] = int(entry["quantity"])
                entry["is_organic"] = bool(entry["is_organic"])
                items_by_order[int(item["order_id"])].append(entry)

    orders: list[dict[str, Any]] = []
    for row in order_rows:
        oid = int(row["id"])
        orders.append(
            {
                "id": oid,
                "session_id": row["session_id"],
                "idempotency_key": row["idempotency_key"],
                "total_amount": float(row["total_amount"]),
                "status": row["status"],
                "ordered_at": row["created_at"],
                "items": items_by_order.get(oid, []),
            }
        )
    return orders


def get_catalog_bounds() -> dict[str, Any]:
    """Return available categories and min/max price bounds from store.db."""
    with closing(_connect()) as conn:
        categories = [
            row["category"]
            for row in conn.execute(
                "SELECT DISTINCT category FROM products WHERE category IS NOT NULL ORDER BY category ASC"
            ).fetchall()
        ]
        bounds = conn.execute(
            "SELECT COALESCE(MIN(price), 0.0) AS min_p, COALESCE(MAX(price), 100.0) AS max_p FROM products"
        ).fetchone()

    return {
        "categories": categories,
        "min_price": float(bounds["min_p"]),
        "max_price": float(bounds["max_p"]),
    }


def get_catalog_products(
    search_text: str | None = None,
    category: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    organic_only: bool = False,
    min_rating: float | None = None,
    sort_by: str = "rating_desc",
) -> list[dict[str, Any]]:
    """Query products from SQLite with filters, stock, aggregated ratings, and sorting."""
    sql = (
        "SELECT id, name, category, price, description, is_organic, stock_quantity "
        "FROM products WHERE 1=1"
    )
    params: list[Any] = []

    if search_text and search_text.strip():
        q = f"%{search_text.strip()}%"
        sql += " AND (name LIKE ? OR category LIKE ? OR description LIKE ?)"
        params.extend([q, q, q])
    if category and category != "All":
        sql += " AND LOWER(category) = LOWER(?)"
        params.append(category)
    if min_price is not None:
        sql += " AND price >= ?"
        params.append(float(min_price))
    if max_price is not None:
        sql += " AND price <= ?"
        params.append(float(max_price))
    if organic_only:
        sql += " AND is_organic = 1"

    with closing(_connect()) as conn:
        products = [dict(r) for r in conn.execute(sql, params).fetchall()]

    ratings = {
        r["product_id"]: r
        for r in get_ratings_for_products([p["id"] for p in products])
    }
    results: list[dict[str, Any]] = []
    for p in products:
        rating_info = ratings.get(p["id"], {})
        p["is_organic"] = bool(p["is_organic"])
        p["stock_quantity"] = int(p.get("stock_quantity", 0))
        p["average_rating"] = float(rating_info.get("average_rating", 0.0))
        p["review_count"] = int(rating_info.get("review_count", 0))
        p["rating_distribution"] = rating_info.get(
            "distribution", {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        )
        if min_rating is None or min_rating <= 0 or p["average_rating"] >= float(min_rating):
            results.append(p)

    sort_keys = {
        "rating_desc": lambda p: (-p["average_rating"], p["price"], p["name"].lower()),
        "price_asc": lambda p: (p["price"], -p["average_rating"], p["name"].lower()),
        "price_desc": lambda p: (-p["price"], -p["average_rating"], p["name"].lower()),
        "name_asc": lambda p: (p["name"].lower(),),
    }
    results.sort(key=sort_keys.get(sort_by, sort_keys["rating_desc"]))
    return results


def get_reviews_for_products(
    product_ids: list[int], include_sample: bool | None = None
) -> dict[int, list[dict[str, Any]]]:
    """Batch-fetch customer reviews (and demo fixtures in demo mode) grouped by product_id."""
    if not product_ids:
        return {}

    placeholders = ",".join("?" * len(product_ids))
    show_sample = is_demo_mode() if include_sample is None else bool(include_sample)
    sample_filter = "" if show_sample else " AND COALESCE(is_sample, 0) = 0"
    with closing(_connect()) as conn:
        rows = conn.execute(
            f"""
            SELECT
                id,
                product_id,
                session_id,
                rating,
                reviewer_name,
                review_text,
                COALESCE(is_sample, 0) AS is_sample,
                COALESCE(is_verified_purchase, 0) AS is_verified_purchase,
                created_at,
                updated_at
            FROM reviews
            WHERE product_id IN ({placeholders}){sample_filter}
            ORDER BY COALESCE(is_sample, 0) ASC, id DESC
            """,
            product_ids,
        ).fetchall()

    grouped: dict[int, list[dict[str, Any]]] = {pid: [] for pid in product_ids}
    for row in rows:
        item = dict(row)
        item["is_sample"] = bool(item["is_sample"])
        item["is_verified_purchase"] = bool(item["is_verified_purchase"])
        grouped.setdefault(item["product_id"], []).append(item)
    return grouped
