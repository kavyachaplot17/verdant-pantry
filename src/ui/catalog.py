"""Catalog Explorer view with SQLite filtering, product cards, reviews, and actions."""

import html
import json
import math
from typing import Any

import streamlit as st

from src.tools import place_order
from src.ui.data import (
    format_inr,
    get_catalog_bounds,
    get_catalog_products,
    get_reviews_for_products,
)

SORT_LABELS = {
    "rating_desc": "Top Rated",
    "price_asc": "Price: Low to High",
    "price_desc": "Price: High to Low",
    "name_asc": "Name: A to Z",
}


def _format_category(cat: str) -> str:
    if cat == "All":
        return "All Aisles"
    return cat.replace("-", " ").title()


def _init_filter_state(min_bound: float, max_bound: float) -> None:
    st.session_state.setdefault("cat_search", "")
    st.session_state.setdefault("cat_category", "All")
    st.session_state.setdefault("cat_min_rating", 0.0)
    st.session_state.setdefault("cat_sort", "rating_desc")
    st.session_state.setdefault("cat_price_range", (min_bound, max_bound))
    low, high = st.session_state["cat_price_range"]
    clamped_low = max(min_bound, min(float(low), max_bound))
    clamped_high = max(clamped_low, min(float(high), max_bound))
    st.session_state["cat_price_range"] = (clamped_low, clamped_high)
    st.session_state.setdefault("cat_organic", False)


def _reset_filters(min_bound: float, max_bound: float) -> None:
    st.session_state["cat_search"] = ""
    st.session_state["cat_category"] = "All"
    st.session_state["cat_min_rating"] = 0.0
    st.session_state["cat_sort"] = "rating_desc"
    st.session_state["cat_price_range"] = (min_bound, max_bound)
    st.session_state["cat_organic"] = False


def _ask_concierge(product: dict[str, Any]) -> None:
    st.session_state["pending_prompt"] = (
        f"Tell me more about {product['name']} (ID #{product['id']}) "
        "and how it compares to similar items in the pantry."
    )
    st.session_state["active_view"] = "Concierge"


def _quick_order(product: dict[str, Any]) -> None:
    result = place_order.invoke({"product_ids": [product["id"]]})
    if isinstance(result, str):
        result = json.loads(result)
    st.session_state["catalog_order_feedback"] = result


def _dismiss_feedback() -> None:
    st.session_state["catalog_order_feedback"] = None


