"""Orders dashboard, history, multi-item receipt cards, and empty state for Verdant Pantry."""

import html
from typing import Any

import streamlit as st

from src.ui.data import format_inr, get_all_orders


def _go_to_view(view_name: str) -> None:
    st.session_state["active_view"] = view_name


def _format_timestamp(ts: str | None) -> str:
    if not ts:
        return "—"
    return f"{ts} UTC"


def _render_dashboard(orders: list[dict[str, Any]]) -> None:
    total_orders = len(orders)
    total_items = sum(
        sum(int(item["quantity"]) for item in o.get("items", [])) for o in orders
    )
    total_spent = round(sum(float(o["total_amount"]) for o in orders), 2)
    latest_ts = _format_timestamp(orders[0]["ordered_at"]) if orders else "No orders yet"

    st.markdown(
        f"""
        <div class="vp-kpi-grid">
            <div class="vp-kpi-card">
                <div class="vp-kpi-label">Total Orders</div>
                <div class="vp-kpi-value">{total_orders}</div>
            </div>
            <div class="vp-kpi-card">
                <div class="vp-kpi-label">Items Purchased</div>
                <div class="vp-kpi-value">{total_items}</div>
            </div>
            <div class="vp-kpi-card">
                <div class="vp-kpi-label">Total Spent</div>
                <div class="vp-kpi-value vp-kpi-value-sage">{format_inr(total_spent)}</div>
            </div>
            <div class="vp-kpi-card">
                <div class="vp-kpi-label">Most Recent Order</div>
                <div class="vp-kpi-value-date">{html.escape(latest_ts)}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_empty_state() -> None:
    st.markdown(
        """
        <div class="vp-empty-orders">
            <h3 class="vp-empty-orders-title">Your order history is empty</h3>
            <p class="vp-empty-orders-sub">
                Browse the pantry catalog to add items to your cart, or ask Verdant
                to recommend items and preview an order for you.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _, btn_c1, btn_c2, _ = st.columns([1.2, 1.0, 1.0, 1.2], gap="medium")
    with btn_c1:
        st.button(
            "Explore Catalog",
            key="orders_empty_explore_catalog",
            type="primary",
            use_container_width=True,
            on_click=_go_to_view,
            args=("Catalog",),
        )
    with btn_c2:
        st.button(
            "Ask Verdant",
            key="orders_empty_ask_concierge",
            use_container_width=True,
            on_click=_go_to_view,
            args=("Concierge",),
        )


def _build_receipt_html(order: dict[str, Any]) -> str:
    """Build compact, safely escaped multi-item receipt HTML without blank lines or 4-space indents."""
    order_time = html.escape(_format_timestamp(order["ordered_at"]))
    total_str = html.escape(format_inr(order["total_amount"]))

    lines_html: list[str] = []
    for item in order.get("items", []):
        category = item.get("category")
        category_html = (
            f'<span class="vp-cat-tag">{html.escape(category.replace("-", " ").title())}</span>'
            if category
            else ""
        )
        organic_html = (
            '<span class="vp-badge-organic">Organic</span>'
            if item.get("is_organic")
            else ""
        )
        product_name = html.escape(item["product_name"])
        qty = int(item["quantity"])
        unit_str = html.escape(format_inr(item["unit_price"]))
        subtotal_str = html.escape(format_inr(item["subtotal"]))
        price_display = (
            f"{subtotal_str} ({unit_str} ea)" if qty > 1 else subtotal_str
        )

        lines_html.extend(
            [
                '<div class="vp-receipt-line">',
                "<div>",
                f'<div class="vp-receipt-item-name">{qty} &times; {product_name}</div>',
                '<div class="vp-receipt-item-meta">',
                f'<span class="vp-card-id">Item #{int(item["product_id"]):02d}</span>',
                category_html,
                organic_html,
                "</div>",
                "</div>",
                f'<div class="vp-receipt-line-price">{price_display}</div>',
                "</div>",
            ]
        )

    return "".join(
        [
            '<div class="vp-receipt-card">',
            '<div class="vp-receipt-head">',
            "<div>",
            '<div class="vp-receipt-brand">Verdant Pantry Receipt</div>',
            f'<div class="vp-receipt-num">Order #{int(order["id"]):02d}</div>',
            "</div>",
            f'<div class="vp-receipt-time">{order_time}</div>',
            "</div>",
            '<div class="vp-receipt-body">',
            *lines_html,
            "</div>",
            '<div class="vp-receipt-foot">',
            '<span class="vp-receipt-total-label">Order Total</span>',
            f'<span class="vp-receipt-total-val">{total_str}</span>',
            "</div>",
            "</div>",
        ]
    )


def _render_receipt_card(order: dict[str, Any]) -> None:
    st.markdown(_build_receipt_html(order), unsafe_allow_html=True)


def render_orders_view() -> None:
    """Render the Verdant Pantry Orders dashboard and itemized receipts from store.db."""
    st.markdown(
        """
        <div class="vp-catalog-header">
            <div>
                <h2 class="vp-catalog-title">Orders &amp; Receipts</h2>
                <p class="vp-catalog-sub">
                    Every confirmed purchase from Verdant or Catalog checkout, persisted in SQLite.
                </p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    orders = get_all_orders()
    _render_dashboard(orders)

    if not orders:
        _render_empty_state()
        return

    st.markdown(
        f'<div class="vp-results-meta">Showing <strong>{len(orders)}</strong> confirmed '
        f'order {"record" if len(orders) == 1 else "records"} (newest first)</div>',
        unsafe_allow_html=True,
    )

    for start in range(0, len(orders), 2):
        cols = st.columns(2, gap="medium")
        for col, order in zip(cols, orders[start : start + 2]):
            with col:
                _render_receipt_card(order)
