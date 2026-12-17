"""SQLite rating aggregation, verified purchase checks, and user review operations."""

from contextlib import closing
import os
import sqlite3
from typing import Any

from dotenv import load_dotenv
from pydantic import ValidationError

from src.schemas import ReviewSubmitInput, ReviewUpdateInput
import src.setup_db as setup_db

load_dotenv()

_DEFAULT_DB_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "resources", "store.db")
)
DB_PATH = os.getenv("DB_PATH", _DEFAULT_DB_PATH)


def _resolve_db_path() -> str:
    return DB_PATH if DB_PATH != setup_db.DB_PATH and DB_PATH else setup_db.DB_PATH


def _open_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(_resolve_db_path(), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _friendly_review_validation_error(exc: ValidationError) -> dict[str, Any]:
    """Convert Pydantic ValidationError into customer-friendly review validation messages."""
    messages: list[str] = []
    for err in exc.errors():
        loc = err.get("loc", ())
        field = str(loc[-1]) if loc else ""
        err_type = str(err.get("type", ""))
        if field == "review_text":
            if "too_short" in err_type:
                messages.append("Please write at least 10 characters about your experience.")
            elif "too_long" in err_type:
                messages.append("Please keep your review within 600 characters.")
            else:
                messages.append("Please enter a valid review between 10 and 600 characters.")
        elif field == "reviewer_name":
            messages.append("Please enter a display name between 2 and 40 characters.")
        elif field == "rating":
            messages.append("Please choose a rating between 1 and 5 stars.")
        else:
            messages.append("Please check your review details and try again.")
    deduped = list(dict.fromkeys(messages))
    return {"success": False, "error": " ".join(deduped)}


def _empty_distribution() -> dict[int, int]:
    return {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}


def is_demo_mode() -> bool:
    """Return True when illustrative demo reviews are shown alongside genuine reviews."""
    raw = os.getenv("VERDANT_DEMO_MODE")
    if raw is None or not raw.strip():
        return True
    normalized = raw.strip().lower()
    if normalized in ("1", "true", "yes", "on"):
        return True
    if normalized in ("0", "false", "no", "off"):
        return False
    raise ValueError(
        f"Invalid VERDANT_DEMO_MODE value: {raw!r}. Expected 'true' or 'false'."
    )


def get_product_rating(product_id: int, include_sample: bool | None = None) -> dict[str, Any]:
    """Return average rating, review count, and 1-5 star distribution for a product."""
    empty = {
        "product_id": product_id,
        "average_rating": 0.0,
        "review_count": 0,
        "distribution": _empty_distribution(),
    }
    if not isinstance(product_id, int) or isinstance(product_id, bool) or product_id <= 0:
        return empty

    show_sample = is_demo_mode() if include_sample is None else bool(include_sample)
    sample_filter = "" if show_sample else " AND COALESCE(is_sample, 0) = 0"
    try:
        with closing(_open_connection()) as conn:
            rows = conn.execute(
                f"""
                SELECT CAST(ROUND(rating) AS INTEGER) AS star, COUNT(*) AS cnt
                FROM reviews
                WHERE product_id = ?{sample_filter}
                GROUP BY star
                """,
                (product_id,),
            ).fetchall()
            agg = conn.execute(
                f"SELECT COALESCE(AVG(rating), 0.0) AS avg_r, COUNT(*) AS cnt FROM reviews WHERE product_id = ?{sample_filter}",
                (product_id,),
            ).fetchone()
    except sqlite3.Error:
        return empty

    dist = _empty_distribution()
    for row in rows:
        star = int(row["star"])
        if 1 <= star <= 5:
            dist[star] = int(row["cnt"])

    return {
        "product_id": product_id,
        "average_rating": round(float(agg["avg_r"]), 2) if agg else 0.0,
        "review_count": int(agg["cnt"]) if agg else 0,
        "distribution": dist,
    }


def get_ratings_for_products(
    product_ids: list[int], include_sample: bool | None = None
) -> list[dict[str, Any]]:
    """Batch-fetch average ratings, review counts, and 1-5 star distributions."""
    if not product_ids:
        return []

    valid_ids = list(
        dict.fromkeys(
            pid for pid in product_ids if isinstance(pid, int) and not isinstance(pid, bool) and pid > 0
        )
    )
    aggregates: dict[int, dict[str, Any]] = {}

    if valid_ids:
        placeholders = ", ".join("?" for _ in valid_ids)
        show_sample = is_demo_mode() if include_sample is None else bool(include_sample)
        sample_filter = "" if show_sample else " AND COALESCE(is_sample, 0) = 0"
        try:
            with closing(_open_connection()) as conn:
                rows = conn.execute(
                    f"""
                    SELECT
                        product_id,
                        COALESCE(AVG(rating), 0.0) AS avg_rating,
                        COUNT(*) AS review_count,
                        SUM(CASE WHEN ROUND(rating) = 1 THEN 1 ELSE 0 END) AS s1,
                        SUM(CASE WHEN ROUND(rating) = 2 THEN 1 ELSE 0 END) AS s2,
                        SUM(CASE WHEN ROUND(rating) = 3 THEN 1 ELSE 0 END) AS s3,
                        SUM(CASE WHEN ROUND(rating) = 4 THEN 1 ELSE 0 END) AS s4,
                        SUM(CASE WHEN ROUND(rating) = 5 THEN 1 ELSE 0 END) AS s5
                    FROM reviews
                    WHERE product_id IN ({placeholders}){sample_filter}
                    GROUP BY product_id
                    """,
                    valid_ids,
                ).fetchall()
                for row in rows:
                    aggregates[int(row["product_id"])] = {
                        "average_rating": round(float(row["avg_rating"]), 2),
                        "review_count": int(row["review_count"]),
                        "distribution": {
                            1: int(row["s1"] or 0),
                            2: int(row["s2"] or 0),
                            3: int(row["s3"] or 0),
                            4: int(row["s4"] or 0),
                            5: int(row["s5"] or 0),
                        },
                    }
        except sqlite3.Error:
            aggregates = {}

    return [
        {
            "product_id": pid,
            "average_rating": aggregates.get(pid, {}).get("average_rating", 0.0),
            "review_count": aggregates.get(pid, {}).get("review_count", 0),
            "distribution": aggregates.get(pid, {}).get("distribution", _empty_distribution()),
        }
        for pid in product_ids
    ]


def has_verified_purchase(session_id: str, product_id: int) -> bool:
    """Return True only when `session_id` has a confirmed order containing `product_id`."""
    if not session_id or not isinstance(product_id, int) or product_id <= 0:
        return False
    try:
        with closing(_open_connection()) as conn:
            row = conn.execute(
                """
                SELECT 1
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                WHERE o.session_id = ?
                  AND oi.product_id = ?
                  AND o.status = 'confirmed'
                LIMIT 1
                """,
                (session_id, product_id),
            ).fetchone()
        return row is not None
    except sqlite3.Error:
        return False


def submit_review(
    session_id: str,
    product_id: int,
    rating: int,
    review_text: str,
    reviewer_name: str = "Pantry Customer",
) -> dict[str, Any]:
    """Create a new user review for `product_id` scoped to `session_id`."""
    try:
        validated = ReviewSubmitInput(
            session_id=session_id,
            product_id=product_id,
            rating=rating,
            reviewer_name=reviewer_name,
            review_text=review_text,
        )
    except ValidationError as exc:
        return _friendly_review_validation_error(exc)

    try:
        with closing(_open_connection()) as conn:
            with conn:
                product = conn.execute(
                    "SELECT id FROM products WHERE id = ?",
                    (validated.product_id,),
                ).fetchone()
                if product is None:
                    return {
                        "success": False,
                        "error": f"No product found with ID {validated.product_id}.",
                    }

                existing = conn.execute(
                    """
                    SELECT id FROM reviews
                    WHERE product_id = ? AND session_id = ? AND is_sample = 0
                    """,
                    (validated.product_id, validated.session_id),
                ).fetchone()
                if existing is not None:
                    return {
                        "success": False,
                        "error": "You have already reviewed this product. Edit your existing review instead.",
                    }

                verified = has_verified_purchase(validated.session_id, validated.product_id)
                cur = conn.execute(
                    """
                    INSERT INTO reviews (
                        product_id, session_id, rating, reviewer_name, review_text,
                        is_sample, is_verified_purchase, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, 0, ?, datetime('now'))
                    """,
                    (
                        validated.product_id,
                        validated.session_id,
                        validated.rating,
                        validated.reviewer_name,
                        validated.review_text,
                        1 if verified else 0,
                    ),
                )
                row = conn.execute(
                    """
                    SELECT id, product_id, session_id, rating, reviewer_name, review_text,
                           is_sample, is_verified_purchase, created_at, updated_at
                    FROM reviews WHERE id = ?
                    """,
                    (cur.lastrowid,),
                ).fetchone()
        return {"success": True, "review": dict(row)}
    except sqlite3.IntegrityError:
        return {
            "success": False,
            "error": "You have already reviewed this product. Edit your existing review instead.",
        }
    except sqlite3.Error as exc:
        return {"success": False, "error": f"Database error saving review: {exc}"}


def update_review(
    review_id: int,
    session_id: str,
    product_id: int,
    rating: int,
    review_text: str,
    reviewer_name: str = "Pantry Customer",
) -> dict[str, Any]:
    """Update an existing user review only if owned by `session_id`."""
    try:
        validated = ReviewUpdateInput(
            review_id=review_id,
            session_id=session_id,
            product_id=product_id,
            rating=rating,
            reviewer_name=reviewer_name,
            review_text=review_text,
        )
    except ValidationError as exc:
        return _friendly_review_validation_error(exc)

    try:
        with closing(_open_connection()) as conn:
            with conn:
                existing = conn.execute(
                    """
                    SELECT id, product_id, session_id, is_sample
                    FROM reviews WHERE id = ?
                    """,
                    (validated.review_id,),
                ).fetchone()
                if existing is None or int(existing["is_sample"]) == 1:
                    return {"success": False, "error": "Review not found."}
                if existing["session_id"] != validated.session_id:
                    return {
                        "success": False,
                        "error": "You can only edit your own reviews.",
                    }
                if int(existing["product_id"]) != validated.product_id:
                    return {"success": False, "error": "Review does not match this product."}

                verified = has_verified_purchase(validated.session_id, validated.product_id)
                conn.execute(
                    """
                    UPDATE reviews
                    SET rating = ?,
                        reviewer_name = ?,
                        review_text = ?,
                        is_verified_purchase = ?,
                        updated_at = datetime('now')
                    WHERE id = ? AND session_id = ? AND is_sample = 0
                    """,
                    (
                        validated.rating,
                        validated.reviewer_name,
                        validated.review_text,
                        1 if verified else 0,
                        validated.review_id,
                        validated.session_id,
                    ),
                )
                row = conn.execute(
                    """
                    SELECT id, product_id, session_id, rating, reviewer_name, review_text,
                           is_sample, is_verified_purchase, created_at, updated_at
                    FROM reviews WHERE id = ?
                    """,
                    (validated.review_id,),
                ).fetchone()
        return {"success": True, "review": dict(row)}
    except sqlite3.Error as exc:
        return {"success": False, "error": f"Database error updating review: {exc}"}
