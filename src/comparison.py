"""Deterministic SQLite product detail and comparison helper (LLM-independent)."""

from contextlib import closing
import os
import re
import sqlite3
from typing import Any

from src.reviews_api import get_product_rating, get_ratings_for_products
import src.setup_db as setup_db

_DEFAULT_DB_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "resources", "store.db")
)
DB_PATH = os.getenv("DB_PATH", _DEFAULT_DB_PATH)

_COMPARISON_HINTS = (
    "compare",
    "comparison",
    "similar",
    "tell me more",
    "details",
    "more about",
    "alternatives",
    "alternative",
    "vs",
)
_ORDER_HINTS = ("add to cart", "buy ", "order ", "purchase ", "checkout", "remove ", "preview order")


def _resolve_db_path() -> str:
    return DB_PATH if DB_PATH != setup_db.DB_PATH and DB_PATH else setup_db.DB_PATH


def _open_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(_resolve_db_path(), timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def extract_product_id_for_comparison(prompt: str) -> int | None:
    """Return a target product_id when `prompt` asks for product details or comparison."""
    text = (prompt or "").strip()
    if not text:
        return None
    lower = text.lower()
    if any(tok in lower for tok in _ORDER_HINTS):
        return None
    if not any(tok in lower for tok in _COMPARISON_HINTS):
        return None

    id_match = re.search(r"(?:\bID\s*#?|\bproduct\s*#?|#)\s*(\d+)\b", text, re.IGNORECASE)
    if id_match:
        pid = int(id_match.group(1))
        if pid > 0:
            return pid

    try:
        with closing(_open_connection()) as conn:
            rows = conn.execute("SELECT id, name FROM products").fetchall()
    except sqlite3.Error:
        return None

    matches = [
        (len(str(row["name"])), int(row["id"]))
        for row in rows
        if str(row["name"]).lower() in lower
    ]
    if not matches:
        return None
    matches.sort(reverse=True)
    return matches[0][1]


def build_product_comparison(product_id: int, limit: int = 4) -> dict[str, Any] | None:
    """Retrieve a product and similar pantry items from SQLite without using an LLM."""
    if not isinstance(product_id, int) or isinstance(product_id, bool) or product_id <= 0:
        return None

    try:
        with closing(_open_connection()) as conn:
            target_row = conn.execute(
                """
                SELECT id, name, category, price, description, is_organic, stock_quantity
                FROM products
                WHERE id = ?
                """,
                (product_id,),
            ).fetchone()
            if target_row is None:
                return None

            similar_rows = conn.execute(
                """
                SELECT id, name, category, price, description, is_organic, stock_quantity
                FROM products
                WHERE category = ? AND id != ?
                ORDER BY
                    (is_organic = ?) DESC,
                    ABS(price - ?) ASC,
                    id ASC
                LIMIT ?
                """,
                (
                    target_row["category"],
                    product_id,
                    int(target_row["is_organic"]),
                    float(target_row["price"]),
                    max(1, int(limit)),
                ),
            ).fetchall()
    except sqlite3.Error:
        return None

    all_ids = [product_id] + [int(r["id"]) for r in similar_rows]
    ratings_map = {r["product_id"]: r for r in get_ratings_for_products(all_ids)}
    target_rating = ratings_map.get(product_id) or get_product_rating(product_id)

    def _serialize(row: sqlite3.Row, rating_info: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "category": str(row["category"] or "Uncategorized"),
            "price": round(float(row["price"]), 2),
            "description": str(row["description"] or ""),
            "is_organic": bool(row["is_organic"]),
            "stock_quantity": int(row["stock_quantity"]),
            "average_rating": float(rating_info.get("average_rating", 0.0)),
            "review_count": int(rating_info.get("review_count", 0)),
        }

    target = _serialize(target_row, target_rating)
    similar = [
        _serialize(r, ratings_map.get(int(r["id"]), {}))
        for r in similar_rows
    ]
    return {"product": target, "similar": similar}


def _format_rating(item: dict[str, Any]) -> str:
    cnt = int(item.get("review_count", 0))
    if cnt <= 0:
        return "No reviews yet"
    word = "review" if cnt == 1 else "reviews"
    return f"★ {item['average_rating']:.1f} ({cnt} {word})"


def format_comparison_markdown(comparison: dict[str, Any], note: str | None = None) -> str:
    """Format a structured Markdown overview and comparison table from SQLite data."""
    p = comparison["product"]
    similar = comparison.get("similar", [])
    organic_label = "Organic" if p["is_organic"] else "Conventional"
    stock_label = f"In stock ({p['stock_quantity']})" if p["stock_quantity"] > 0 else "Out of stock"

    lines = [
        f"### {p['name']} (`#{p['id']:02d}`)",
        f"- **Category:** {p['category']}  |  **Type:** {organic_label}",
        f"- **Price:** ₹{p['price']:,.2f}  |  **Availability:** {stock_label}",
        f"- **Rating:** {_format_rating(p)}",
    ]
    if p["description"]:
        lines.append(f"- **Details:** {p['description']}")

    if similar:
        lines.append("")
        lines.append(f"#### Similar items in `{p['category']}`")
        lines.append("| ID | Product | Price (₹) | Difference | Type | Stock | Rating |")
        lines.append("|---:|---|---:|---|---|---:|---|")
        for s in similar:
            diff = round(s["price"] - p["price"], 2)
            if abs(diff) < 0.01:
                diff_str = "Same price"
            elif diff < 0:
                diff_str = f"₹{abs(diff):,.2f} less"
            else:
                diff_str = f"₹{diff:,.2f} more"
            s_type = "Organic" if s["is_organic"] else "Conventional"
            s_stock = f"{s['stock_quantity']} left" if s["stock_quantity"] > 0 else "Out of stock"
            lines.append(
                f"| #{s['id']:02d} | {s['name']} | ₹{s['price']:,.2f} | {diff_str} | {s_type} | {s_stock} | {_format_rating(s)} |"
            )

    else:
        lines.append("")
        lines.append("_No similar items found in this category._")

    if note:
        lines.append("")
        lines.append(f"_{note}_")
    return "\n".join(lines)
