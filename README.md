# Verdant Pantry — AI Grocery Shopping Assistant

**Verdant Pantry** is an AI-powered organic grocery discovery and shopping assistant (**Verdant**) built with **LangChain**, **GroqCloud** (`openai/gpt-oss-120b`), **Pydantic**, **SQLite**, and **Streamlit**.

Users can search a 168-item Indian Rupee (`₹` / INR) grocery catalog through natural language, browse and filter aisles interactively, manage a session-scoped cart, review an authoritative **Order Preview**, and confirm purchases with atomic SQLite transactions and idempotency protection.

---

## Key Features

- **Ask Verdant with Human-in-the-Loop Checkout:** Natural-language product discovery (`search_products`), session cart management (`add_to_cart`, `view_cart`, `update_cart_item`), and non-destructive `preview_order` generation. Purchases are executed only when the user explicitly clicks **Confirm Purchase**.
- **Interactive Pantry Catalog:** 168 synthetic grocery products across 14 categories (`12` items per aisle), with live `stock_quantity` availability, search, aisle, price-range (`₹`), organic-only, rating, and sort controls, plus expandable product reviews and 1-click **Add to Cart** / **Ask Verdant** actions.
- **Atomic Transactions & Idempotency:** Checkout runs inside `BEGIN IMMEDIATE` SQLite transactions with server-side price lookup, stock verification and deduction, `UNIQUE` UUID idempotency keys, and full rollback on failure.
- **Orders & Receipts:** Live SQLite-backed dashboard displaying total orders, items purchased, total spent in `₹`, and reverse-chronological multi-item receipts.
- **Agent Tool Trace:** Expandable `Agent Tool Trace` table displaying tool names, execution durations (ms), and `success`/`error` statuses from `tool_logs`.

---

## Architecture

```text
app.py                      # Streamlit entry point, session bootstrap & view router
├── .streamlit/config.toml  # Warm editorial light theme configuration
├── src/
│   ├── schemas.py          # Strict Pydantic v2 input validation (rejects LLM price tampering)
│   ├── checkout.py         # Session cart, HITL order preview, BEGIN IMMEDIATE checkout & idempotency
│   ├── tool_logging.py     # Centralized SQLite tool timing & status logger
│   ├── agent.py            # LangChain agent (ChatGroq + session/logging middleware + DB check)
│   ├── tools.py            # LangChain tools (`search_products`, cart tools, `preview_order`)
│   ├── reviews_api.py      # SQLite demo rating & note aggregation
│   ├── catalog_seed.py     # Clean-room 168-product & 471-demo-note seed dataset
│   ├── setup_db.py         # Idempotent SQLite initializer & safe legacy `orders` migration
│   └── ui/
│       ├── styles.py       # Design tokens, typography, and custom CSS
│       ├── data.py         # Read-only SQLite query helpers & INR formatter
│       ├── components.py   # Branded header, segmented navigation, and utility sidebar
│       ├── concierge.py    # Verdant chat, HITL Cart/Preview panel & Agent Tool Trace
│       ├── catalog.py      # Filterable 3-column product grid, stock badges & demo notes
│       └── orders.py       # Orders KPI dashboard & multi-item receipt cards
├── tests/                  # Unit, transaction, idempotency, HITL & live Groq regression tests
└── resources/store.db      # Auto-generated local SQLite database (gitignored)
```

---

## Database Schema & Transaction Safety

- **`products`**: `id`, `name`, `category`, `price`, `description`, `is_organic`, `stock_quantity` (`CHECK (stock_quantity >= 0)`).
- **`reviews`**: `id`, `product_id`, `rating`, `reviewer_name`, `review_text`.
- **`sessions`**: `session_id` (PK), `created_at`, `updated_at`.
- **`cart_items`**: `id`, `session_id`, `product_id`, `quantity` (`1–20`), `UNIQUE(session_id, product_id)`.
- **`order_previews`**: `preview_id` (PK), `session_id`, `idempotency_key`, `snapshot_json`, `total_amount`, `expires_at`, `status`.
- **`orders`**: `id`, `session_id`, `idempotency_key` (`UNIQUE`), `total_amount`, `status`, `created_at`.
- **`order_items`**: `id`, `order_id`, `product_id`, `product_name`, `unit_price`, `quantity`, `subtotal`.
- **`tool_logs`**: `id`, `session_id`, `tool_name`, `execution_time_ms`, `status`, `created_at`.
- **`chat_messages`**: `id`, `session_id`, `role`, `content`, `created_at` (capped at the latest 8 messages per session).

### Checkout Flow
1. **Validation:** All tool and checkout inputs are validated with strict Pydantic schemas (`extra="forbid"` rejects client/LLM-supplied `price`, `subtotal`, or `discount`).
2. **Preview (`preview_order`):** Reads `cart_items`, retrieves authoritative SQLite prices and stock, computes subtotals/total server-side, and stores a time-limited pending preview (`order_previews`) without deducting stock or creating an order.
3. **Confirmation (`confirm_order`):** Triggered only by the user clicking **Confirm Purchase**. Acquires a SQLite write lock (`BEGIN IMMEDIATE`), checks `idempotency_key` for replay, verifies the preview is pending and unexpired, rechecks live prices and stock, deducts stock (`WHERE stock_quantity >= ?`), inserts `orders` + `order_items`, clears `cart_items`, and commits atomically (rolling back on any failure).

---

## Tech Stack

- **Frontend:** Streamlit (`>=1.67.0`)
- **AI / Orchestration:** LangChain (`>=1.5.0`), `langchain-groq` (`>=1.2.0`), GroqCloud (`openai/gpt-oss-120b`), Pydantic v2
- **Database:** SQLite (`resources/store.db`)
- **Tooling:** Python `>=3.12`, `uv`, `python-dotenv`, `unittest`

---

## Local Setup & Execution

1. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   Set your `GROQ_API_KEY` inside `.env`.

2. **Install dependencies:**
   ```bash
   uv sync
   ```

3. **Run the application:**
   ```bash
   uv run streamlit run app.py
   ```
   `resources/store.db` is created (or safely migrated) automatically on first run, or can be initialized idempotently with:
   ```bash
   uv run python -m src.setup_db
   ```

4. **Run the test suite:**
   ```bash
   uv run python -m unittest discover -s tests -v
   ```

5. **Inspect persisted orders (optional):**
   ```bash
   sqlite3 resources/store.db "SELECT o.id, o.total_amount, o.status, oi.product_name, oi.quantity FROM orders o JOIN order_items oi ON oi.order_id = o.id;"
   ```

---

## Data Provenance & Attribution

- All product catalog entries, simulated stock levels, INR prices, ratings, and tasting notes are **synthetic demonstration data** documented in [DATA_PROVENANCE.md](DATA_PROVENANCE.md) and are not verified customer testimonials or live retailer listings.
- This project was initially inspired by the Codebasics shopping-agent tutorial (no endorsement by Codebasics is implied). The Python backend, transaction engine, UI (`src/ui/`), and 168-item dataset (`src/catalog_seed.py`) were subsequently reimplemented and expanded independently.

---

## Limitations

- **Simulated store & inventory:** Inventory (`stock_quantity`), INR prices, and demo tasting notes are local SQLite simulation fixtures; no real payment processing or grocery delivery is performed.
- **Local SQLite concurrency:** Designed for single-node local or small-team Streamlit usage (`BEGIN IMMEDIATE` serializes writes within SQLite).
- **Single-agent tool calling:** Queries are handled by a single LangChain tool-calling agent over SQLite (no RAG, vector database, or multi-agent orchestration).
