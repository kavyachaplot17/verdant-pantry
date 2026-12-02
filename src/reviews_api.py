"""SQLite rating and review-count aggregation helpers for Verdant Pantry."""

from contextlib import closing
import os
import sqlite3
from typing import Any

_DEFAULT_DB_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "resources", "store.db")
)
DB_PATH = os.getenv("DB_PATH", _DEFAULT_DB_PATH)


def _open_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_product_rating(product_id: int) -> dict[str, Any]:
    """Return rounded average rating and review count for a single product ID."""
    if not isinstance(product_id, int) or product_id <= 0:
        return {"product_id": product_id, "average_rating": 0.0, "review_count": 0}

    try:
        with closing(_open_connection()) as conn:
            row = conn.execute(
                """
                SELECT
                    COALESCE(AVG(rating), 0.0) AS avg_rating,
                    COUNT(*) AS review_count
                FROM reviews
                WHERE product_id = ?
                """,
                (product_id,),
            ).fetchone()
    except sqlite3.Error:
        return {"product_id": product_id, "average_rating": 0.0, "review_count": 0}

    avg_rating = round(float(row["avg_rating"]), 2) if row else 0.0
    review_count = int(row["review_count"]) if row else 0
    return {
        "product_id": product_id,
        "average_rating": avg_rating,
        "review_count": review_count,
    }


def get_ratings_for_products(product_ids: list[int]) -> list[dict[str, Any]]:
    """Batch-fetch rounded average ratings and review counts preserving input ID order."""
    if not product_ids:
        return []

    valid_ids = list(
        dict.fromkeys(pid for pid in product_ids if isinstance(pid, int) and pid > 0)
    )
    aggregates: dict[int, dict[str, Any]] = {}

    if valid_ids:
        placeholders = ", ".join("?" for _ in valid_ids)
        try:
            with closing(_open_connection()) as conn:
                rows = conn.execute(
                    f"""
                    SELECT
                        product_id,
                        COALESCE(AVG(rating), 0.0) AS avg_rating,
                        COUNT(*) AS review_count
                    FROM reviews
                    WHERE product_id IN ({placeholders})
                    GROUP BY product_id
                    """,
                    valid_ids,
                ).fetchall()
                for row in rows:
                    aggregates[int(row["product_id"])] = {
                        "average_rating": round(float(row["avg_rating"]), 2),
                        "review_count": int(row["review_count"]),
                    }
        except sqlite3.Error:
            aggregates = {}

    return [
        {
            "product_id": pid,
            "average_rating": aggregates.get(pid, {}).get("average_rating", 0.0),
            "review_count": aggregates.get(pid, {}).get("review_count", 0),
        }
        for pid in product_ids
    ]
