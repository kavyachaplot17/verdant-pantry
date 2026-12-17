"""Catalog Explorer view with SQLite filtering, product cards, reviews, and actions."""

import html
import math
from typing import Any

import streamlit as st

from src.checkout import add_to_cart, preview_order
from src.reviews_api import submit_review, update_review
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


_FILTER_DEFAULTS = ("cat_search", "cat_category", "cat_min_rating", "cat_sort", "cat_price_range", "cat_organic")


def _init_filter_state(min_bound: float, max_bound: float) -> None:
    defaults = {
        "cat_search": "",
        "cat_category": "All",
        "cat_min_rating": 0.0,
        "cat_sort": "rating_desc",
        "cat_price_range": (min_bound, max_bound),
        "cat_organic": False,
    }
    for key, default_val in defaults.items():
        saved_key = f"saved_{key}"
        if saved_key not in st.session_state:
            st.session_state[saved_key] = default_val
        if key not in st.session_state:
            st.session_state[key] = st.session_state[saved_key]

    low, high = st.session_state["cat_price_range"]
    clamped_low = max(min_bound, min(float(low), max_bound))
    clamped_high = max(clamped_low, min(float(high), max_bound))
    st.session_state["cat_price_range"] = (clamped_low, clamped_high)
    st.session_state["saved_cat_price_range"] = (clamped_low, clamped_high)


def _sync_saved_filters() -> None:
    for key in _FILTER_DEFAULTS:
        if key in st.session_state:
            st.session_state[f"saved_{key}"] = st.session_state[key]


def _reset_filters(min_bound: float, max_bound: float) -> None:
    reset_vals = {
        "cat_search": "",
        "cat_category": "All",
        "cat_min_rating": 0.0,
        "cat_sort": "rating_desc",
        "cat_price_range": (min_bound, max_bound),
        "cat_organic": False,
    }
    for key, val in reset_vals.items():
        st.session_state[key] = val
        st.session_state[f"saved_{key}"] = val


def _ask_concierge(product: dict[str, Any]) -> None:
    st.session_state["pending_prompt"] = (
        f"Tell me more about {product['name']} (ID #{product['id']}) "
        "and how it compares to similar items in the pantry."
    )
    st.session_state["active_view"] = "Concierge"


def _add_to_cart_action(product: dict[str, Any], session_id: str) -> None:
    result = add_to_cart(session_id, product["id"], 1)
    st.session_state["catalog_cart_feedback"] = {
        **result,
        "added_product_name": product["name"],
        "added_unit_price": product["price"],
    }


def _go_to_checkout_preview(session_id: str) -> None:
    preview_order(session_id)
    st.session_state["catalog_cart_feedback"] = None
    st.session_state["active_view"] = "Concierge"


def _dismiss_feedback() -> None:
    st.session_state["catalog_cart_feedback"] = None


