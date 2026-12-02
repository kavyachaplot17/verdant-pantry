"""Read-only SQLite data helpers for the Verdant Pantry UI."""

from contextlib import closing
import sqlite3
from typing import Any

from src.agent import ensure_database
from src.reviews_api import get_ratings_for_products
from src.setup_db import DB_PATH


def format_inr(amount: float) -> str:
    """Format a numeric INR price cleanly with the Rupee symbol."""
    return f"₹{float(amount):,.2f}"


def _connect() -> sqlite3.Connection:
    ensure_database()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_store_summary() -> dict[str, Any]:
    """Return live catalog, review, and order counts from store.db."""
    with closing(_connect()) as conn:
        total_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        organic_products = conn.execute(
            "SELECT COUNT(*) FROM products WHERE is_organic = 1"
        ).fetchone()[0]
        review_count = conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
        order_row = conn.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(price), 0.0) AS total FROM orders"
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
    """Return top-rated organic products directly from SQLite for the pantry spotlight."""
    with closing(_connect()) as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                "SELECT id, name, category, price, description, is_organic FROM products WHERE is_organic = 1"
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

    rows.sort(key=lambda p: (-p["average_rating"], p["price"]))
    return rows[:limit]


def get_recent_orders(limit: int = 5) -> list[dict[str, Any]]:
    """Return the most recent orders persisted in store.db."""
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT id, product_id, product_name, price, ordered_at FROM orders ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_all_orders() -> list[dict[str, Any]]:
    """Return all orders in reverse chronological order with optional product metadata."""
    with closing(_connect()) as conn:
        rows = conn.execute(
            """
            SELECT
                o.id,
                o.product_id,
                o.product_name,
                o.price,
                o.ordered_at,
                p.category,
                COALESCE(p.is_organic, 0) AS is_organic
            FROM orders o
            LEFT JOIN products p ON p.id = o.product_id
            ORDER BY o.id DESC
            """
        ).fetchall()

    orders = []
    for row in rows:
        item = dict(row)
        item["price"] = float(item["price"])
        item["is_organic"] = bool(item["is_organic"])
        orders.append(item)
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
    """Query products from SQLite with filters, aggregated ratings, and sorting."""
    sql = "SELECT id, name, category, price, description, is_organic FROM products WHERE 1=1"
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
        p["average_rating"] = float(rating_info.get("average_rating", 0.0))
        p["review_count"] = int(rating_info.get("review_count", 0))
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


def get_reviews_for_products(product_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
    """Batch-fetch customer reviews from store.db grouped by product_id."""
    if not product_ids:
        return {}

    placeholders = ",".join("?" * len(product_ids))
    with closing(_connect()) as conn:
        rows = conn.execute(
            f"""
            SELECT id, product_id, rating, reviewer_name, review_text
            FROM reviews
            WHERE product_id IN ({placeholders})
            ORDER BY rating DESC, id ASC
            """,
            product_ids,
        ).fetchall()

    grouped: dict[int, list[dict[str, Any]]] = {pid: [] for pid in product_ids}
    for row in rows:
        grouped.setdefault(row["product_id"], []).append(dict(row))
    return grouped
