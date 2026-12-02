"""Streamlit UI entry point for Verdant Pantry. Run with: uv run streamlit run app.py"""

import os

import streamlit as st

from src.agent import build_agent
from src.ui.catalog import render_catalog_view
from src.ui.components import (
    render_api_key_notice,
    render_header,
    render_sidebar,
)
from src.ui.concierge import render_concierge_view
from src.ui.data import get_store_summary
from src.ui.orders import render_orders_view
from src.ui.styles import inject_styles

st.set_page_config(
    page_title="Verdant Pantry — Organic Grocery Concierge",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "messages" not in st.session_state:
    st.session_state.messages = []

if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

if "active_view" not in st.session_state:
    st.session_state.active_view = "Concierge"


@st.cache_resource
def get_agent():
    return build_agent()


inject_styles()
summary = get_store_summary()
render_sidebar(summary)
active_view = render_header(summary)

if active_view == "Concierge":
    if not os.getenv("GROQ_API_KEY"):
        render_api_key_notice()
        st.stop()
    render_concierge_view(summary, get_agent)
elif active_view == "Catalog":
    render_catalog_view(summary)
elif active_view == "Orders":
    render_orders_view()
