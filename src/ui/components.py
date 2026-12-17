"""Shared header, sidebar, and status components for Verdant Pantry."""

import html
import os
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

from src.agent import MODEL_NAME
from src.checkout import clear_chat_messages, get_cart

_NAV_ITEMS = (
    ("Concierge", "Verdant"),
    ("Catalog", "Catalog"),
    ("Orders", "Orders"),
)
_VIEW_OPTIONS = tuple(view_id for view_id, _ in _NAV_ITEMS)


def _set_active_view(view_name: str) -> None:
    st.session_state["active_view"] = view_name


def _scroll_to_top_on_view_change(active_view: str) -> None:
    prev_view = st.session_state.get("_prev_rendered_view")
    if prev_view is not None and prev_view != active_view:
        components.html(
            """
            <script>
            (function () {
                function scrollTopAll() {
                    const doc = window.parent.document;
                    window.parent.scrollTo({ top: 0, behavior: "instant" });
                    if (doc.documentElement) { doc.documentElement.scrollTop = 0; }
                    if (doc.body) { doc.body.scrollTop = 0; }
                    const containers = doc.querySelectorAll(
                        'section[data-testid="stMain"], [data-testid="stAppViewContainer"], section.main, .main'
                    );
                    containers.forEach((el) => { el.scrollTop = 0; });
                }
                scrollTopAll();
                window.parent.requestAnimationFrame(scrollTopAll);
                setTimeout(scrollTopAll, 60);
            })();
            </script>
            """,
            height=0,
        )
    st.session_state["_prev_rendered_view"] = active_view


def render_header(summary: dict[str, Any]) -> str:
    """Render the compact Verdant Pantry branded header and deterministic top navigation."""
    active = st.session_state.get("active_view", "Concierge")
    if active not in _VIEW_OPTIONS:
        active = "Concierge"
        st.session_state["active_view"] = active

    col_brand, col_nav = st.columns([1.45, 1.15], vertical_alignment="center")

    with col_brand:
        st.markdown(
            """
            <div class="vp-wordmark-stack">
                <div class="vp-wordmark">Verdant <span class="vp-wordmark-accent">Pantry</span></div>
                <div class="vp-header-sub">Your everyday grocery companion.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_nav:
        nav_cols = st.columns([1.15, 1.05, 1.0], gap="small")
        for col, (view_id, view_label) in zip(nav_cols, _NAV_ITEMS):
            with col:
                st.button(
                    view_label,
                    key=f"nav_btn_{view_id}",
                    type="primary" if active == view_id else "secondary",
                    use_container_width=True,
                    on_click=_set_active_view,
                    args=(view_id,),
                )

    st.markdown(
        '<div style="border-bottom: 1px solid #E6E0D4; margin: 0.35rem 0 1.25rem 0;"></div>',
        unsafe_allow_html=True,
    )
    return active


def render_sidebar(summary: dict[str, Any], session_id: str = "default-session") -> None:
    """Render the Verdant Pantry utility sidebar backed by live SQLite data."""
    cart = get_cart(session_id)
    cart_units = int(cart.get("total_units", 0)) if cart.get("success") else 0

    with st.sidebar:
        st.markdown(
            """
            <div class="vp-sidebar-brand">
                <div class="vp-sidebar-brand-title">Verdant Pantry</div>
                <div class="vp-sidebar-brand-sub">Artisanal &amp; Organic Market</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("New Conversation", use_container_width=True, type="primary"):
            st.session_state.messages = []
            st.session_state.pending_prompt = None
            clear_chat_messages(session_id)
            st.rerun()

        st.markdown('<div class="vp-sidebar-section-label">Pantry Snapshot</div>', unsafe_allow_html=True)
        st.markdown(
            f"""
            <div class="vp-stat-grid">
                <div class="vp-stat-tile">
                    <div class="vp-stat-value">{summary['total_products']}</div>
                    <div class="vp-stat-label">Products</div>
                </div>
                <div class="vp-stat-tile">
                    <div class="vp-stat-value">{cart_units}</div>
                    <div class="vp-stat-label">In Cart</div>
                </div>
                <div class="vp-stat-tile">
                    <div class="vp-stat-value">{summary['review_count']}</div>
                    <div class="vp-stat-label">Reviews</div>
                </div>
                <div class="vp-stat-tile">
                    <div class="vp-stat-value">{summary['order_count']}</div>
                    <div class="vp-stat-label">Orders</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="vp-sidebar-section-label">Aisles in Stock</div>', unsafe_allow_html=True)
        pills_html = "".join(
            f'<span class="vp-cat-pill">{html.escape(c["category"])}'
            f'<span class="vp-cat-count">{c["count"]}</span></span>'
            for c in summary["categories"]
        )
        st.markdown(f'<div class="vp-cat-wrap">{pills_html}</div>', unsafe_allow_html=True)

        st.markdown('<div class="vp-sidebar-section-label">Verdant Engine</div>', unsafe_allow_html=True)
        has_key = bool(os.getenv("GROQ_API_KEY"))
        dot_cls = "vp-dot-ok" if has_key else "vp-dot-warn"
        status_label = "Connected" if has_key else "API Key Missing"
        st.markdown(
            f"""
            <div class="vp-engine-card">
                <div><span class="{dot_cls}"></span><strong>{status_label}</strong></div>
                <div style="color: #6B665C; font-size: 0.72rem; margin-top: 0.25rem;">
                    Model: <code>{html.escape(MODEL_NAME)}</code>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_footer(active_view: str | None = None) -> None:
    """Render a discreet application footer and reset scroll after view changes."""
    st.markdown(
        """
        <div class="vp-footer">
            This experience uses illustrative product and review data.
        </div>
        """,
        unsafe_allow_html=True,
    )
    if active_view is not None:
        _scroll_to_top_on_view_change(active_view)


def render_api_key_notice() -> None:
    """Display a styled configuration notice when GROQ_API_KEY is missing."""
    st.markdown(
        """
        <div class="vp-notice-card">
            <strong>Groq API Key Required</strong><br>
            <code>GROQ_API_KEY</code> is not set in your environment. Add it to your
            <code>.env</code> file in the project root and reload the page to activate Verdant.
        </div>
        """,
        unsafe_allow_html=True,
    )
