# Data Provenance & Attribution

## Overview

The product catalog, prices, ratings, and tasting notes in `Verdant Pantry` (`resources/store.db`) are **100% synthetic demonstration data** authored specifically for this project in [src/catalog_seed.py](src/catalog_seed.py) and seeded idempotently via [src/setup_db.py](src/setup_db.py).

## Why the Original Seed Data Was Replaced

This project originally started from the public Codebasics AI Shopping Agent example, which included 32 sample grocery items and 102 synthetic tutorial reviews without an explicit open-source `LICENSE` file in the upstream repository. To ensure clean intellectual-property provenance prior to public GitHub publication, all inherited tutorial product descriptions and review records were replaced with a clean-room synthetic dataset.

## Dataset Composition

- **Products:** `168` original synthetic grocery items across `14` categories (`12` items per category):
  - `honey`, `oil`, `nuts`, `seeds`, `grains`, `tea`, `coffee`, `snacks`, `dairy-alt`, `spices`, `legumes`, `condiments`, `pasta`, `sweeteners`
- **Pricing:** Illustrative Indian Rupee (`INR` / `₹`) retail demonstration prices stored as numeric `REAL` values (`₹95.00` to `₹1,699.00`). Prices do not represent live store inventory or third-party retailer quotes.
- **Ratings & Notes:** Synthetic demonstration entries stored in the `reviews` table for testing rating aggregation, filtering (`min_rating`), and sorting:
  - Reviewer identities are explicitly labelled as `Demo Panel · Sample #N` and notes are prefixed with `[Demo note]`.
  - Distributions span high-rated (`4.5–5.0`), mid-tier (`3.5–4.4`), and lower-rated (`2.5–3.4`) items, plus `14` unrated items (`0` reviews) to exercise empty-review UI states.
  - **These ratings and notes are synthetic demo fixtures and must not be interpreted as verified customer testimonials.**

## Schema & Order Preservation

- The SQLite schema includes `products` (with simulated `stock_quantity`), `reviews`, `sessions`, `cart_items`, `order_previews`, `orders`, `order_items`, `tool_logs`, and `chat_messages`.
- Seeding uses deterministic primary keys (`id`) and `ON CONFLICT(id) DO UPDATE` upserts for `products` and `reviews` without resetting existing `stock_quantity` values or deleting `orders` / `order_items`. Legacy single-item `orders` rows are migrated safely into `orders` + `order_items` on initialization.

## Third-Party Dependencies & Attribution Notice

- Runtime Python packages (`streamlit`, `langchain`, `langchain-groq`, `python-dotenv`, and transitive dependencies in `uv.lock`) are third-party open-source packages governed by their respective upstream licenses.
- UI typography (`Fraunces`, `Plus Jakarta Sans`, `JetBrains Mono`) is loaded from Google Fonts under open-source font licenses (SIL Open Font License 1.1).
- This project initially started from the Codebasics AI Shopping Agent tutorial (no `LICENSE` file in the upstream repository). Rewriting source files and replacing the dataset does not by itself establish legal clearance, sole ownership, or permission to redistribute any shared tutorial concepts.
