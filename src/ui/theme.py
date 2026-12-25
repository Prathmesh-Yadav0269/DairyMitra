"""Centralized DairyMitra AI 2.0 SaaS theme & CSS injection."""

import streamlit as st

FOREST_GREEN = "#165D1B"
FRESH_GREEN = "#249614"
BRAND_NAVY = "#022A55"
BRAND_BLUE = "#045A96"
MINT_ACCENT = "#13585A"
CREAM_BG = "#F4F7F6"
CARD_BG = "#FFFFFF"
CHARCOAL_TEXT = "#1F2933"
MUTED_TEXT = "#52606D"
BORDER_GREY = "#DCE5E1"

CHART_PALETTE = [
    "#022A55",
    "#165D1B",
    "#045A96",
    "#249614",
    "#D97706",
    "#B91C1C",
]

_GLOBAL_CSS = """
<style>
/* App Shell & Typography (includes OS Devanagari fallback stack; zero external CDN) */
html, body, [class*="css"] {
    font-family: "Inter", "Segoe UI", "Nirmala UI", "Noto Sans Devanagari", "Kohinoor Devanagari", "Mangal", system-ui, -apple-system, sans-serif;
    color: #1F2933;
}
.stApp {
    background-color: #F4F7F6;
}
.block-container {
    padding-top: 3.25rem;
    padding-bottom: 2.5rem;
    max-width: 1380px;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background-color: #FFFFFF;
    border-right: 1px solid #DCE5E1;
}
section[data-testid="stSidebar"] > div:first-child {
    overflow-y: auto;
    max-height: 100vh;
}
section[data-testid="stSidebar"] .stButton > button {
    border-radius: 8px;
    font-weight: 500;
    justify-content: flex-start;
    text-align: left;
    min-height: 2.35rem;
}
section[data-testid="stSidebar"] .stButton > button[kind="secondary"] {
    background-color: #F4F7F6;
    border: 1px solid #DCE5E1;
    color: #1F2933;
}
section[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {
    background-color: #EBF4F0;
    border-color: #045A96;
    color: #022A55;
}

/* Page Header Banner */
.dm-page-header {
    background: #FFFFFF;
    border: 1px solid #DCE5E1;
    border-left: 5px solid #022A55;
    border-radius: 12px;
    padding: 1rem 1.25rem;
    margin-bottom: 1.15rem;
    box-shadow: 0 1px 3px rgba(2, 42, 85, 0.06);
}
.dm-page-header-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem;
}
.dm-page-title {
    margin: 0;
    font-size: 1.45rem;
    font-weight: 700;
    color: #022A55;
    letter-spacing: -0.01em;
}
.dm-page-subtitle {
    margin: 0.25rem 0 0 0;
    font-size: 0.92rem;
    color: #52606D;
}

/* Demo Data Banner */
.dm-demo-banner {
    background: #FEF3C7;
    border: 1px solid #F59E0B;
    border-left: 5px solid #B45309;
    border-radius: 10px;
    padding: 0.55rem 0.9rem;
    margin-bottom: 0.9rem;
    color: #78350F;
    font-size: 0.85rem;
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

/* SaaS Card & KPI Cards */
.dm-card {
    background: #FFFFFF;
    border: 1px solid #E2E8E2;
    border-radius: 12px;
    padding: 1rem 1.2rem;
    margin-bottom: 0.9rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
}
.dm-kpi-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.75rem;
    align-items: stretch;
    margin-bottom: 0.85rem;
}
@media (min-width: 1680px) {
    .dm-kpi-grid { grid-template-columns: repeat(6, minmax(0, 1fr)); }
}
.dm-status-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 0.75rem;
    align-items: stretch;
    margin-bottom: 0.75rem;
}
.dm-kpi-card {
    background: #FFFFFF;
    border: 1px solid #E2E8E2;
    border-radius: 12px;
    padding: 0.95rem 1.05rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
    height: 100%;
    min-height: 104px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-sizing: border-box;
    min-width: 0;
}
.dm-kpi-label {
    font-size: 0.76rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #52606D;
    margin-bottom: 0.3rem;
    overflow-wrap: anywhere;
}
.dm-kpi-value {
    font-size: 1.4rem;
    font-weight: 700;
    color: #022A55;
    line-height: 1.2;
    overflow-wrap: anywhere;
}
.dm-kpi-note {
    font-size: 0.79rem;
    color: #52606D;
    margin-top: 0.25rem;
    overflow-wrap: anywhere;
}
.dm-login-caption {
    font-size: 0.8rem;
    color: #52606D;
    text-align: center;
    line-height: 1.45;
    margin-top: 0.75rem;
    word-break: normal;
    overflow-wrap: break-word;
}
.dm-login-session-note {
    font-size: 0.78rem;
    color: #52606D;
    background: #EDF2EF;
    border: 1px solid #D1DDD6;
    border-radius: 8px;
    padding: 0.5rem 0.75rem;
    margin-top: 0.65rem;
    line-height: 1.4;
}

/* Status Badges */
.dm-badge {
    display: inline-block;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 600;
    letter-spacing: 0.02em;
}
.dm-badge-success { background: #DCFCE7; color: #166534; border: 1px solid #BBF7D0; }
.dm-badge-warning { background: #FEF3C7; color: #92400E; border: 1px solid #FDE68A; }
.dm-badge-danger  { background: #FEE2E2; color: #991B1B; border: 1px solid #FECACA; }
.dm-badge-neutral { background: #EDF2EF; color: #1B4332; border: 1px solid #D1DDD6; }

/* Empty State */
.dm-empty-state {
    background: #FFFFFF;
    border: 1px dashed #CBD5E1;
    border-radius: 12px;
    padding: 1.6rem 1.25rem;
    text-align: center;
    margin: 0.75rem 0;
}
.dm-empty-icon { font-size: 1.8rem; margin-bottom: 0.35rem; }
.dm-empty-title { font-weight: 600; font-size: 1rem; color: #1F2933; margin-bottom: 0.2rem; }
.dm-empty-desc { font-size: 0.88rem; color: #52606D; margin: 0; }

/* Buttons, Forms, Tabs, Dataframes */
.stButton > button, .stFormSubmitButton > button {
    border-radius: 8px;
    font-weight: 600;
    transition: all 0.15s ease;
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
    background-color: #165D1B;
    border-color: #165D1B;
    color: #FFFFFF;
}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {
    background-color: #114A15;
    border-color: #114A15;
}
div[data-testid="stExpander"] {
    background: #FFFFFF;
    border: 1px solid #E2E8E2;
    border-radius: 10px;
}
div[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid #E2E8E2;
    border-radius: 10px;
    padding: 0.75rem 0.9rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    min-width: 0;
}
div[data-testid="stMetricValue"] {
    overflow-wrap: anywhere;
    white-space: normal;
}
.stTabs [data-baseweb="tab-list"] {
    gap: 0.4rem;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px 8px 0 0;
    padding: 0.45rem 0.9rem;
    font-weight: 600;
}

/* Light-Backed Brand Logo Card (preserves navy wordmark contrast) */
.dm-brand-card {
    background: #FFFFFF;
    border: 1px solid #DCE5E1;
    border-top: 4px solid #022A55;
    border-radius: 12px;
    text-align: center;
    margin-bottom: 0.75rem;
    box-shadow: 0 2px 6px rgba(2, 42, 85, 0.06);
}
.dm-brand-sub {
    font-size: 0.74rem;
    color: #165D1B;
    font-weight: 600;
    margin: 0.25rem 0 0 0;
}
/* 1-Tap Language Selector Row */
.dm-lang-heading {
    font-size: 0.75rem;
    font-weight: 700;
    color: #52606D;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin: 0.2rem 0 0.3rem 0;
}
section[data-testid="stSidebar"] .dm-lang-compact .stButton > button,
.dm-lang-compact .stButton > button {
    justify-content: center !important;
    text-align: center !important;
    padding: 0.32rem 0.25rem !important;
    font-size: 0.8rem !important;
    min-height: 2.05rem !important;
}
/* Sidebar Brand & Profile */
.dm-brand-box {
    background: #FFFFFF;
    border: 1px solid #DCE5E1;
    border-top: 4px solid #165D1B;
    color: #022A55;
    border-radius: 12px;
    padding: 0.9rem 1rem;
    margin-bottom: 0.75rem;
}
.dm-brand-title { font-size: 1.15rem; font-weight: 700; margin: 0; color: #022A55; }
.dm-user-card {
    background: #F4F7F6;
    border: 1px solid #DCE5E1;
    border-radius: 10px;
    padding: 0.65rem 0.8rem;
    margin-bottom: 0.75rem;
}
.dm-nav-group {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #52606D;
    margin: 0.65rem 0 0.25rem 0;
}

/* Responsive adjustments (tablet & mobile) */
@media (max-width: 1024px) {
    section[data-testid="stSidebar"] { min-width: 220px !important; max-width: 240px !important; }
    .block-container { padding-left: 1rem; padding-right: 1rem; }
    .dm-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .dm-status-grid { grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); }
    .dm-kpi-value { font-size: 1.22rem; }
    div[data-testid="stMetricValue"] { font-size: 1.25rem; }
}
@media (max-width: 768px) {
    .block-container { padding-left: 0.75rem; padding-right: 0.75rem; padding-top: 2.25rem; }
    .dm-page-title { font-size: 1.2rem; }
    .dm-kpi-grid { grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 0.6rem; }
    .dm-status-grid { grid-template-columns: 1fr; }
    .dm-kpi-card { min-height: 92px; padding: 0.8rem 0.85rem; }
    .dm-kpi-value { font-size: 1.15rem; }
}
</style>
"""


def inject_global_theme() -> None:
    """Inject centralized DairyMitra SaaS CSS once per rerun."""
    st.markdown(_GLOBAL_CSS, unsafe_allow_html=True)
