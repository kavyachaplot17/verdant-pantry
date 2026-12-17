"""Design tokens and custom CSS for Verdant Pantry."""

import streamlit as st

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600;9..144,700&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

:root {
    --vp-bg: #FAF8F4;
    --vp-surface: #FFFFFF;
    --vp-oat: #F2EDE3;
    --vp-oat-deep: #E8E1D3;
    --vp-sage: #1E4D3B;
    --vp-sage-hover: #163A2C;
    --vp-sage-tint: #EAF2EE;
    --vp-amber: #C98A2B;
    --vp-amber-tint: #FBF4E6;
    --vp-ink: #1C1B18;
    --vp-muted: #6B665C;
    --vp-border: #E6E0D4;
    --vp-radius-lg: 16px;
    --vp-radius-md: 12px;
    --vp-radius-sm: 8px;
}

/* Base Canvas & Typography */
html, body, [class*="css"], .stApp {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--vp-ink);
    background-color: var(--vp-bg);
}

.stApp > header {
    background-color: transparent !important;
}

.block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 5rem !important;
    max-width: 1320px !important;
}

h1, h2, h3, .vp-serif {
    font-family: 'Fraunces', Georgia, serif !important;
    color: var(--vp-ink) !important;
    letter-spacing: -0.02em;
}

/* Sidebar Styling */
[data-testid="stSidebar"] {
    background-color: var(--vp-oat) !important;
    border-right: 1px solid var(--vp-border);
}

[data-testid="stSidebar"] > div:first-child {
    padding-top: 1.25rem;
}

.vp-sidebar-brand {
    padding-bottom: 0.9rem;
    margin-bottom: 1rem;
    border-bottom: 1px solid var(--vp-border);
}

.vp-sidebar-brand-title {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 1.3rem;
    font-weight: 600;
    color: var(--vp-sage);
    margin: 0;
    line-height: 1.2;
}

.vp-sidebar-brand-sub {
    font-size: 0.78rem;
    color: var(--vp-muted);
    margin-top: 0.2rem;
}

.vp-sidebar-section-label {
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--vp-muted);
    margin: 1.15rem 0 0.5rem 0;
}

.vp-stat-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.55rem;
}

.vp-stat-tile {
    background: var(--vp-surface);
    border: 1px solid var(--vp-border);
    border-radius: var(--vp-radius-sm);
    padding: 0.65rem 0.75rem;
}

.vp-stat-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.05rem;
    font-weight: 500;
    color: var(--vp-ink);
    line-height: 1.2;
}

.vp-stat-label {
    font-size: 0.72rem;
    color: var(--vp-muted);
    margin-top: 0.15rem;
}

.vp-cat-wrap {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
}

.vp-cat-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    background: var(--vp-surface);
    border: 1px solid var(--vp-border);
    border-radius: 999px;
    padding: 0.22rem 0.6rem;
    font-size: 0.74rem;
    color: var(--vp-ink);
}

.vp-cat-count {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem;
    color: var(--vp-muted);
}

.vp-engine-card {
    background: var(--vp-surface);
    border: 1px solid var(--vp-border);
    border-radius: var(--vp-radius-md);
    padding: 0.7rem 0.85rem;
    font-size: 0.78rem;
}

.vp-dot-ok, .vp-dot-warn {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    margin-right: 0.4rem;
}

