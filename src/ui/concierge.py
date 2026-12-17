"""Concierge landing page, conversational UI, HITL checkout preview, and tool trace."""

import html
from typing import Any, Callable

import streamlit as st

from src.agent import GroqRateLimitError, RATE_LIMIT_USER_MESSAGE, chat
from src.comparison import (
    build_product_comparison,
    extract_product_id_for_comparison,
    format_comparison_markdown,
)
from src.checkout import (
    cancel_preview,
    clear_cart,
    confirm_order,
    get_cart,
    get_latest_pending_preview,
    preview_order,
    save_chat_message,
    update_cart_item,
)
from src.tool_logging import get_recent_tool_logs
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


def _on_preview_order(session_id: str) -> None:
    res = preview_order(session_id)
    if res.get("success"):
        st.session_state["checkout_feedback"] = None
    else:
        st.session_state["checkout_feedback"] = res


def _on_confirm_purchase(session_id: str, preview_id: str, idempotency_key: str) -> None:
    res = confirm_order(session_id, preview_id, idempotency_key)
    st.session_state["checkout_feedback"] = res


def _on_cancel_preview(session_id: str, preview_id: str) -> None:
    cancel_preview(session_id, preview_id)
    st.session_state["checkout_feedback"] = {
        "info": "Order preview cancelled. Your cart items are still saved."
    }


def _on_clear_cart(session_id: str) -> None:
    clear_cart(session_id)
    st.session_state["checkout_feedback"] = None


def _on_remove_cart_item(session_id: str, product_id: int) -> None:
    update_cart_item(session_id, product_id, 0)
    # Invalidate any stale pending preview so user generates a fresh preview if cart changed.
    pending = get_latest_pending_preview(session_id)
    if pending:
        cancel_preview(session_id, pending["preview_id"])
    st.session_state["checkout_feedback"] = None


