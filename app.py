"""Streamlit UI entry point for Verdant Pantry. Run with: uv run streamlit run app.py"""

import os
import uuid

import streamlit as st

from src.agent import build_agent, ensure_database
from src.checkout import ensure_session, load_chat_messages
from src.ui.catalog import render_catalog_view
from src.ui.components import (
    render_api_key_notice,
    render_footer,
    render_header,
    render_sidebar,
)
from src.ui.concierge import render_concierge_view
from src.ui.data import get_store_summary
from src.ui.orders import render_orders_view
from src.ui.styles import inject_styles

st.set_page_config(
    page_title="Verdant Pantry",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

ensure_database()

if "session_id" not in st.session_state:
    st.session_state.session_id = f"vp-{uuid.uuid4().hex[:12]}"
ensure_session(st.session_state.session_id)

if "messages" not in st.session_state:
    st.session_state.messages = load_chat_messages(st.session_state.session_id, limit=8)

if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

if "active_view" not in st.session_state:
    st.session_state.active_view = "Concierge"


@st.cache_resource
def get_agent():
    return build_agent()


inject_styles()
summary = get_store_summary()
render_sidebar(summary, st.session_state.session_id)
active_view = render_header(summary)

if active_view == "Concierge":
    if not os.getenv("GROQ_API_KEY"):
        render_api_key_notice()
        st.stop()
    render_concierge_view(summary, get_agent, st.session_state.session_id)
elif active_view == "Catalog":
    render_catalog_view(summary, st.session_state.session_id)
elif active_view == "Orders":
    render_orders_view()

render_footer(active_view)
