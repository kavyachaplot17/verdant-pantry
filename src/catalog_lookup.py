"""Deterministic SQLite product resolution for natural-language catalog queries."""

from contextlib import closing
import re
import sqlite3
from typing import Any

import src.setup_db as setup_db

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_INT_ID_RE = re.compile(r"^(?:product\s*#?\s*|#)?(\d+)$", re.I)


def normalize_text(text: str) -> str:
    """Lowercase and collapse punctuation/whitespace into single spaces."""
    return _NON_ALNUM_RE.sub(" ", text.lower()).strip()


def _tokenize(text: str) -> list[str]:
    norm = normalize_text(text)
    return [tok for tok in norm.split() if tok]


def _serialize_candidate(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "name": row["name"],
        "category": row["category"],
        "price": float(row["price"]),
        "description": row["description"],
        "is_organic": bool(row["is_organic"]),
        "stock_quantity": int(row["stock_quantity"]),
    }


def resolve_product_match(query: str, db_path: str | None = None) -> dict[str, Any]:
    """Resolve a user product reference against SQLite without guessing on ambiguity.

    Resolution tiers:
    1. Explicit numeric product ID (e.g. "143", "#143", "product 143").
    2. Exact normalized product name match.
    3. Normalized substring match against product name.
    4. All query tokens present in normalized product name.
    5. Token overlap across name/category/description for helpful alternatives.
    """
    raw = (query or "").strip()
    if not raw:
        return {
            "status": "not_found",
            "message": "Product name or ID cannot be empty.",
            "alternatives": [],
        }

    target_db = db_path or setup_db.DB_PATH
    with closing(sqlite3.connect(target_db, timeout=10.0)) as conn:
        conn.row_factory = sqlite3.Row

        id_match = _INT_ID_RE.match(raw)
        if id_match:
            pid = int(id_match.group(1))
            row = conn.execute(
                "SELECT id, name, category, price, description, is_organic, stock_quantity FROM products WHERE id = ?",
                (pid,),
            ).fetchone()
            if row is not None:
                return {"status": "exact", "product": _serialize_candidate(row)}
            return {
                "status": "not_found",
                "message": f"No product found with ID {pid}.",
                "alternatives": [],
            }

        rows = conn.execute(
            "SELECT id, name, category, price, description, is_organic, stock_quantity FROM products ORDER BY id ASC"
        ).fetchall()

    norm_query = normalize_text(raw)
    query_tokens = _tokenize(raw)
    if not norm_query or not query_tokens:
        return {
            "status": "not_found",
            "message": "Could not parse a product name from the query.",
            "alternatives": [],
        }

    # Tier 2: Exact normalized name match
    exact_matches = [
        _serialize_candidate(r) for r in rows if normalize_text(r["name"]) == norm_query
    ]
    if len(exact_matches) == 1:
        return {"status": "exact", "product": exact_matches[0]}
    if len(exact_matches) > 1:
        return {
            "status": "ambiguous",
            "message": f"Multiple products matched '{raw}'. Please choose one.",
            "candidates": exact_matches[:6],
        }

    # Tier 3: Normalized substring match in product name
    substr_matches = [
        _serialize_candidate(r) for r in rows if norm_query in normalize_text(r["name"])
    ]
    if len(substr_matches) == 1:
        return {"status": "unique_match", "product": substr_matches[0]}
    if len(substr_matches) > 1:
        return {
            "status": "ambiguous",
            "message": f"Multiple products matched '{raw}'. Please choose one.",
            "candidates": substr_matches[:6],
        }

    # Tier 4: All query tokens present in normalized product name
    q_set = set(query_tokens)
    token_name_matches = [
        _serialize_candidate(r)
        for r in rows
        if q_set.issubset(set(_tokenize(r["name"])))
    ]
    if len(token_name_matches) == 1:
        return {"status": "unique_match", "product": token_name_matches[0]}
    if len(token_name_matches) > 1:
        return {
            "status": "ambiguous",
            "message": f"Multiple products matched '{raw}'. Please choose one.",
            "candidates": token_name_matches[:6],
        }

    # Tier 5: Partial overlap for helpful alternatives
    scored: list[tuple[int, dict[str, Any]]] = []
    for r in rows:
        name_tokens = set(_tokenize(r["name"]))
        cat_tokens = set(_tokenize(r["category"] or ""))
        desc_tokens = set(_tokenize(r["description"] or ""))
        score = (len(q_set & name_tokens) * 3) + (len(q_set & cat_tokens) * 2) + len(q_set & desc_tokens)
        if score > 0:
            scored.append((score, _serialize_candidate(r)))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    alternatives = [item for _, item in scored[:5]]
    return {
        "status": "not_found",
        "message": f"No product matching '{raw}' was found in the catalog.",
        "alternatives": alternatives,
    }