def _render_order_feedback() -> None:
    feedback = st.session_state.get("catalog_order_feedback")
    if not feedback:
        return

    col_msg, col_btn = st.columns([5.5, 1.0], vertical_alignment="center")
    with col_msg:
        if feedback.get("success") and feedback.get("orders"):
            order = feedback["orders"][0]
            st.markdown(
                f"""
                <div class="vp-order-banner-ok">
                    <strong>Order Confirmed (#{order['id']})</strong> &mdash;
                    {html.escape(order['product_name'])} added to your orders for
                    <span class="vp-card-price">{format_inr(order['price'])}</span>.
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            err = feedback.get("error", "Unable to place order.")
            st.markdown(
                f"""
                <div class="vp-order-banner-err">
                    <strong>Order Failed:</strong> {html.escape(str(err))}
                </div>
                """,
                unsafe_allow_html=True,
            )
    with col_btn:
        st.button("Dismiss", key="dismiss_order_feedback", use_container_width=True, on_click=_dismiss_feedback)


def _render_product_card(
    product: dict[str, Any],
    reviews: list[dict[str, Any]],
) -> None:
    with st.container(border=True, key=f"vp_card_{product['id']}"):
        organic_badge = (
            '<span class="vp-badge-organic">Organic</span>'
            if product["is_organic"]
            else '<span class="vp-card-id">Conventional</span>'
        )
        if product["review_count"] > 0:
            rating_html = (
                f'<span class="vp-rating-amber">&#9733; {product["average_rating"]:.2f}</span>'
                f' <span>({product["review_count"]} reviews)</span>'
            )
        else:
            rating_html = "<span>No reviews yet</span>"

        st.markdown(
            f"""
            <div class="vp-product-card-body">
                <div>
                    <div class="vp-card-badges">
                        <span class="vp-cat-tag">{html.escape(_format_category(product['category']))}</span>
                        {organic_badge}
                    </div>
                    <div class="vp-card-title-row">
                        <span class="vp-card-title">{html.escape(product['name'])}</span>
                        <span class="vp-card-price">{format_inr(product['price'])}</span>
                    </div>
                    <div class="vp-card-desc">{html.escape(product['description'] or '')}</div>
                </div>
                <div class="vp-card-rating-row">
                    <div>{rating_html}</div>
                    <span class="vp-card-id">#{product['id']:02d}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        act_ask, act_order = st.columns(2, gap="small")
        with act_ask:
            st.button(
                "Ask Concierge",
                key=f"ask_concierge_{product['id']}",
                use_container_width=True,
                on_click=_ask_concierge,
                args=(product,),
            )
        with act_order:
            st.button(
                "Quick Order",
                key=f"quick_order_{product['id']}",
                type="primary",
                use_container_width=True,
                on_click=_quick_order,
                args=(product,),
            )

        with st.expander(f"Demo Ratings & Notes ({product['review_count']})"):
            if not reviews:
                st.caption("No demo notes yet for this product.")
            else:
                reviews_html = "".join(
                    '<div class="vp-review-item">'
                    '<div class="vp-review-head">'
                    f'<span class="vp-reviewer">{html.escape(r["reviewer_name"] or "Demo Reviewer")}</span>'
                    f'<span class="vp-rating-amber">&#9733; {float(r["rating"]):.1f}</span>'
                    "</div>"
                    f'<div class="vp-review-text">{html.escape(r["review_text"] or "")}</div>'
                    "</div>"
                    for r in reviews
                )
                st.markdown(reviews_html, unsafe_allow_html=True)


def render_catalog_view(summary: dict[str, Any]) -> None:
    """Render the interactive Verdant Pantry Catalog Explorer."""
    bounds = get_catalog_bounds()
    min_bound = 0.0
    max_bound = float(max(50.0, math.ceil(bounds["max_price"] / 50.0) * 50.0))
    _init_filter_state(min_bound, max_bound)

    st.markdown(
        """
        <div class="vp-catalog-header">
            <div>
                <h2 class="vp-catalog-title">Pantry Catalog</h2>
                <p class="vp-catalog-sub">
                    Explore every organic and artisanal staple in stock, inspect sample demo notes, or order directly.
                </p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _render_order_feedback()

    with st.container(border=True, key="vp_filter_bar"):
        row1_c1, row1_c2, row1_c3, row1_c4 = st.columns([1.8, 1.1, 1.0, 1.1], gap="medium")
        with row1_c1:
            search_text = st.text_input(
                "Search catalog",
                key="cat_search",
                placeholder="Search by product, aisle, or tasting note…",
            )
        with row1_c2:
            category = st.selectbox(
                "Aisle / Category",
                options=["All"] + bounds["categories"],
                format_func=_format_category,
                key="cat_category",
            )
        with row1_c3:
            min_rating = st.selectbox(
                "Minimum Rating",
                options=[0.0, 3.5, 4.0, 4.5],
                format_func=lambda r: "Any rating" if r == 0 else f"{r:.1f}+ stars",
                key="cat_min_rating",
            )
        with row1_c4:
            sort_by = st.selectbox(
                "Sort By",
                options=list(SORT_LABELS.keys()),
                format_func=lambda k: SORT_LABELS[k],
                key="cat_sort",
            )

        row2_c1, row2_c2, row2_c3 = st.columns([2.4, 1.0, 0.9], gap="medium", vertical_alignment="bottom")
        with row2_c1:
            price_min, price_max = st.slider(
                "Price Range (₹)",
                min_value=min_bound,
                max_value=max_bound,
                step=25.0,
                format="₹%.0f",
                key="cat_price_range",
            )
        with row2_c2:
            organic_only = st.toggle("Organic only", key="cat_organic")
        with row2_c3:
            st.button(
                "Clear Filters",
                key="cat_clear_filters",
                use_container_width=True,
                on_click=_reset_filters,
                args=(min_bound, max_bound),
            )

    products = get_catalog_products(
        search_text=search_text,
        category=category,
        min_price=price_min,
        max_price=price_max,
        organic_only=organic_only,
        min_rating=min_rating if min_rating > 0 else None,
        sort_by=sort_by,
    )

    st.markdown(
        f'<div class="vp-results-meta">Showing <strong>{len(products)}</strong> of '
        f'<strong>{summary["total_products"]}</strong> pantry items</div>',
        unsafe_allow_html=True,
    )

    if not products:
        st.markdown(
            """
            <div class="vp-empty-catalog">
                <strong>No pantry items match your current filters.</strong><br>
                Try widening your price range, clearing the organic filter, or resetting filters above.
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    reviews_map = get_reviews_for_products([p["id"] for p in products])

    for start in range(0, len(products), 3):
        cols = st.columns(3, gap="medium")
        for col, product in zip(cols, products[start : start + 3]):
            with col:
                _render_product_card(product, reviews_map.get(product["id"], []))
