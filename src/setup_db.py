"""Idempotent SQLite database initializer and safe schema migration for Verdant Pantry."""

from contextlib import closing
import os
import sqlite3

from src.catalog_seed import get_seed_products, get_seed_reviews

DB_PATH = os.getenv(
    "DB_PATH",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "resources", "store.db")),
)

DEFAULT_INITIAL_STOCK = 25


def _table_exists(cursor: sqlite3.Cursor, table_name: str) -> bool:
    row = cursor.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _table_columns(cursor: sqlite3.Cursor, table_name: str) -> set[str]:
    return {
        row[1]
        for row in cursor.execute(f"PRAGMA table_info({table_name})").fetchall()
    }


def _migrate_products_stock(cursor: sqlite3.Cursor) -> None:
    cols = _table_columns(cursor, "products")
    if "stock_quantity" not in cols:
        cursor.execute(
            f"ALTER TABLE products ADD COLUMN stock_quantity INTEGER NOT NULL DEFAULT {DEFAULT_INITIAL_STOCK}"
        )


def _migrate_reviews_table(cursor: sqlite3.Cursor) -> None:
    """Safely add session/verification/sample/timestamp columns to `reviews`."""
    cols = _table_columns(cursor, "reviews")
    if "session_id" not in cols:
        cursor.execute("ALTER TABLE reviews ADD COLUMN session_id TEXT")
    if "is_sample" not in cols:
        cursor.execute("ALTER TABLE reviews ADD COLUMN is_sample INTEGER NOT NULL DEFAULT 0")
        # Mark pre-existing seeded rows (which have no session_id) as sample fixtures.
        cursor.execute("UPDATE reviews SET is_sample = 1 WHERE session_id IS NULL")
    if "is_verified_purchase" not in cols:
        cursor.execute(
            "ALTER TABLE reviews ADD COLUMN is_verified_purchase INTEGER NOT NULL DEFAULT 0"
        )
    if "created_at" not in cols:
        cursor.execute("ALTER TABLE reviews ADD COLUMN created_at TEXT NOT NULL DEFAULT ''")
        cursor.execute("UPDATE reviews SET created_at = datetime('now') WHERE created_at = ''")
    if "updated_at" not in cols:
        cursor.execute("ALTER TABLE reviews ADD COLUMN updated_at TEXT")

    cursor.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_reviews_user_unique
        ON reviews(product_id, session_id)
        WHERE session_id IS NOT NULL AND is_sample = 0
        """
    )


def _migrate_legacy_orders(cursor: sqlite3.Cursor) -> None:
    """Safely migrate legacy single-row `orders` table to `orders` + `order_items`."""
    if not _table_exists(cursor, "orders"):
        return

    cols = _table_columns(cursor, "orders")
    if "product_id" not in cols:
        return  # Already on multi-item orders schema

    cursor.execute(
        """
        INSERT OR IGNORE INTO sessions (session_id)
        VALUES ('legacy-session')
        """
    )

    cursor.execute("ALTER TABLE orders RENAME TO orders_legacy")

    cursor.execute(
        """
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            idempotency_key TEXT NOT NULL UNIQUE,
            total_amount REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'confirmed',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (session_id) REFERENCES sessions(session_id)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            unit_price REAL NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            subtotal REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
        """
    )

    legacy_rows = cursor.execute(
        "SELECT id, product_id, product_name, price, ordered_at FROM orders_legacy ORDER BY id ASC"
    ).fetchall()

    for leg_id, prod_id, prod_name, price, ordered_at in legacy_rows:
        unit_price = float(price)
        cursor.execute(
            """
            INSERT INTO orders (id, session_id, idempotency_key, total_amount, status, created_at)
            VALUES (?, 'legacy-session', ?, ?, 'confirmed', ?)
            """,
            (leg_id, f"legacy-order-{leg_id}", unit_price, ordered_at),
        )
        cursor.execute(
            """
            INSERT INTO order_items (order_id, product_id, product_name, unit_price, quantity, subtotal)
            VALUES (?, ?, ?, ?, 1, ?)
            """,
            (leg_id, prod_id, prod_name, unit_price, unit_price),
        )

    cursor.execute("DROP TABLE orders_legacy")


def create_database() -> None:
    """Create or migrate tables and idempotently upsert catalog products and demo notes.

    Preserves all existing user `orders`, `order_items`, `sessions`, `cart_items`,
    and existing product `stock_quantity` values without resetting them.
    """
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT,
                price REAL,
                description TEXT,
                is_organic INTEGER DEFAULT 0,
                stock_quantity INTEGER NOT NULL DEFAULT 25 CHECK (stock_quantity >= 0)
            )
            """
        )
        _migrate_products_stock(cursor)

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                session_id TEXT,
                rating INTEGER NOT NULL CHECK (rating >= 1 AND rating <= 5),
                reviewer_name TEXT,
                review_text TEXT,
                is_sample INTEGER NOT NULL DEFAULT 0,
                is_verified_purchase INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT,
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
            """
        )
        _migrate_reviews_table(cursor)

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS cart_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity > 0 AND quantity <= 20),
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(session_id, product_id),
                FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS order_previews (
                preview_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                snapshot_json TEXT NOT NULL,
                total_amount REAL NOT NULL,
                expires_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
            )
            """
        )

        _migrate_legacy_orders(cursor)

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                idempotency_key TEXT NOT NULL UNIQUE,
                total_amount REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'confirmed',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (session_id) REFERENCES sessions(session_id)
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                unit_price REAL NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                subtotal REAL NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS tool_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                tool_name TEXT NOT NULL,
                execution_time_ms REAL NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
            )
            """
        )

        products = [
            (pid, name, cat, price, desc, org, DEFAULT_INITIAL_STOCK)
            for pid, name, cat, price, desc, org in get_seed_products()
        ]
        cursor.executemany(
            """
            INSERT INTO products (id, name, category, price, description, is_organic, stock_quantity)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                category = excluded.category,
                price = excluded.price,
                description = excluded.description,
                is_organic = excluded.is_organic
            """,
            products,
        )

        reviews = [
            (rid, pid, rating, rname, rtext, 1, 0)
            for rid, pid, rating, rname, rtext in get_seed_reviews()
        ]
        cursor.executemany(
            """
            INSERT INTO reviews (
                id, product_id, rating, reviewer_name, review_text, is_sample, is_verified_purchase
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                product_id = excluded.product_id,
                rating = excluded.rating,
                reviewer_name = excluded.reviewer_name,
                review_text = excluded.review_text,
                is_sample = 1,
                is_verified_purchase = 0
            WHERE reviews.is_sample = 1 OR reviews.session_id IS NULL
            """,
            reviews,
        )
        # Remove only stale sample fixtures beyond seeded IDs; never delete user-submitted reviews.
        cursor.execute(
            "DELETE FROM reviews WHERE is_sample = 1 AND id > ?",
            (len(reviews),),
        )

        conn.commit()
    print(f"Database created at: {DB_PATH}")


if __name__ == "__main__":
    create_database()
