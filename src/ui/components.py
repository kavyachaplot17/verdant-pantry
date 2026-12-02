"""Shared header, sidebar, and status components for Verdant Pantry."""

import html
import os
from typing import Any

import streamlit as st

from src.agent import MODEL_NAME


def render_header(summary: dict[str, Any]) -> str:
    """Render the compact Verdant Pantry branded header and top navigation."""
    col_brand, col_nav = st.columns([1.8, 1.0], vertical_alignment="center")

    with col_brand:
        st.markdown(
            f"""
            <div class="vp-wordmark-row">
                <span class="vp-wordmark">Verdant <span class="vp-wordmark-accent">Pantry</span></span>
                <span class="vp-header-sub">
                    Organic Grocery Concierge &middot; {summary['total_products']} curated items
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_nav:
        selected = st.segmented_control(
            "Workspace View",
            options=["Concierge", "Catalog", "Orders"],
            key="active_view",
            label_visibility="collapsed",
        )

    if selected:
        st.session_state["last_active_view"] = selected
    active = selected or st.session_state.get("last_active_view", "Concierge")

    st.markdown(
        '<div style="border-bottom: 1px solid #E6E0D4; margin: 0.35rem 0 1.25rem 0;"></div>',
        unsafe_allow_html=True,
    )
    return active


def render_sidebar(summary: dict[str, Any]) -> None:
    """Render the Verdant Pantry utility sidebar backed by live SQLite data."""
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
                    <div class="vp-stat-value">{summary['organic_products']}</div>
                    <div class="vp-stat-label">Organic</div>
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

        st.markdown('<div class="vp-sidebar-section-label">Concierge Engine</div>', unsafe_allow_html=True)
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


def render_api_key_notice() -> None:
    """Display a styled configuration notice when GROQ_API_KEY is missing."""
    st.markdown(
        """
        <div class="vp-notice-card">
            <strong>Groq API Key Required</strong><br>
            <code>GROQ_API_KEY</code> is not set in your environment. Add it to your
            <code>.env</code> file in the project root and reload the page to activate the AI concierge.
        </div>
        """,
        unsafe_allow_html=True,
    )
