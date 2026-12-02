"""LangChain shopping tools for Verdant Pantry catalog search and order placement."""

from contextlib import closing
import json
import sqlite3
from typing import Any, Optional

from langchain_core.tools import tool

from src.reviews_api import get_ratings_for_products
from src.setup_db import DB_PATH


def _open_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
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
    """Search the Verdant Pantry catalog in INR.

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
        then lowest price, or a clear non-empty status/error message.
    """
    try:
        if min_price is not None and max_price is not None and float(min_price) > float(max_price):
            return _to_tool_json(
                {
                    "count": 0,
                    "products": [],
                    "message": "min_price cannot be greater than max_price.",
                }
            )
        if min_rating is not None and (float(min_rating) < 0 or float(min_rating) > 5):
            return _to_tool_json(
                {
                    "count": 0,
                    "products": [],
                    "message": "min_rating must be between 0 and 5.",
                }
            )

        clauses: list[str] = []
        params: list[Any] = []

        if keyword and keyword.strip():
            pattern = f"%{keyword.strip()}%"
            clauses.append("(name LIKE ? OR category LIKE ?)")
            params.extend([pattern, pattern])
        if category and category.strip():
            clauses.append("LOWER(category) = LOWER(?)")
            params.append(category.strip())
        if max_price is not None:
            clauses.append("price <= ?")
            params.append(float(max_price))
        if min_price is not None:
            clauses.append("price >= ?")
            params.append(float(min_price))
        if organic_only:
            clauses.append("is_organic = 1")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = (
            "SELECT id, name, category, price, description, is_organic "
            f"FROM products {where_sql}"
        )

        with closing(_open_connection()) as conn:
            candidates = [dict(row) for row in conn.execute(query, params).fetchall()]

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

            if min_rating is not None and avg_rating < float(min_rating):
                continue

            matched.append(
                {
                    "id": int(item["id"]),
                    "name": item["name"],
                    "category": item["category"],
                    "price": float(item["price"]),
                    "description": item["description"],
                    "is_organic": bool(item["is_organic"]),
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
    except (sqlite3.Error, ValueError, TypeError) as exc:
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
def place_order(product_ids: list[int]) -> str:
    """Place an atomic order for one or more products by their integer product IDs.

    Pass all requested product IDs in a single call. Rejects the entire request if
    any product ID is invalid or missing.
    """
    try:
        if not product_ids:
            return _to_tool_json({"success": False, "error": "No product IDs were provided."})

        normalized_ids: list[int] = []
        for pid in product_ids:
            if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
                return _to_tool_json(
                    {
                        "success": False,
                        "error": f"Invalid product ID: {pid}. Nothing was ordered.",
                    }
                )
            normalized_ids.append(pid)

        with closing(_open_connection()) as conn:
            with conn:
                unique_ids = list(dict.fromkeys(normalized_ids))
                placeholders = ", ".join("?" for _ in unique_ids)
                catalog_rows = conn.execute(
                    f"SELECT id, name, price FROM products WHERE id IN ({placeholders})",
                    unique_ids,
                ).fetchall()
                products_by_id = {int(row["id"]): row for row in catalog_rows}

                missing_ids = [pid for pid in normalized_ids if pid not in products_by_id]
                if missing_ids:
                    return _to_tool_json(
                        {
                            "success": False,
                            "error": f"No product with id {missing_ids[0]}. Nothing was ordered.",
                        }
                    )

                created_orders: list[dict[str, Any]] = []
                for pid in normalized_ids:
                    product = products_by_id[pid]
                    cursor = conn.execute(
                        "INSERT INTO orders (product_id, product_name, price) VALUES (?, ?, ?)",
                        (int(product["id"]), product["name"], float(product["price"])),
                    )
                    inserted = conn.execute(
                        "SELECT id, product_id, product_name, price, ordered_at FROM orders WHERE id = ?",
                        (cursor.lastrowid,),
                    ).fetchone()
                    created_orders.append(dict(inserted))

        total_inr = round(sum(float(order["price"]) for order in created_orders), 2)
        return _to_tool_json(
            {
                "success": True,
                "orders": created_orders,
                "total": total_inr,
            }
        )
    except sqlite3.Error as exc:
        return _to_tool_json(
            {"success": False, "error": f"Database error while placing order: {exc}"}
        )
    except Exception as exc:
        return _to_tool_json(
            {"success": False, "error": f"Unexpected error while placing order: {exc}"}
        )


TOOLS = [search_products, place_order]