.vp-dot-ok { background-color: #236B4B; }
.vp-dot-warn { background-color: #B43C2E; }

/* Branded Header */
.vp-header-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 0.85rem;
    margin-bottom: 1.1rem;
    border-bottom: 1px solid var(--vp-border);
}

.vp-wordmark-row {
    display: flex;
    align-items: baseline;
    gap: 0.75rem;
    flex-wrap: wrap;
}

.vp-wordmark-stack {
    display: flex;
    flex-direction: column;
    gap: 0.18rem;
}

.vp-wordmark {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 1.75rem;
    font-weight: 600;
    color: var(--vp-ink);
    line-height: 1.1;
}

.vp-wordmark-accent {
    color: var(--vp-sage);
}

.vp-header-sub {
    font-size: 0.86rem;
    color: var(--vp-muted);
}

.vp-footer {
    margin-top: 2.25rem;
    padding-top: 0.85rem;
    border-top: 1px solid var(--vp-border);
    font-size: 0.78rem;
    color: var(--vp-muted);
    text-align: center;
}

/* Segmented Control Navigation */
[data-testid="stSegmentedControl"] {
    background-color: var(--vp-oat) !important;
    border-radius: 999px !important;
    padding: 0.2rem !important;
    border: 1px solid var(--vp-border) !important;
}

[data-testid="stSegmentedControl"] button {
    border-radius: 999px !important;
    font-weight: 500 !important;
    font-size: 0.84rem !important;
}

/* Buttons */
.stButton > button {
    border-radius: var(--vp-radius-sm) !important;
    font-weight: 500 !important;
    font-size: 0.86rem !important;
    transition: all 0.15s ease !important;
}

.stButton > button[kind="primary"] {
    background-color: var(--vp-sage) !important;
    border-color: var(--vp-sage) !important;
    color: #FFFFFF !important;
}

.stButton > button[kind="primary"]:hover {
    background-color: var(--vp-sage-hover) !important;
    border-color: var(--vp-sage-hover) !important;
}

.stButton > button[kind="secondary"] {
    background-color: var(--vp-surface) !important;
    border: 1px solid var(--vp-border) !important;
    color: var(--vp-ink) !important;
}

.stButton > button[kind="secondary"]:hover {
    border-color: var(--vp-sage) !important;
    background-color: var(--vp-sage-tint) !important;
    color: var(--vp-sage) !important;
}

/* Top Navigation Buttons — prevent label ellipsis/clipping */
[class*="st-key-nav_btn_"] button {
    padding-left: 0.65rem !important;
    padding-right: 0.65rem !important;
    white-space: nowrap !important;
    min-width: fit-content !important;
}

[class*="st-key-nav_btn_"] button p,
[class*="st-key-nav_btn_"] button [data-testid="stMarkdownContainer"] {
    white-space: nowrap !important;
    overflow: visible !important;
    text-overflow: unset !important;
}

/* Non-editable Selectbox Dropdowns: hide text caret and I-beam cursor */
[data-testid="stSelectbox"] [data-baseweb="select"],
[data-testid="stSelectbox"] [data-baseweb="select"] * {
    cursor: pointer !important;
}

[data-testid="stSelectbox"] [data-baseweb="select"] input {
    caret-color: transparent !important;
    cursor: pointer !important;
}

/* Ask Verdant Hero Landing */
.vp-hero-card {
    background: var(--vp-surface);
    border: 1px solid var(--vp-border);
    border-radius: var(--vp-radius-lg);
    padding: 1.75rem 1.85rem;
    margin-bottom: 1.1rem;
    box-shadow: 0 2px 10px rgba(28, 27, 24, 0.03);
}

.vp-hero-eyebrow {
    display: inline-block;
    background: var(--vp-sage-tint);
    color: var(--vp-sage);
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    padding: 0.28rem 0.7rem;
    border-radius: 999px;
    margin-bottom: 0.85rem;
}

.vp-hero-title {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 1.95rem;
    font-weight: 600;
    color: var(--vp-ink);
    line-height: 1.2;
    margin: 0 0 0.55rem 0;
}

.vp-hero-desc {
    font-size: 0.94rem;
    color: var(--vp-muted);
    line-height: 1.55;
    margin: 0;
    max-width: 60ch;
}

.vp-prompt-header {
    font-size: 0.74rem;
    font-weight: 700;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    color: var(--vp-muted);
    margin: 0.5rem 0 0.65rem 0;
}

/* Chat Messages */
[data-testid="stChatMessage"] {
    background-color: var(--vp-surface) !important;
    border: 1px solid var(--vp-border) !important;
    border-radius: var(--vp-radius-md) !important;
    padding: 1rem 1.15rem !important;
    margin-bottom: 0.75rem !important;
    box-shadow: 0 1px 4px rgba(28, 27, 24, 0.025);
}

[data-testid="stChatMessage"] table {
    width: 100%;
    border-collapse: collapse;
    margin: 0.65rem 0;
    font-size: 0.86rem;
    font-variant-numeric: tabular-nums;
}

[data-testid="stChatMessage"] th {
    background-color: var(--vp-oat);
    color: var(--vp-ink);
    font-weight: 600;
    text-align: left;
    padding: 0.5rem 0.65rem;
    border-bottom: 1px solid var(--vp-border);
}

[data-testid="stChatMessage"] td {
    padding: 0.48rem 0.65rem;
    border-bottom: 1px solid var(--vp-border);
}

/* Chat Input */
[data-testid="stChatInput"] {
    border-radius: var(--vp-radius-md) !important;
}

[data-testid="stChatInput"] > div {
    background-color: var(--vp-surface) !important;
    border: 1px solid var(--vp-border) !important;
    border-radius: var(--vp-radius-md) !important;
    box-shadow: 0 2px 12px rgba(28, 27, 24, 0.05) !important;
}

[data-testid="stChatInput"] > div:focus-within {
    border-color: var(--vp-sage) !important;
}

/* Right Context Panel Cards */
.vp-panel-card {
    background: var(--vp-surface);
    border: 1px solid var(--vp-border);
    border-radius: var(--vp-radius-lg);
    padding: 1.15rem 1.2rem;
    margin-bottom: 1rem;
}

.vp-panel-title {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 1.12rem;
    font-weight: 600;
    color: var(--vp-ink);
    margin: 0 0 0.2rem 0;
}

.vp-panel-sub {
    font-size: 0.78rem;
    color: var(--vp-muted);
    margin-bottom: 0.85rem;
}

.vp-spotlight-item {
    border-top: 1px solid var(--vp-border);
    padding: 0.75rem 0 0.35rem 0;
}

.vp-spotlight-top {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.5rem;
}

.vp-item-name {
    font-weight: 600;
    font-size: 0.9rem;
    color: var(--vp-ink);
}

.vp-item-price {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.86rem;
    font-weight: 500;
    color: var(--vp-sage);
    white-space: nowrap;
}

.vp-item-meta {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin: 0.25rem 0 0.35rem 0;
    font-size: 0.75rem;
    color: var(--vp-muted);
}

.vp-badge-organic {
    background: var(--vp-sage-tint);
    color: var(--vp-sage);
    padding: 0.1rem 0.45rem;
    border-radius: 999px;
    font-weight: 600;
    font-size: 0.68rem;
}

.vp-rating-amber {
    color: var(--vp-amber);
    font-weight: 600;
    font-variant-numeric: tabular-nums;
}

.vp-order-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.5rem 0;
    border-top: 1px solid var(--vp-border);
    font-size: 0.84rem;
}

