"""Idempotent SQLite database initializer for Verdant Pantry."""

from contextlib import closing
import os
import sqlite3

from src.catalog_seed import get_seed_products, get_seed_reviews

DB_PATH = os.getenv(
    "DB_PATH", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "resources", "store.db"))
)


def create_database() -> None:
    """Create tables if needed and idempotently upsert catalog products and demo notes.

    Preserves all existing rows in the `orders` table without modification or deletion.
    """
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT,
                price REAL,
                description TEXT,
                is_organic INTEGER DEFAULT 0
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER,
                rating REAL,
                reviewer_name TEXT,
                review_text TEXT,
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                price REAL NOT NULL,
                ordered_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        """)

        products = get_seed_products()
        cursor.executemany(
            """
            INSERT INTO products (id, name, category, price, description, is_organic)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                category = excluded.category,
                price = excluded.price,
                description = excluded.description,
                is_organic = excluded.is_organic
            """,
            products,
        )

        reviews = get_seed_reviews()
        cursor.executemany(
            """
            INSERT INTO reviews (id, product_id, rating, reviewer_name, review_text)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                product_id = excluded.product_id,
                rating = excluded.rating,
                reviewer_name = excluded.reviewer_name,
                review_text = excluded.review_text
            """,
            reviews,
        )
        # Remove any stale demo review rows beyond seeded IDs (orders only references products).
        cursor.execute("DELETE FROM reviews WHERE id > ?", (len(reviews),))

        conn.commit()
    print(f"Database created at: {DB_PATH}")


if __name__ == "__main__":
    create_database()
