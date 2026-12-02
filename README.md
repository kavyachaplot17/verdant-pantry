# Verdant Pantry — AI Organic Grocery Concierge

**Verdant Pantry** is an AI-powered organic grocery shopping assistant and storefront built with **LangChain**, **GroqCloud** (`openai/gpt-oss-120b`), **SQLite**, and **Streamlit**.

Users can search a 168-item Indian Rupee (`₹` / INR) grocery catalog through natural language, browse and filter aisles interactively, inspect sample demo ratings and notes, and place single or multi-item orders with live receipt tracking.

---

## Key Features

- **AI Concierge:** Natural-language product discovery (keyword, aisle, price ceiling, organic flag, minimum rating) and contextual single/multi-item ordering (`"order the first two"`, `"order the cheapest"`).
- **Interactive Pantry Catalog:** 168 synthetic grocery products across 14 categories (`12` items per aisle), with search, category, price-range (`₹`), organic-only, rating, and sort controls, plus expandable demo tasting notes and 1-click **Quick Order** / **Ask Concierge** actions.
- **Orders & Receipts:** Live SQLite-backed dashboard displaying total orders, items purchased, total spent in `₹`, and reverse-chronological itemized receipts synced across both **Concierge** and **Quick Order**.

---

## Architecture

```text
app.py                      # Streamlit entry point & view router (Concierge / Catalog / Orders)
├── .streamlit/config.toml  # Warm editorial light theme configuration
├── src/
│   ├── agent.py            # LangChain agent (ChatGroq + system prompt + DB bootstrap)
│   ├── tools.py            # `search_products` and `place_order` LangChain tools
│   ├── reviews_api.py      # SQLite rating & review count aggregation
│   ├── catalog_seed.py     # Clean-room 168-product & 471-demo-note seed dataset
│   ├── setup_db.py         # Idempotent SQLite initializer (preserves `orders`)
│   └── ui/
│       ├── styles.py       # Design tokens, typography, and custom CSS
│       ├── data.py         # Read-only SQLite query helpers & INR formatter
│       ├── components.py   # Branded header, segmented navigation, and utility sidebar
│       ├── concierge.py    # Concierge landing, chat thread, and live context panel
│       ├── catalog.py      # Filterable 3-column product grid & demo notes
│       └── orders.py       # Orders KPI dashboard & itemized receipt cards
└── resources/store.db      # Auto-generated local SQLite database (gitignored)
```

---

## Tech Stack

- **Frontend:** Streamlit (`>=1.67.0`)
- **AI / Orchestration:** LangChain (`>=1.5.0`), `langchain-groq` (`>=1.2.0`), GroqCloud (`openai/gpt-oss-120b`)
- **Database:** SQLite (`products`, `reviews`, `orders`)
- **Tooling:** Python `>=3.12`, `uv`, `python-dotenv`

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
   `resources/store.db` is created automatically on first run, or can be initialized/refreshed idempotently at any time with:
   ```bash
   uv run python -m src.setup_db
   ```

4. **Inspect persisted orders (optional):**
   ```bash
   sqlite3 resources/store.db "SELECT * FROM orders;"
   ```

---

## Data Provenance & Attribution

- All product catalog entries, INR prices, ratings, and tasting notes are **synthetic demonstration data** documented in [DATA_PROVENANCE.md](DATA_PROVENANCE.md) and are not verified customer testimonials or live retailer listings.
- This project was initially inspired by the Codebasics shopping-agent tutorial (no endorsement by Codebasics is implied). The Python application code, UI (`src/ui/`), and 168-item dataset (`src/catalog_seed.py`) were subsequently reimplemented and expanded independently.

---

## Limitations

- **Demo-only catalog & orders:** Product data, INR prices, and demo tasting notes are synthetic fixtures; there is no live payment, checkout, inventory, or shipping integration.
- **Single-item-per-row orders:** The `orders` table records one row per ordered item without a separate multi-item checkout grouping ID.
- **Single-agent tool calling:** Queries are handled by a single LangChain tool-calling agent over SQLite (no RAG, vector database, or multi-agent orchestration).