.vp-order-id {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.74rem;
    color: var(--vp-muted);
    margin-right: 0.4rem;
}

.vp-order-total {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 0.6rem;
    padding-top: 0.65rem;
    border-top: 1px dashed var(--vp-border);
    font-weight: 600;
    font-size: 0.88rem;
}

.vp-notice-card {
    background: #FDF0EE;
    border: 1px solid #EAC7C2;
    border-radius: var(--vp-radius-md);
    padding: 1.1rem 1.25rem;
    color: #7D261C;
    font-size: 0.9rem;
}

/* Orders Dashboard & Receipt Cards */
.vp-kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 0.85rem;
    margin-bottom: 1.35rem;
}

.vp-kpi-card {
    background: var(--vp-surface);
    border: 1px solid var(--vp-border);
    border-radius: var(--vp-radius-md);
    padding: 1rem 1.15rem;
    box-shadow: 0 2px 8px rgba(28, 27, 24, 0.025);
}

.vp-kpi-label {
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    color: var(--vp-muted);
    margin-bottom: 0.35rem;
}

.vp-kpi-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.35rem;
    font-weight: 600;
    color: var(--vp-ink);
    line-height: 1.2;
}

.vp-kpi-value-sage {
    color: var(--vp-sage);
}

.vp-kpi-value-date {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.96rem;
    font-weight: 500;
    color: var(--vp-ink);
    line-height: 1.35;
}

.vp-receipt-card {
    background: var(--vp-surface);
    border: 1px solid var(--vp-border);
    border-top: 3px solid var(--vp-sage);
    border-radius: var(--vp-radius-md);
    padding: 1.15rem 1.25rem;
    margin-bottom: 0.9rem;
    box-shadow: 0 2px 10px rgba(28, 27, 24, 0.03);
}

.vp-receipt-head {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.75rem;
    padding-bottom: 0.75rem;
    border-bottom: 1px dashed var(--vp-border);
}

.vp-receipt-brand {
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--vp-sage);
}

.vp-receipt-num {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 1.15rem;
    font-weight: 600;
    color: var(--vp-ink);
    margin-top: 0.1rem;
}