def _render_landing_hero() -> None:
    """Render the editorial welcome card and curated prompt chips when chat is empty."""
    st.markdown(
        """
        <div class="vp-hero-card">
            <span class="vp-hero-eyebrow">Ask Verdant</span>
            <h2 class="vp-hero-title">Hi! I'm Verdant, your grocery shopping assistant.</h2>
            <p class="vp-hero-desc">
                Ask for products by ingredient, dietary preference, price ceiling, or rating.
                Add items to your cart and review an authoritative Order Preview before confirming purchase.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="vp-prompt-header">Start a conversation with Verdant</div>', unsafe_allow_html=True)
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


def _render_checkout_feedback() -> None:
    feedback = st.session_state.get("checkout_feedback")
    if not feedback:
        return
    if feedback.get("success") and feedback.get("order"):
        order = feedback["order"]
        replay_note = " (idempotent replay)" if feedback.get("idempotent_replay") else ""
        st.success(
            f"Order #{order['id']:02d} confirmed{replay_note} — "
            f"Total: {format_inr(order['total_amount'])}. View full receipt in Orders."
        )
    elif feedback.get("info"):
        st.info(feedback["info"])
    elif feedback.get("error"):
        st.error(feedback["error"])


def _render_cart_and_preview_panel(session_id: str) -> None:
    """Render session-scoped SQLite Cart and Human-in-the-Loop Order Preview."""
    _render_checkout_feedback()

    preview = get_latest_pending_preview(session_id)
    if preview:
        with st.container(border=True, key="vp_order_preview_card"):
            st.markdown(
                '<div class="vp-panel-title">Order Preview</div>'
                '<div class="vp-panel-sub">Review authoritative SQLite prices and stock before confirming</div>',
                unsafe_allow_html=True,
            )
            preview_lines_html: list[str] = []
            for item in preview["items"]:
                name_esc = html.escape(item["product_name"])
                unit_esc = html.escape(format_inr(item["unit_price"]))
                sub_esc = html.escape(format_inr(item["subtotal"]))
                pid = int(item["product_id"])
                qty = int(item["quantity"])
                stock = int(item["stock_at_preview"])
                preview_lines_html.append(
                    "".join(
                        [
                            '<div class="vp-preview-item">',
                            '<div class="vp-preview-item-info">',
                            f'<div class="vp-preview-item-name">{name_esc}</div>',
                            f'<div class="vp-preview-item-meta">Product #{pid:02d} &middot; Qty: {qty} &times; {unit_esc} &middot; Stock: {stock}</div>',
                            "</div>",
                            f'<div class="vp-preview-item-subtotal">{sub_esc}</div>',
                            "</div>",
                        ]
                    )
                )
            total_esc = html.escape(format_inr(preview["total_amount"]))
            st.markdown(
                "".join(
                    [
                        *preview_lines_html,
                        '<div class="vp-preview-total-row">',
                        "<span>Total Payable</span>",
                        f'<span class="vp-preview-item-subtotal">{total_esc}</span>',
                        "</div>",
                    ]
                ),
                unsafe_allow_html=True,
            )
            st.caption(f"Preview expires at {preview['expires_at']} UTC")

            pid_token = preview["preview_id"]
            c_confirm, c_cancel = st.columns(2, gap="small")
            with c_confirm:
                st.button(
                    "Confirm Purchase",
                    key=f"confirm_purchase_btn_{pid_token}",
                    type="primary",
                    use_container_width=True,
                    on_click=_on_confirm_purchase,
                    args=(session_id, preview["preview_id"], preview["idempotency_key"]),
                )
            with c_cancel:
                st.button(
                    "Cancel Preview",
                    key=f"cancel_preview_btn_{pid_token}",
                    use_container_width=True,
                    on_click=_on_cancel_preview,
                    args=(session_id, preview["preview_id"]),
                )

    cart = get_cart(session_id)
    items = cart.get("items", []) if cart.get("success") else []
    with st.container(border=True, key="vp_cart_card"):
        st.markdown(
            f'<div class="vp-panel-title">Your Cart ({cart.get("total_units", 0)})</div>'
            '<div class="vp-panel-sub">Persisted per session in SQLite</div>',
            unsafe_allow_html=True,
        )
        if not items:
            st.caption("Your cart is empty. Ask Verdant or add items from the Catalog.")
            st.button(
                "Preview Order",
                key="preview_order_btn",
                type="primary",
                use_container_width=True,
                on_click=_on_preview_order,
                args=(session_id,),
            )
        else:
            for item in items:
                col_info, col_rm = st.columns([3.4, 1.0], vertical_alignment="center")
                with col_info:
                    avail = (
                        f"In stock ({item['stock_quantity']})"
                        if item["in_stock"]
                        else f"Low stock ({item['stock_quantity']})"
                    )
                    st.markdown(
                        f"**{item['quantity']} × {html.escape(item['product_name'])}**  \n"
                        f"<span style='font-size:0.78rem;color:#6B665C;'>"
                        f"{format_inr(item['subtotal'])} · {avail}</span>",
                        unsafe_allow_html=True,
                    )
                with col_rm:
                    st.button(
                        "Remove",
                        key=f"cart_rm_{item['product_id']}",
                        use_container_width=True,
                        on_click=_on_remove_cart_item,
                        args=(session_id, item["product_id"]),
                    )

            st.markdown(f"**Cart Total:** {format_inr(cart['total_amount'])}")
            c_prev, c_clr = st.columns(2, gap="small")
            with c_prev:
                st.button(
                    "Preview Order",
                    key="preview_order_btn",
                    type="primary",
                    use_container_width=True,
                    on_click=_on_preview_order,
                    args=(session_id,),
                )
            with c_clr:
                st.button(
                    "Clear Cart",
                    key="clear_cart_btn",
                    use_container_width=True,
                    on_click=_on_clear_cart,
                    args=(session_id,),
                )


def _render_context_panel(summary: dict[str, Any], session_id: str) -> None:
    """Render Cart/Preview, Pantry Spotlight, and Recent Orders in the right panel."""
    _render_cart_and_preview_panel(session_id)

    featured = get_featured_products(limit=3)
    recent_orders = get_recent_orders(limit=5)

    spotlight_items_html = ""
    for item in featured:
        if item["review_count"] > 0:
            rev_word = "review" if item["review_count"] == 1 else "reviews"
            spotlight_rating = (
                f'<span class="vp-rating-amber">&#9733; {item["average_rating"]:.2f}</span>'
                f'<span>({item["review_count"]} {rev_word})</span>'
            )
        else:
            spotlight_rating = "<span>No reviews yet</span>"
        spotlight_items_html += (
            '<div class="vp-spotlight-item">'
            '<div class="vp-spotlight-top">'
            f'<span class="vp-item-name">{html.escape(item["name"])}</span>'
            f'<span class="vp-item-price">{format_inr(item["price"])}</span>'
            "</div>"
            '<div class="vp-item-meta">'
            '<span class="vp-badge-organic">Organic</span>'
            f'<span>{html.escape(item["category"])}</span>'
            f"{spotlight_rating}"
            "</div>"
            f'<div style="font-size: 0.78rem; color: #6B665C; line-height: 1.4;">'
            f'{html.escape(item["description"])}</div>'
            "</div>"
        )

    st.markdown(
        f"""
        <div class="vp-panel-card">
            <div class="vp-panel-title">Pantry Spotlight</div>
            <div class="vp-panel-sub">Highest-rated organic picks in stock</div>
            {spotlight_items_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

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
            "No orders placed yet. Add items to your cart and confirm an order."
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


def _render_tool_trace(session_id: str) -> None:
    """Render centralized SQLite tool execution logs inside an expander."""
    with st.expander("Agent Tool Trace"):
        logs = get_recent_tool_logs(session_id=session_id, limit=15)
        if not logs:
            st.caption("No tool executions recorded for this session yet.")
        else:
            table_rows = [
                {
                    "Tool": log["tool_name"],
                    "Execution Time": f"{log['execution_time_ms']:.1f} ms",
                    "Status": log["status"],
                }
                for log in logs
            ]
            st.table(table_rows)


def render_concierge_view(
    summary: dict[str, Any],
    get_agent_fn: Callable[[], Any],
    session_id: str = "default-session",
) -> None:
    """Render the split Concierge workspace, message history, tool trace, and chat input."""
    col_chat, col_context = st.columns([1.65, 1.0], gap="large")

    user_input = st.chat_input("Ask Verdant about groceries...")
    prompt = user_input or st.session_state.pop("pending_prompt", None)

    with col_chat:
        if not st.session_state.messages and not prompt:
            _render_landing_hero()
        else:
            for msg in st.session_state.messages:
                avatar = ":material/person:" if msg["role"] == "user" else ":material/eco:"
                with st.chat_message(msg["role"], avatar=avatar):
                    st.markdown(msg["content"])

    if prompt:
        st.session_state["checkout_feedback"] = None
        st.session_state.messages.append({"role": "user", "content": prompt})
        save_chat_message(session_id, "user", prompt)
        with col_chat:
            with st.chat_message("user", avatar=":material/person:"):
                st.markdown(prompt)

            with st.chat_message("assistant", avatar=":material/eco:"):
                with st.status("Consulting Verdant Pantry catalog…", expanded=False) as status:
                    try:
                        reply = chat(get_agent_fn(), st.session_state.messages, session_id=session_id)
                        status.update(label="Response ready", state="complete", expanded=False)
                    except GroqRateLimitError:
                        comp_pid = extract_product_id_for_comparison(prompt)
                        comp = build_product_comparison(comp_pid) if comp_pid else None
                        if comp is not None:
                            status.update(label="Showing catalog comparison", state="complete", expanded=False)
                            reply = format_comparison_markdown(
                                comp,
                                note="Live AI commentary is temporarily unavailable due to usage limits; showing live catalog data.",
                            )
                        else:
                            status.update(label="AI assistant temporarily unavailable", state="error", expanded=False)
                            reply = RATE_LIMIT_USER_MESSAGE
                    except Exception:
                        comp_pid = extract_product_id_for_comparison(prompt)
                        comp = build_product_comparison(comp_pid) if comp_pid else None
                        if comp is not None:
                            status.update(label="Showing catalog comparison", state="complete", expanded=False)
                            reply = format_comparison_markdown(
                                comp,
                                note="Showing live catalog data directly from Verdant Pantry.",
                            )
                        else:
                            status.update(label="Unable to complete request", state="error", expanded=False)
                            reply = (
                                "Sorry, I couldn't complete that request right now. "
                                "Please try again or browse the Catalog directly."
                            )
                st.markdown(reply)

        st.session_state.messages.append({"role": "assistant", "content": reply})
        save_chat_message(session_id, "assistant", reply)
        st.rerun()

    with col_context:
        _render_context_panel(summary, session_id)

    _render_tool_trace(session_id)
