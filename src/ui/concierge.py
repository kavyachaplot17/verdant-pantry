"""Concierge landing page, conversational UI, and live pantry context panel."""

import html
from typing import Any, Callable

import streamlit as st

from src.agent import chat
from src.ui.data import format_inr, get_featured_products, get_recent_orders

CURATED_PROMPTS = [
    {
        "label": "Honey",
        "prompt": "Find me organic honey under ₹500 with 4.5+ rating",
    },
    {
        "label": "Snacks",
        "prompt": "Show organic snacks under ₹350",
    },
    {
        "label": "Coffee",
        "prompt": "What's the best rated coffee?",
    },
    {
        "label": "Dairy Alternatives",
        "prompt": "Find dairy alternatives rated 4.5 or higher",
    },
    {
        "label": "Grains",
        "prompt": "Cheapest grains you have?",
    },
]


def _render_landing_hero() -> None:
    """Render the editorial welcome card and curated prompt chips when chat is empty."""
    st.markdown(
        """
        <div class="vp-hero-card">
            <span class="vp-hero-eyebrow">AI Shopping Concierge</span>
            <h2 class="vp-hero-title">Thoughtfully sourced pantry staples, tailored to your basket.</h2>
            <p class="vp-hero-desc">
                Ask for products by ingredient, dietary preference, price ceiling, or customer rating.
                When you are ready, ask the concierge to place your order directly.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="vp-prompt-header">Try a curated request</div>', unsafe_allow_html=True)
    cols = st.columns(2)
    for idx, item in enumerate(CURATED_PROMPTS):
        with cols[idx % 2]:
            if st.button(
                f"{item['label']} — {item['prompt']}",
                key=f"curated_prompt_{idx}",
                use_container_width=True,
            ):
                st.session_state.pending_prompt = item["prompt"]
                st.rerun()


def _render_context_panel(summary: dict[str, Any]) -> None:
    """Render the right-hand pantry spotlight and recent orders from store.db."""
    featured = get_featured_products(limit=3)
    recent_orders = get_recent_orders(limit=5)

    # Top-Rated Organic Spotlight
    spotlight_items_html = ""
    for item in featured:
        spotlight_items_html += (
            '<div class="vp-spotlight-item">'
            '<div class="vp-spotlight-top">'
            f'<span class="vp-item-name">{html.escape(item["name"])}</span>'
            f'<span class="vp-item-price">{format_inr(item["price"])}</span>'
            "</div>"
            '<div class="vp-item-meta">'
            '<span class="vp-badge-organic">Organic</span>'
            f'<span>{html.escape(item["category"])}</span>'
            f'<span class="vp-rating-amber">&#9733; {item["average_rating"]:.2f}</span>'
            f'<span>({item["review_count"]} demo notes)</span>'
            "</div>"
            f'<div style="font-size: 0.78rem; color: #6B665C; line-height: 1.4;">'
            f'{html.escape(item["description"])}</div>'
            "</div>"
        )

    st.markdown(
        f"""
        <div class="vp-panel-card">
            <div class="vp-panel-title">Pantry Spotlight</div>
            <div class="vp-panel-sub">Highest-rated organic picks from our catalog</div>
            {spotlight_items_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Live Recent Orders Summary
    if recent_orders:
        orders_html = "".join(
            '<div class="vp-order-row">'
            '<div>'
            f'<span class="vp-order-id">#{o["id"]}</span>'
            f'<span>{html.escape(o["product_name"])}</span>'
            "</div>"
            f'<span class="vp-item-price">{format_inr(o["price"])}</span>'
            "</div>"
            for o in recent_orders
        )
        total_html = (
            '<div class="vp-order-total">'
            f'<span>All Orders ({summary["order_count"]})</span>'
            f'<span class="vp-item-price">{format_inr(summary["orders_total"])}</span>'
            "</div>"
        )
    else:
        orders_html = (
            '<div style="font-size: 0.83rem; color: #6B665C; padding: 0.4rem 0;">'
            "No orders placed yet. Ask the concierge to order any product you like."
            "</div>"
        )
        total_html = ""

    st.markdown(
        f"""
        <div class="vp-panel-card">
            <div class="vp-panel-title">Recent Orders</div>
            <div class="vp-panel-sub">Persisted live in store.db</div>
            {orders_html}
            {total_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_concierge_view(summary: dict[str, Any], get_agent_fn: Callable[[], Any]) -> None:
    """Render the split Concierge workspace, message history, and chat input."""
    col_chat, col_context = st.columns([1.65, 1.0], gap="large")

    user_input = st.chat_input("Ask for organic honey, compare ratings, or place an order…")
    prompt = user_input or st.session_state.pop("pending_prompt", None)

    with col_context:
        _render_context_panel(summary)

    with col_chat:
        if not st.session_state.messages and not prompt:
            _render_landing_hero()
        else:
            for msg in st.session_state.messages:
                avatar = ":material/person:" if msg["role"] == "user" else ":material/eco:"
                with st.chat_message(msg["role"], avatar=avatar):
                    st.markdown(msg["content"])

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with col_chat:
            with st.chat_message("user", avatar=":material/person:"):
                st.markdown(prompt)

            with st.chat_message("assistant", avatar=":material/eco:"):
                with st.status("Consulting Verdant Pantry catalog…", expanded=False) as status:
                    try:
                        reply = chat(get_agent_fn(), st.session_state.messages)
                        status.update(label="Response ready", state="complete", expanded=False)
                    except Exception as exc:
                        status.update(label="Unable to complete request", state="error", expanded=False)
                        reply = f"Sorry, something went wrong: `{exc}`"
                st.markdown(reply)

        st.session_state.messages.append({"role": "assistant", "content": reply})
        st.rerun()