.vp-receipt-time {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem;
    color: var(--vp-muted);
    text-align: right;
}

.vp-receipt-body {
    padding: 0.8rem 0;
}

.vp-receipt-line {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.75rem;
}

.vp-receipt-item-name {
    font-weight: 600;
    font-size: 0.94rem;
    color: var(--vp-ink);
}

.vp-receipt-item-meta {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    margin-top: 0.25rem;
    font-size: 0.75rem;
    color: var(--vp-muted);
    flex-wrap: wrap;
}

.vp-receipt-line-price {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.9rem;
    color: var(--vp-ink);
    white-space: nowrap;
}

.vp-receipt-foot {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    padding-top: 0.75rem;
    border-top: 1px dashed var(--vp-border);
}

.vp-receipt-total-label {
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--vp-muted);
}

.vp-receipt-total-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.08rem;
    font-weight: 600;
    color: var(--vp-sage);
}

.vp-empty-orders {
    background: var(--vp-surface);
    border: 1px dashed var(--vp-border);
    border-radius: var(--vp-radius-lg);
    padding: 2.5rem 1.75rem;
    text-align: center;
    margin: 0.5rem 0 1.15rem 0;
}

.vp-empty-orders-title {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 1.35rem;
    font-weight: 600;
    color: var(--vp-ink);
    margin: 0 0 0.4rem 0;
}

.vp-empty-orders-sub {
    font-size: 0.9rem;
    color: var(--vp-muted);
    max-width: 48ch;
    margin: 0 auto;
    line-height: 1.5;
}

/* Catalog Filter Bar & Product Grid */
.vp-catalog-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 1rem;
    margin-bottom: 0.9rem;
    flex-wrap: wrap;
}

.vp-catalog-title {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 1.65rem;
    font-weight: 600;
    color: var(--vp-ink);
    margin: 0;
    line-height: 1.15;
}

.vp-catalog-sub {
    font-size: 0.88rem;
    color: var(--vp-muted);
    margin: 0.25rem 0 0 0;
}

.vp-results-meta {
    font-size: 0.82rem;
    color: var(--vp-muted);
    margin: 0.55rem 0 0.85rem 0;
}

[class*="st-key-vp_filter_bar"] {
    background-color: var(--vp-surface) !important;
    border: 1px solid var(--vp-border) !important;
    border-radius: var(--vp-radius-lg) !important;
    padding: 1rem 1.15rem !important;
    box-shadow: 0 2px 8px rgba(28, 27, 24, 0.025) !important;
}

[class*="st-key-vp_card_"] {
    background-color: var(--vp-surface) !important;
    border: 1px solid var(--vp-border) !important;
    border-radius: var(--vp-radius-lg) !important;
    padding: 1.1rem 1.15rem !important;
    box-shadow: 0 2px 8px rgba(28, 27, 24, 0.025) !important;
    transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease !important;
    margin-bottom: 0.35rem !important;
}

[class*="st-key-vp_card_"]:hover {
    transform: translateY(-2px);
    border-color: var(--vp-sage) !important;
    box-shadow: 0 8px 22px rgba(30, 77, 59, 0.08) !important;
}

.vp-product-card-body {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 175px;
    margin-bottom: 0.65rem;
}

.vp-card-badges {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.4rem;
    margin-bottom: 0.55rem;
}

.vp-cat-tag {
    display: inline-block;
    background: var(--vp-oat);
    color: var(--vp-muted);
    border-radius: 999px;
    padding: 0.14rem 0.55rem;
    font-size: 0.7rem;
    font-weight: 600;
    text-transform: capitalize;
}

.vp-card-title-row {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.65rem;
    margin-bottom: 0.4rem;
}

.vp-card-title {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 1.08rem;
    font-weight: 600;
    color: var(--vp-ink);
    line-height: 1.25;
}

.vp-card-price {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.96rem;
    font-weight: 600;
    color: var(--vp-sage);
    white-space: nowrap;
}

.vp-card-desc {
    font-size: 0.83rem;
    color: var(--vp-muted);
    line-height: 1.45;
    margin-bottom: 0.75rem;
}

.vp-card-rating-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-top: 0.55rem;
    border-top: 1px solid var(--vp-border);
    font-size: 0.79rem;
    color: var(--vp-muted);
}