def _render_cart_feedback(session_id: str) -> None:
    feedback = st.session_state.get("catalog_cart_feedback")
    if not feedback:
        return

    col_msg, col_go, col_btn = st.columns([4.4, 1.3, 0.9], vertical_alignment="center")
    with col_msg:
        if feedback.get("success"):
            name = feedback.get("added_product_name", "Item")
            price = feedback.get("added_unit_price", 0.0)
            st.markdown(
                f"""
                <div class="vp-order-banner-ok">
                    <strong>Added to Cart</strong> &mdash;
                    {html.escape(name)} (<span class="vp-card-price">{format_inr(price)}</span>).
                    Cart total: <strong>{format_inr(feedback.get('total_amount', 0.0))}</strong>
                    ({feedback.get('total_units', 0)} items).
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            err = feedback.get("error", "Unable to add item to cart.")
            st.markdown(
                f"""
                <div class="vp-order-banner-err">
                    <strong>Cart Error:</strong> {html.escape(str(err))}
                </div>
                """,
                unsafe_allow_html=True,
            )
    with col_go:
        if feedback.get("success"):
            st.button(
                "Review & Confirm",
                key="catalog_go_preview",
                type="primary",
                use_container_width=True,
                on_click=_go_to_checkout_preview,
                args=(session_id,),
            )
    with col_btn:
        st.button("Dismiss", key="dismiss_cart_feedback", use_container_width=True, on_click=_dismiss_feedback)


def _start_edit_review(product_id: int, review: dict[str, Any]) -> None:
    st.session_state[f"editing_review_{product_id}"] = int(review["id"])
    st.session_state[f"rev_rating_{product_id}"] = int(review["rating"])
    st.session_state[f"rev_name_{product_id}"] = str(
        review.get("reviewer_name") or "Pantry Customer"
    )
    st.session_state[f"rev_text_{product_id}"] = str(review.get("review_text") or "")
    st.session_state.pop(f"rev_feedback_{product_id}", None)


def _cancel_edit_review(product_id: int) -> None:
    st.session_state.pop(f"editing_review_{product_id}", None)


def _render_product_card(
    product: dict[str, Any],
    reviews: list[dict[str, Any]],
    session_id: str,
) -> None:
    with st.container(border=True, key=f"vp_card_{product['id']}"):
        organic_badge = (
            '<span class="vp-badge-organic">Organic</span>'
            if product["is_organic"]
            else '<span class="vp-card-id">Conventional</span>'
        )
        stock = int(product.get("stock_quantity", 0))
        stock_label = f"In stock ({stock})" if stock > 0 else "Out of stock"
        if product["review_count"] > 0:
            rev_word = "review" if product["review_count"] == 1 else "reviews"
            rating_html = (
                f'<span class="vp-rating-amber">&#9733; {product["average_rating"]:.1f}</span>'
                f' <span>({product["review_count"]} {rev_word})</span>'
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
                    <span class="vp-card-id">{html.escape(stock_label)} &middot; #{product['id']:02d}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        act_ask, act_cart = st.columns(2, gap="small")
        with act_ask:
            st.button(
                "Ask Verdant",
                key=f"ask_concierge_{product['id']}",
                use_container_width=True,
                on_click=_ask_concierge,
                args=(product,),
            )
        with act_cart:
            st.button(
                "Add to Cart",
                key=f"add_to_cart_{product['id']}",
                type="primary",
                use_container_width=True,
                disabled=(stock <= 0),
                on_click=_add_to_cart_action,
                args=(product, session_id),
            )

        existing_user_review = next(
            (
                r
                for r in reviews
                if not r.get("is_sample") and r.get("session_id") == session_id
            ),
            None,
        )
        fb_key = f"rev_feedback_{product['id']}"
        edit_key = f"editing_review_{product['id']}"
        is_editing = bool(
            existing_user_review
            and st.session_state.get(edit_key) == int(existing_user_review["id"])
        )
        keep_open = bool(is_editing or st.session_state.get(fb_key))

        with st.expander(f"Product Reviews ({product['review_count']})", expanded=keep_open):
            rev_fb = st.session_state.get(fb_key)
            if rev_fb:
                if rev_fb.get("success"):
                    st.success(rev_fb["message"])
                elif rev_fb.get("error"):
                    st.error(rev_fb["error"])

            if not reviews:
                st.caption("No reviews yet. Be the first to share your experience.")
            else:
                dist = product.get("rating_distribution") or {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
                total_r = max(1, int(product["review_count"]))
                dist_rows = "".join(
                    '<div class="vp-dist-row">'
                    f'<span class="vp-dist-label">{star}&#9733;</span>'
                    '<div class="vp-dist-bar-bg">'
                    f'<div class="vp-dist-bar-fill" style="width:{int((dist.get(star, 0) / total_r) * 100)}%;"></div>'
                    "</div>"
                    f'<span class="vp-dist-count">{dist.get(star, 0)}</span>'
                    "</div>"
                    for star in (5, 4, 3, 2, 1)
                )
                rev_word = "review" if product["review_count"] == 1 else "reviews"
                st.markdown(
                    "".join(
                        [
                            '<div class="vp-rev-summary">',
                            f'<span class="vp-rev-avg">&#9733; {product["average_rating"]:.1f} / 5.0</span>',
                            f'<span style="font-size:0.78rem;color:#6B665C;">{product["review_count"]} {rev_word}</span>',
                            "</div>",
                            '<div class="vp-dist-wrap">',
                            dist_rows,
                            "</div>",
                        ]
                    ),
                    unsafe_allow_html=True,
                )

                review_cards: list[str] = []
                for r in reviews:
                    badge_html = (
                        '<span class="vp-badge-verified">Verified Purchase</span>'
                        if not r.get("is_sample") and r.get("is_verified_purchase")
                        else ""
                    )

                    created_str = str(r.get("created_at") or "")[:10]
                    edited_str = " · edited" if r.get("updated_at") else ""
                    date_line = f"{html.escape(created_str)}{edited_str}" if created_str else ""

                    review_cards.append(
                        "".join(
                            [
                                '<div class="vp-review-item">',
                                '<div class="vp-review-head">',
                                f'<span class="vp-reviewer">{html.escape(r.get("reviewer_name") or "Pantry Customer")}{badge_html}</span>',
                                f'<span class="vp-rating-amber">&#9733; {int(round(float(r["rating"])))}</span>',
                                "</div>",
                                f'<div class="vp-rev-date">{date_line}</div>' if date_line else "",
                                f'<div class="vp-review-text">{html.escape(r.get("review_text") or "")}</div>',
                                "</div>",
                            ]
                        )
                    )
                st.markdown("".join(review_cards), unsafe_allow_html=True)

            if existing_user_review and not is_editing:
                st.button(
                    "Edit Review",
                    key=f"edit_rev_btn_{product['id']}",
                    use_container_width=True,
                    on_click=_start_edit_review,
                    args=(int(product["id"]), existing_user_review),
                )
            else:
                form_title = "Edit Your Review" if is_editing else "Write a Review"
                st.markdown(f"**{form_title}**")
                with st.container():
                    default_rating = int(existing_user_review["rating"]) if is_editing else 5
                    default_name = (
                        str(existing_user_review["reviewer_name"] or "Pantry Customer")
                        if is_editing
                        else "Pantry Customer"
                    )
                    default_text = (
                        str(existing_user_review["review_text"] or "")
                        if is_editing
                        else ""
                    )

                    new_rating = st.selectbox(
                        "Rating",
                        options=[5, 4, 3, 2, 1],
                        index=[5, 4, 3, 2, 1].index(default_rating) if default_rating in (1, 2, 3, 4, 5) else 0,
                        format_func=lambda s: f"{s} ★",
                        key=f"rev_rating_{product['id']}",
                    )
                    new_name = st.text_input(
                        "Display Name",
                        value=default_name,
                        max_chars=40,
                        key=f"rev_name_{product['id']}",
                    )
                    new_text = st.text_area(
                        "Your Review",
                        value=default_text,
                        placeholder="Share a concise review (10–600 characters)…",
                        max_chars=600,
                        key=f"rev_text_{product['id']}",
                    )
                    char_count = len((new_text or "").strip())
                    if char_count < 10:
                        st.caption(
                            f"{char_count} / 600 characters · Please write at least 10 characters about your experience."
                        )
                    else:
                        st.caption(f"{char_count} / 600 characters")

                    btn_label = "Update Review" if is_editing else "Submit Review"
                    submitted = st.button(
                        btn_label,
                        key=f"submit_rev_btn_{product['id']}",
                        type="primary",
                        use_container_width=True,
                        disabled=(char_count < 10),
                    )
                    if submitted:
                        if char_count < 10:
                            st.session_state[fb_key] = {
                                "success": False,
                                "error": "Please write at least 10 characters about your experience.",
                            }
                            st.rerun()
                        elif len((new_name or "").strip()) < 2:
                            st.session_state[fb_key] = {
                                "success": False,
                                "error": "Please enter a display name between 2 and 40 characters.",
                            }
                            st.rerun()
                        else:
                            if is_editing and existing_user_review:
                                res = update_review(
                                    review_id=int(existing_user_review["id"]),
                                    session_id=session_id,
                                    product_id=int(product["id"]),
                                    rating=int(new_rating),
                                    review_text=new_text,
                                    reviewer_name=new_name,
                                )
                                msg = "Your review has been updated."
                            else:
                                res = submit_review(
                                    session_id=session_id,
                                    product_id=int(product["id"]),
                                    rating=int(new_rating),
                                    review_text=new_text,
                                    reviewer_name=new_name,
                                )
                                msg = "Thank you — your review has been published."

                            if res.get("success"):
                                st.session_state.pop(edit_key, None)
                                st.session_state[fb_key] = {"success": True, "message": msg}
                                st.rerun()
                            else:
                                st.session_state[fb_key] = {
                                    "success": False,
                                    "error": res.get("error", "Unable to save review."),
                                }
                                st.rerun()

                if is_editing:
                    st.button(
                        "Cancel",
                        key=f"cancel_edit_rev_{product['id']}",
                        use_container_width=True,
                        on_click=_cancel_edit_review,
                        args=(int(product["id"]),),
                    )


def render_catalog_view(summary: dict[str, Any], session_id: str = "default-session") -> None:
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
                    Explore every organic and artisanal staple in stock, read customer reviews, or add items to your cart.
                </p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _render_cart_feedback(session_id)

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
                filter_mode=None,
            )
        with row1_c3:
            min_rating = st.selectbox(
                "Minimum Rating",
                options=[0.0, 3.5, 4.0, 4.5],
                format_func=lambda r: "Any rating" if r == 0 else f"{r:.1f}+ stars",
                key="cat_min_rating",
                filter_mode=None,
            )
        with row1_c4:
            sort_by = st.selectbox(
                "Sort By",
                options=list(SORT_LABELS.keys()),
                format_func=lambda k: SORT_LABELS[k],
                key="cat_sort",
                filter_mode=None,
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
    _sync_saved_filters()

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

    page_size = 24
    total_pages = max(1, math.ceil(len(products) / page_size))
    filter_sig = (search_text, category, price_min, price_max, organic_only, min_rating, sort_by)
    if st.session_state.get("_cat_filter_sig") != filter_sig:
        st.session_state["_cat_filter_sig"] = filter_sig
        st.session_state["cat_page"] = 1
    current_page = max(1, min(int(st.session_state.get("cat_page", 1)), total_pages))
    st.session_state["cat_page"] = current_page
    start_idx = (current_page - 1) * page_size
    page_products = products[start_idx : start_idx + page_size]

    reviews_map = get_reviews_for_products([p["id"] for p in page_products])

    for start in range(0, len(page_products), 3):
        cols = st.columns(3, gap="medium")
        for col, product in zip(cols, page_products[start : start + 3]):
            with col:
                _render_product_card(product, reviews_map.get(product["id"], []), session_id)

    if total_pages > 1:
        p_prev, p_info, p_next = st.columns([1.0, 2.0, 1.0], vertical_alignment="center")
        with p_prev:
            if st.button(
                "Previous",
                key="cat_page_prev",
                use_container_width=True,
                disabled=(current_page <= 1),
            ):
                st.session_state["cat_page"] = current_page - 1
                st.rerun()
        with p_info:
            st.markdown(
                f'<div style="text-align:center;font-size:0.84rem;color:#6B665C;">'
                f'Page <strong>{current_page}</strong> of <strong>{total_pages}</strong> '
                f'({start_idx + 1}–{min(start_idx + page_size, len(products))} of {len(products)})</div>',
                unsafe_allow_html=True,
            )
        with p_next:
            if st.button(
                "Next",
                key="cat_page_next",
                use_container_width=True,
                disabled=(current_page >= total_pages),
            ):
                st.session_state["cat_page"] = current_page + 1
                st.rerun()