.vp-card-id {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    color: var(--vp-muted);
}

.vp-review-item {
    padding: 0.55rem 0;
    border-bottom: 1px solid var(--vp-border);
}

.vp-review-item:last-child {
    border-bottom: none;
    padding-bottom: 0.15rem;
}

.vp-review-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.8rem;
    margin-bottom: 0.2rem;
}

.vp-reviewer {
    font-weight: 600;
    color: var(--vp-ink);
}

.vp-review-text {
    font-size: 0.8rem;
    color: var(--vp-muted);
    line-height: 1.4;
}

.vp-order-banner-ok {
    background: var(--vp-sage-tint);
    border: 1px solid #B7D3C5;
    border-radius: var(--vp-radius-md);
    padding: 0.85rem 1.05rem;
    color: var(--vp-sage);
    font-size: 0.88rem;
    margin-bottom: 0.9rem;
}

.vp-order-banner-err {
    background: #FDF0EE;
    border: 1px solid #EAC7C2;
    border-radius: var(--vp-radius-md);
    padding: 0.85rem 1.05rem;
    color: #7D261C;
    font-size: 0.88rem;
    margin-bottom: 0.9rem;
}

.vp-empty-catalog {
    background: var(--vp-surface);
    border: 1px dashed var(--vp-border);
    border-radius: var(--vp-radius-lg);
    padding: 2.2rem 1.5rem;
    text-align: center;
    color: var(--vp-muted);
}

/* Order Preview Line Items (Responsive, Unclipped Wrapping) */
.vp-preview-item {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.75rem;
    padding: 0.6rem 0;
    border-top: 1px solid var(--vp-border);
}

.vp-preview-item-info {
    flex: 1 1 auto;
    min-width: 0;
}

.vp-preview-item-name {
    font-weight: 600;
    font-size: 0.88rem;
    color: var(--vp-ink);
    line-height: 1.35;
    white-space: normal;
    overflow-wrap: break-word;
    word-break: normal;
}

.vp-preview-item-meta {
    font-size: 0.75rem;
    color: var(--vp-muted);
    margin-top: 0.2rem;
    line-height: 1.35;
}

.vp-preview-item-subtotal {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.88rem;
    font-weight: 600;
    color: var(--vp-sage);
    white-space: nowrap;
    flex-shrink: 0;
}

.vp-preview-total-row {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin-top: 0.35rem;
    padding: 0.65rem 0 0.25rem 0;
    border-top: 1px dashed var(--vp-border);
    font-weight: 600;
    font-size: 0.94rem;
    color: var(--vp-ink);
}

/* Product Reviews & Star Distribution */
.vp-rev-summary {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.5rem;
    margin-bottom: 0.45rem;
}

.vp-rev-avg {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 1.1rem;
    font-weight: 600;
    color: var(--vp-ink);
}

.vp-dist-wrap {
    margin-bottom: 0.6rem;
}

.vp-dist-row {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    font-size: 0.72rem;
    color: var(--vp-muted);
    margin: 0.16rem 0;
}

.vp-dist-label {
    width: 28px;
    font-variant-numeric: tabular-nums;
}

.vp-dist-bar-bg {
    flex: 1;
    height: 6px;
    background: var(--vp-oat);
    border-radius: 999px;
    overflow: hidden;
}

.vp-dist-bar-fill {
    height: 100%;
    background: var(--vp-amber);
    border-radius: 999px;
}

.vp-dist-count {
    width: 20px;
    text-align: right;
    font-family: 'JetBrains Mono', monospace;
}

.vp-badge-sample {
    display: inline-block;
    background: var(--vp-oat);
    color: var(--vp-muted);
    padding: 0.08rem 0.42rem;
    border-radius: 999px;
    font-size: 0.66rem;
    font-weight: 600;
    margin-left: 0.35rem;
}

.vp-badge-verified {
    display: inline-block;
    background: var(--vp-sage-tint);
    color: var(--vp-sage);
    padding: 0.08rem 0.42rem;
    border-radius: 999px;
    font-size: 0.66rem;
    font-weight: 600;
    margin-left: 0.35rem;
}

.vp-rev-date {
    font-size: 0.7rem;
    color: var(--vp-muted);
    margin-bottom: 0.2rem;
}
</style>
"""


def inject_styles() -> None:
    """Inject Verdant Pantry typography and design tokens into the Streamlit app."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
