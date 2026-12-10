"""
Observatorio de Transparencia, Ética Pública y Fiscalización Democrática del Gasto Público
Scrutinize the adjudicaciones process across institutions.
Reads from parquet files (no database required).
"""
import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import numpy as np
import logging
from html import escape
from pathlib import Path
from urllib.parse import quote
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import module_refresh

# Hosted runs can keep old helper modules in memory after a deploy; reload them before importing.
module_refresh.refresh_local_modules(Path(__file__).parent)
from dashboard_assistant import Catalog
from dashboard_assistant_ui import render_assistant_launcher
from dashboard_navigation import (
    ACCESSIBILITY_SCRIPT, PRIMARY_DESTINATIONS, SUPPORTING_PAGES,
    active_destination, current_view_text, location_text, plain_label,
)
import executive_drilldown as drilldown
import procedure_detail
import related_procedures_view
import duration_review
import accessibility
import data_provenance
import data_reporting
import provider_profile
import provider_history
import provider_search
import supplier_relationships
import anomaly_rules
import anomaly_explainer
import dashboard_navigation as nav_pages
import analytical_context
from dataclasses import replace
import glossary_terms as gt
import help_ui
import reading_card
import stage_explorer
from display_values import (
    MissingReason, display_text, format_date, normalize_numeric_series,
    normalize_source_frame, normalize_text_series, render_dataframe, sum_available,
)
from dashboard_presentation import (
    fmt_crc, fmt_crc_millions, load_legal_sources, saved_filter_state,
    style_dashboard_figure, wrap_chart_label,
)
from cgr_budget_view import (
    cgr_data_version,
    load_cgr_budget_data,
    render_cgr_budget_view,
)
import cgr_account_classifier as classifier_module
from cgr_account_classifier import (
    classify_description,
    load_account_catalog,
    reassign_other_categories,
)
from procurement_status import (
    RECEIVING_OFFERS,
    STATUS_UNAVAILABLE,
    classify_unawarded_status,
    parse_sicop_dates,
    valid_procedure_numbers,
)

st.set_page_config(
    page_title="Observatorio de Transparencia, Ética Pública y Fiscalización Democrática del Gasto Público",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

logger = logging.getLogger(__name__)
analytical_context.begin_render()
st.html(
    '<script>document.documentElement.lang = "es";</script>',
    unsafe_allow_javascript=True,
)

st.markdown("""
<style>
    :root {
        --obs-primary: #6C5CE7;
        --obs-primary-dark: #5546D7;
        --obs-primary-soft: #EFEDFF;
        --obs-canvas: #F5F5FA;
        --obs-card: #FFFFFF;
        --obs-text: #25243A;
        --obs-muted: #69687D;
        --obs-border: #E9E8F1;
        --obs-success: #33B66B;
        --obs-warning: #F2A71B;
        --obs-danger: #EF5350;
        --obs-radius: 14px;
        --obs-shadow: 0 3px 14px rgba(45, 41, 80, 0.06);
        --obs-gap: 1rem;
        --obs-card-padding: 1rem;
        --obs-control-height: 2.5rem;
    }

    html, body, [class*="css"] {
        font-family: Inter, "Segoe UI", Arial, sans-serif;
    }

    .stApp {
        background: var(--obs-canvas);
        color: var(--obs-text);
    }
    .obs-filter-summary {
        display: flex;
        flex-wrap: wrap;
        gap: 0.4rem;
        margin: 0.5rem 0;
    }
    .obs-filter-chip {
        background: var(--obs-primary-soft);
        color: var(--obs-text);
        border-radius: 0.5rem;
        padding: 0.3rem 0.6rem;
        overflow-wrap: anywhere;
        font-size: 0.85rem;
    }
    /* Keep native route panels, with a single task-oriented navigation control. */
    .st-key-dashboard_active_page > [role="tablist"],
    .st-key-dashboard_active_page > div > [role="tablist"],
    .st-key-dashboard_active_page > div > div > [role="tablist"] { display: none; }

    [data-testid="stHeader"] {
        background: rgba(255, 255, 255, 0.92);
        border-bottom: 1px solid var(--obs-border);
        backdrop-filter: blur(8px);
    }

    .block-container {
        max-width: 1600px;
        padding: 4.25rem 1.5rem 2rem;
        min-width: 0;
    }

    [data-testid="stVerticalBlock"] {
        gap: var(--obs-gap);
    }

    [data-testid="stHorizontalBlock"] {
        gap: var(--obs-gap);
        align-items: stretch;
    }

    [data-testid="stColumn"] {
        min-width: 0;
    }

    [data-testid="stMarkdownContainer"] {
        min-width: 0;
        max-width: 100%;
        overflow-wrap: anywhere;
    }

    [data-testid="stMarkdownContainer"] table {
        display: block;
        max-width: 100%;
        overflow-x: auto;
    }

    [data-testid="stMarkdownContainer"] :is(td, th) {
        overflow-wrap: anywhere;
    }

    [data-testid="stMarkdownContainer"] :is(td, th):first-child {
        overflow-wrap: normal;
    }

    [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] > [data-testid="stMetric"]) {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(min(100%, 14rem), 1fr));
    }

    [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] > [data-testid="stMetric"]) > [data-testid="stColumn"] {
        width: 100% !important;
        flex: none !important;
    }

    [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] > [data-testid="stMetric"]) > [data-testid="stColumn"] > [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"]:only-child) {
        height: 100%;
    }

    [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:only-child:has(> [data-testid="stMetric"]) {
        height: 100%;
    }

    h1, h2, h3 {
        color: var(--obs-text);
        letter-spacing: -0.025em;
    }

    h2 {
        font-size: 1.15rem !important;
    }

    h3 {
        font-size: 0.95rem !important;
    }

    p, label, .stCaption {
        color: var(--obs-muted);
    }

    hr {
        border-color: var(--obs-border) !important;
        margin: 0.8rem 0 !important;
    }

    .observador-header {
        min-height: 94px;
        padding: 1rem 1.2rem;
        border: 1px solid var(--obs-border);
        border-radius: var(--obs-radius);
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }

    .observador-eyebrow {
        margin-bottom: 0.22rem;
        color: var(--obs-primary);
        font-size: 0.85rem;
        font-weight: 800;
        letter-spacing: 0.08em;
        text-transform: uppercase;
    }

    .observador-header h1 {
        margin: 0;
        padding: 0;
        font-size: clamp(1.35rem, 2vw, 1.85rem);
        line-height: 1.15;
    }

    .observador-header p {
        margin: 0.35rem 0 0;
        font-size: 0.86rem;
    }

    .observador-legal {
        display: flex;
        align-items: flex-start;
        gap: 0.55rem;
        margin: 0.65rem 0 0.5rem;
        padding: 0.55rem 0.75rem;
        border: 1px solid #F0E7B0;
        border-radius: 10px;
        background: #FFFCEC;
        color: #6F6A55;
        font-size: 0.85rem;
        line-height: 1.35;
    }

    .observador-legal-icon {
        flex: 0 0 auto;
        font-size: 0.86rem;
        line-height: 1.15;
    }

    .observador-legal strong {
        color: #555064;
    }

    .observador-legal a {
        color: var(--obs-primary);
        font-weight: 700;
    }

    .observador-statusbar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        margin: 0 0 0.7rem;
        padding: 0.48rem 0.7rem;
        border: 1px solid var(--obs-border);
        border-radius: 10px;
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
        color: var(--obs-muted);
        font-size: 0.85rem;
        line-height: 1.25;
    }

    .observador-statusbar strong {
        color: var(--obs-text);
        font-weight: 750;
    }

    .observador-refresh {
        flex: 0 0 auto;
        padding: 0.28rem 0.5rem;
        border-radius: 7px;
        background: var(--obs-primary-soft);
        color: var(--obs-primary-dark);
        font-weight: 700;
        white-space: nowrap;
    }

    /* Primary and nested navigation */
    .stTabs [role="tablist"] {
        gap: 0.35rem;
        padding: 0.38rem;
        overflow-x: auto;
        border: 1px solid var(--obs-border);
        border-radius: 12px;
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }

    .stTabs [role="tablist"] [role="tab"] {
        min-height: 34px;
        padding: 0.38rem 0.68rem !important;
        border-radius: 8px;
        color: var(--obs-muted) !important;
    }

    .stTabs [role="tablist"] [role="tab"] p,
    .stTabs [role="tablist"] [role="tab"] span,
    .stTabs [role="tablist"] [role="tab"] div {
        color: inherit !important;
        font-size: 0.85rem !important;
        font-weight: 700 !important;
        white-space: nowrap;
    }

    .stTabs [role="tablist"] [role="tab"][aria-selected="true"] {
        background: var(--obs-primary);
        color: #FFFFFF !important;
        box-shadow: 0 3px 8px rgba(108, 92, 231, 0.25);
    }

    .stTabs [data-baseweb="tab-highlight"],
    .stTabs .react-aria-SelectionIndicator {
        display: none;
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background: var(--obs-card);
        border-right: 1px solid var(--obs-border);
    }

    [data-testid="stSidebar"] > div:first-child {
        padding-top: 1rem;
    }

    [data-testid="stSidebar"] h1 {
        font-size: 1rem !important;
        line-height: 1.25;
    }

    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label {
        font-size: 0.85rem !important;
        font-weight: 650 !important;
    }

    [data-testid="stSidebar"] [data-baseweb="select"] > div,
    [data-testid="stSidebar"] input {
        min-height: 38px;
        border-color: var(--obs-border) !important;
        border-radius: 9px !important;
        background: #FAFAFD !important;
    }

    /* Cards, charts and tables */
    [data-testid="stMetric"] {
        min-height: 118px;
        height: 100%;
        padding: var(--obs-card-padding);
        border: 1px solid var(--obs-border);
        border-radius: var(--obs-radius);
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }

    [data-testid="stMetricLabel"] p {
        color: var(--obs-muted) !important;
        font-size: 0.85rem !important;
        font-weight: 700 !important;
        white-space: normal !important;
        overflow-wrap: anywhere;
        min-height: 2.6em;
        line-height: 1.3;
    }

    [data-testid="stMetricValue"] {
        color: var(--obs-text) !important;
        font-size: clamp(1rem, 1.15vw, 1.12rem) !important;
        font-weight: 750 !important;
        font-variant-numeric: tabular-nums;
    }

    [data-testid="stMetricValue"] > div,
    [data-testid="stMetricDelta"],
    [data-testid="stMetricDelta"] *:not(svg):not(path) {
        white-space: normal !important;
        overflow-wrap: anywhere;
        text-overflow: clip !important;
        overflow: visible;
        line-height: 1.35;
    }

    [data-testid="stMetricDelta"] { align-items: flex-start; }
    [data-testid="stMetricDelta"] svg { flex-shrink: 0; }

    [data-testid="stMetricDelta"] {
        font-size: 0.85rem !important;
    }

    [data-testid="stVerticalBlockBorderWrapper"] {
        border-color: var(--obs-border) !important;
        border-radius: var(--obs-radius) !important;
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }

    [data-testid="stPlotlyChart"],
    [data-testid="stDataFrame"] {
        padding: 0;
        min-width: 0;
        box-sizing: border-box;
        border: 1px solid var(--obs-border);
        border-radius: var(--obs-radius);
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }

    [data-testid="stDataFrame"] {
        font-size: 0.85rem;
    }

    .stDataFrame tbody tr:nth-child(even) {
        background-color: #F8F7FD !important;
    }

    .stDataFrame tbody tr:nth-child(odd) {
        background-color: #FFFFFF !important;
    }

    /* Inputs and actions */
    .stButton button,
    .stDownloadButton button,
    .stLinkButton a {
        min-height: var(--obs-control-height);
        border-color: var(--obs-border) !important;
        border-radius: 9px !important;
        font-size: 0.85rem !important;
        font-weight: 700 !important;
        white-space: normal;
        line-height: 1.35;
        overflow-wrap: anywhere;
    }

    .stButton button:hover,
    .stDownloadButton button:hover,
    .stLinkButton a:hover {
        border-color: var(--obs-primary) !important;
        color: var(--obs-primary) !important;
    }

    .stButton button[kind="primary"],
    .stButton button[data-testid="stBaseButton-primary"] {
        background: var(--obs-primary) !important;
        box-shadow: 0 4px 10px rgba(108, 92, 231, 0.25) !important;
        border: none !important;
        color: #FFFFFF !important;
    }

    .stButton button[kind="primary"]:hover,
    .stButton button[data-testid="stBaseButton-primary"]:hover {
        transform: translateY(-2px) !important;
        background: var(--obs-primary-dark) !important;
        color: #FFFFFF !important;
    }

    /* The global `p` color would otherwise override the button label color. */
    button[data-testid="stBaseButton-primary"] p,
    button[data-testid="stBaseButton-primary"] span,
    button[data-testid="stBaseButton-primary"]:hover p,
    button[data-testid="stBaseButton-primary"]:hover span,
    button[data-testid="stBaseButton-primary"]:focus p,
    button[data-testid="stBaseButton-primary"]:active p {
        color: #FFFFFF !important;
    }

    [data-testid="stAlert"] {
        padding: 0.7rem 0.85rem;
        border-radius: 10px;
        font-size: 0.85rem;
    }

    [data-testid="stExpander"] {
        overflow: hidden;
        border: 1px solid var(--obs-border) !important;
        border-radius: 10px !important;
        background: var(--obs-card);
    }

    [data-testid="stExpander"] summary {
        font-size: 0.85rem;
        font-weight: 700;
    }

    .observador-signal-card {
        min-height: 126px;
        margin-bottom: 0;
        padding: var(--obs-card-padding);
        border-left-width: 4px !important;
        border-radius: 9px;
        color: var(--obs-text);
    }

    .observador-signal-label {
        font-size: 0.85rem;
        font-weight: 750;
        line-height: 1.2;
    }

    .observador-signal-value {
        margin-top: 0.15rem;
        color: var(--obs-text);
        font-size: 1rem;
        font-weight: 750;
        line-height: 1.1;
    }

    .observador-signal-description {
        margin-top: 0.16rem;
        color: var(--obs-muted);
        font-size: 0.85rem;
        line-height: 1.25;
    }

    .observador-section-intro {
        margin: 0.2rem 0 0.65rem;
        padding: 0.62rem 0.72rem;
        border: 1px solid var(--obs-border);
        border-radius: 11px;
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }

    .observador-section-title {
        display: flex;
        align-items: center;
        gap: 0.42rem;
        color: var(--obs-text);
        font-size: 0.92rem;
        font-weight: 780;
        line-height: 1.2;
        flex-wrap: wrap;
    }

    .observador-section-description {
        margin: 0.25rem 0 0.45rem;
        color: var(--obs-muted);
        font-size: 0.85rem;
        line-height: 1.35;
    }

    .observador-section-intro--simple .observador-section-description {
        margin-bottom: 0;
    }

    .observador-section-reference {
        display: flex;
        align-items: flex-start;
        gap: 0.42rem;
        padding: 0.38rem 0.52rem;
        border-radius: 8px;
        background: var(--obs-primary-soft);
        color: #68657A;
        font-size: 0.85rem;
        line-height: 1.35;
    }

    .observador-section-reference strong {
        color: #56526A;
    }

    .observador-subsection-heading {
        display: flex;
        align-items: baseline;
        gap: 0.5rem;
        margin: 0.5rem 0 0.38rem;
        padding: 0.38rem 0.52rem;
        border-bottom: 1px solid var(--obs-border);
        color: var(--obs-text);
        font-size: 0.85rem;
        font-weight: 750;
        flex-wrap: wrap;
    }

    .observador-subsection-heading span {
        color: var(--obs-muted);
        font-size: 0.85rem;
        font-weight: 500;
    }

    .observador-view-guide {
        min-height: 220px;
        padding: 0.65rem 0.75rem;
        border: 1px solid var(--obs-border);
        border-radius: var(--obs-radius);
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }

    .observador-view-guide-row {
        display: grid;
        grid-template-columns: 1.45rem minmax(0, 1fr);
        gap: 0.42rem;
        padding: 0.35rem 0;
        border-bottom: 1px solid #F0EFF6;
        color: var(--obs-muted);
        font-size: 0.85rem;
        line-height: 1.3;
    }

    .observador-view-guide-row:last-child {
        border-bottom: 0;
    }

    .observador-view-guide-icon {
        display: grid;
        width: 1.35rem;
        height: 1.35rem;
        place-items: center;
        border-radius: 6px;
        background: var(--obs-primary-soft);
        font-size: 0.85rem;
    }

    .observador-view-guide strong {
        color: var(--obs-text);
        font-weight: 750;
    }

    .observador-executive-status {
        margin-top: 0.55rem;
        margin-bottom: 0;
    }

    .observador-footer {
        display: flex;
        justify-content: flex-end;
        margin-top: 1.5rem;
        padding-top: 1rem;
        border-top: 1px solid var(--obs-border);
    }

    #fa-footer-logo {
        display: block;
        width: 48px;
        height: 48px;
        border-radius: 8px;
    }

    .st-key-provider_category_plot {
        max-width: 100%;
        overflow-x: auto;
        border-radius: var(--obs-radius);
    }

    .st-key-provider_category_plot > [data-testid="stElementContainer"] {
        width: 1100px !important;
        min-width: 1100px;
        max-width: none;
        overflow: visible;
    }

    [role="dialog"] {
        width: min(1040px, calc(100vw - 2rem)) !important;
        max-width: calc(100vw - 2rem) !important;
        max-height: calc(100dvh - 6rem) !important;
        overflow-y: auto;
    }

    [role="dialog"] pre {
        white-space: pre-wrap;
        overflow-wrap: anywhere;
    }

    .st-key-quick_guide_content iframe {
        height: min(640px, 70dvh) !important;
    }

    .st-key-quick_guide_content [data-testid="stElementContainer"] {
        height: min(640px, 70dvh) !important;
    }

    .st-key-dashboard_assistant_history {
        max-height: min(260px, 32dvh);
    }

    [data-baseweb="select"] [value]:not(input) {
        white-space: normal;
        overflow-wrap: anywhere;
        line-height: 1.35;
    }

    @media (max-width: 1100px) {
        :is([data-testid="stMain"], [role="dialog"]) [data-testid="stHorizontalBlock"] {
            flex-wrap: wrap;
        }

        :is([data-testid="stMain"], [role="dialog"]) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            flex: 1 1 24rem !important;
            width: auto !important;
        }
    }

    @media (max-width: 900px) {
        .block-container {
            padding: 4.5rem 0.75rem 2rem;
        }

        .observador-header {
            min-height: auto;
            padding: 0.8rem 0.9rem;
        }

        .observador-statusbar {
            align-items: flex-start;
            flex-direction: column;
            gap: 0.4rem;
        }

        .observador-refresh {
            white-space: normal;
        }
    }

    @media (max-width: 640px) {
        .block-container { padding: 4rem 1rem 1.5rem; }
        .observador-header h1 { font-size: 1.4rem; }
        .observador-header, .observador-section-intro { padding: 0.9rem; }
        .observador-statusbar, .observador-legal { overflow-wrap: anywhere; }
        [role="dialog"] {
            width: calc(100vw - 1rem) !important;
            max-width: calc(100vw - 1rem) !important;
            max-height: calc(100dvh - 6rem) !important;
        }
    }

    /* Plain-language navigation: keep after the generic column rules above. */
    .st-key-obs_main_nav {
        padding: 0.8rem 0.9rem;
        border: 1px solid var(--obs-border);
        border-radius: var(--obs-radius);
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }
    .obs-nav-title {
        margin: 0;
        color: var(--obs-text);
        font-size: 1rem;
        font-weight: 800;
    }
    .st-key-obs_main_nav [data-testid="stHorizontalBlock"] {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 0.6rem;
    }
    .st-key-obs_main_nav [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        width: 100% !important;
        flex: none !important;
    }
    .st-key-obs_main_nav [data-testid="stColumn"] [data-testid="stVerticalBlock"] {
        gap: 0.25rem;
    }
    .st-key-obs_main_nav .stButton button {
        justify-content: flex-start;
        text-align: left;
        min-height: 2.75rem;
    }
    .st-key-obs_main_nav .stButton button:hover {
        transform: none !important;
    }
    .st-key-obs_main_nav .stButton button[data-testid="stBaseButton-primary"] {
        background: var(--obs-primary-dark) !important;
        border: 2px solid var(--obs-text) !important;
    }
    .st-key-obs_main_nav [data-testid="stMarkdownContainer"] {
        margin-bottom: 0 !important;
    }
    .st-key-obs_main_nav p.obs-nav-desc {
        margin: 0;
        color: var(--obs-muted);
        font-size: 0.82rem;
        line-height: 1.3;
    }
    .obs-nav-status {
        margin: 0.1rem 0 0;
        padding: 0.45rem 0.7rem;
        border-radius: 8px;
        background: var(--obs-primary-soft);
        color: var(--obs-text);
        font-size: 0.88rem;
        line-height: 1.35;
        overflow-wrap: anywhere;
    }
    .st-key-obs_main_nav button:focus-visible,
    .st-key-dashboard_page_shortcut [data-baseweb="select"]:focus-within {
        outline: 3px solid #25243A !important;
        outline-offset: 2px !important;
    }
    .stTabs [role="tablist"] [role="tab"]:focus-visible {
        outline: 3px solid #25243A !important;
        outline-offset: -3px !important;
    }

    /* Drill-through from the executive summary */
    [class*="st-key-drill_open_"] button {
        justify-content: flex-start;
        min-height: 2rem;
        padding: 0.15rem 0.2rem;
        text-align: left;
        color: var(--obs-primary-dark) !important;
        font-weight: 700;
        text-decoration: underline;
        text-underline-offset: 0.18em;
    }
    [class*="st-key-drill_open_"] button:hover {
        background: var(--obs-primary-soft) !important;
        color: var(--obs-text) !important;
    }
    [class*="st-key-drill_open_"] button p {
        color: inherit !important;
        font-size: 0.85rem !important;
    }
    [class*="st-key-drill_open_"] button:focus-visible,
    .st-key-obs_drill_banner button:focus-visible,
    .st-key-obs_drill_banner .obs-drill-banner:focus-visible {
        outline: 3px solid #25243A !important;
        outline-offset: 2px !important;
    }
    .obs-drill-list-title {
        margin: 0.4rem 0 0 !important;
        color: var(--obs-text);
        font-size: 0.85rem;
        font-weight: 800;
    }
    .st-key-obs_drill_banner {
        padding: 0.75rem 0.9rem;
        border: 1px solid var(--obs-border);
        border-left: 4px solid var(--obs-primary);
        border-radius: var(--obs-radius);
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }
    .obs-drill-banner { display: grid; gap: 0.2rem; border-radius: 8px; }
    .obs-drill-kicker {
        color: var(--obs-muted);
        font-size: 0.8rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }
    .obs-drill-filter { color: var(--obs-text); font-size: 1.05rem; overflow-wrap: anywhere; }
    .obs-drill-scope { color: var(--obs-muted); font-size: 0.85rem; overflow-wrap: anywhere; }
    .st-key-obs_drill_banner [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }

    /* Procedure detail (expediente) */
    .obs-detail-head { display: grid; gap: 0.2rem; padding: 0.7rem 0.9rem; border: 1px solid var(--obs-border);
        border-left: 4px solid var(--obs-primary); border-radius: var(--obs-radius); background: var(--obs-card); }
    .obs-detail-head p { margin: 0; }
    .obs-detail-id { color: var(--obs-text); font-size: 1.15rem; font-weight: 800; overflow-wrap: anywhere; }
    .obs-detail-muni { color: var(--obs-muted); font-size: 0.95rem; font-weight: 700; }
    .obs-detail-chips { display: flex; flex-wrap: wrap; gap: 0.4rem; }
    .obs-detail-context { color: var(--obs-muted); font-size: 0.82rem; overflow-wrap: anywhere; }
    .obs-detail-group { margin: 0.6rem 0; }
    .obs-detail-group h4 { margin: 0 0 0.3rem; color: var(--obs-text); font-size: 1rem; font-weight: 800; }
    .obs-detail-group dl { display: grid; grid-template-columns: minmax(10rem, 16rem) 1fr; gap: 0.35rem 1rem; margin: 0; }
    .obs-detail-group dt { color: var(--obs-text); font-weight: 700; font-size: 0.88rem; }
    .obs-detail-group dd { margin: 0; color: var(--obs-text); font-size: 0.9rem; overflow-wrap: anywhere; }
    .obs-na { color: var(--obs-muted); font-style: italic; }
    /* Accessibility (WCAG 2.2 AA): skip link, visible focus, readable captions, minimum target size */
    .obs-sr-only { position: absolute !important; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden;
        clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
    .obs-skip-link { position: fixed; left: -9999px; top: 0.5rem; z-index: 1000000; background: #FFFFFF;
        color: var(--obs-text); padding: 0.7rem 1rem; border: 3px solid var(--obs-primary-dark);
        border-radius: 8px; font-weight: 800; text-decoration: none; }
    .obs-skip-link:focus { left: 0.5rem; }
    #obs-main:focus { outline: none; }
    :is(button, a, summary, input, select, textarea, [role="tab"], [role="button"], [role="region"][tabindex]):focus-visible {
        outline: 3px solid var(--obs-primary-dark) !important; outline-offset: 2px;
        scroll-margin-top: 5rem; scroll-margin-bottom: 2rem; }
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--obs-muted) !important; opacity: 1 !important; }
    [data-baseweb="select"] div:not(:has(*)):not([value]) { color: var(--obs-muted) !important; }
    button[aria-label^="Help for"], button[aria-label^="Ayuda sobre"], button[aria-label^="Desplazar pestañas"],
    a[aria-label="Enlace a esta sección"] { min-width: 24px; min-height: 24px;
        display: inline-flex; align-items: center; justify-content: center; }
    .obs-explain-table a { display: inline-block; padding: 3px 0; }
    [data-baseweb="select"] svg[title="Clear value"], [data-baseweb="select"] svg[aria-label="Borrar valor"] {
        box-sizing: content-box; padding: 2px; }
    .obs-prov { border-left: 4px solid var(--obs-primary); background: var(--obs-primary-soft); border-radius: 8px;
        padding: 0.5rem 0.8rem; margin: 0.5rem 0 0.2rem; color: var(--obs-text); font-size: 0.9rem; }
    .obs-prov p { margin: 0.15rem 0 !important; }
    .obs-prov-notice { font-size: 0.85rem; }
    [class*="st-key-obs_provenance_"] ul { padding-left: 1.2rem; }
    .obs-detail-source { display: block; color: var(--obs-muted); font-size: 0.78rem; }
    .obs-timeline { margin: 0.4rem 0; padding-left: 1.2rem; border-left: 3px solid var(--obs-border); list-style: none; }
    .obs-timeline li { margin: 0 0 0.9rem; padding: 0.4rem; color: var(--obs-text); font-size: 0.9rem;
        overflow-wrap: anywhere; border-bottom: 1px solid var(--obs-border); }
    .obs-timeline-date { display: block; color: var(--obs-muted); font-weight: 700; }
    .obs-timeline li > strong { display: block; margin: 0.2rem 0; }
    .obs-timeline-error { border-left: 3px solid var(--obs-primary-dark); padding-left: 0.5rem; }
    .obs-timeline-pending { border-left: 3px dashed var(--obs-border); padding-left: 0.5rem; }
    .obs-timeline-missing, .obs-timeline-not-applicable { border-left: 3px dotted var(--obs-border); padding-left: 0.5rem; }
    @media (max-width: 640px) {
        .obs-detail-group dl { grid-template-columns: 1fr; gap: 0.1rem; }
        .obs-detail-group dd { margin-bottom: 0.4rem; }
        .obs-timeline-date { display: block; }
    }

    /* "¿Por qué se marcó?" explanation panel */
    [class*="st-key-obs_explain_"] {
        padding: 0.85rem 0.95rem;
        border: 1px solid var(--obs-border);
        border-left: 4px solid var(--obs-primary);
        border-radius: var(--obs-radius);
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }
    [class*="st-key-obs_explain_"] [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
    [class*="st-key-obs_explain_"] p { margin: 0 0 0.3rem; }
    [class*="st-key-obs_explain_"] p.obs-stage-note { color: var(--obs-muted); font-size: 0.85rem; }
    .obs-explain { display: grid; gap: 0.35rem; border-radius: 8px; }
    .obs-explain:focus-visible { outline: 3px solid #25243A; outline-offset: 2px; }
    .obs-explain-badge {
        display: inline-block; width: fit-content; padding: 0.25rem 0.6rem;
        border: 2px solid #8A5A00; border-radius: 8px; background: #FFF6E5;
        color: #4A3100; font-size: 0.85rem; font-weight: 800;
    }
    .obs-explain-title { color: var(--obs-text); font-size: 1.05rem; font-weight: 800; }
    .obs-explain-note { color: var(--obs-muted); font-size: 0.85rem; }
    .obs-explain-scroll { overflow-x: auto; border: 1px solid var(--obs-border); border-radius: 8px; }
    .obs-explain-scroll:focus-visible { outline: 3px solid #25243A; outline-offset: 2px; }
    .obs-explain-table {
        width: 100%; min-width: 46rem; border-collapse: collapse; font-size: 0.85rem;
        display: table !important; max-width: none !important; overflow: visible !important;
    }
    .obs-explain-table caption {
        padding: 0.35rem 0.6rem; text-align: left; color: var(--obs-text); font-weight: 800;
    }
    .obs-explain-table th, .obs-explain-table td {
        padding: 0.4rem 0.6rem; border-top: 1px solid var(--obs-border);
        text-align: left; vertical-align: top; color: var(--obs-text); overflow-wrap: break-word;
    }
    .obs-explain-table th { background: var(--obs-primary-soft); }
    .obs-explain-table td:nth-child(1) { min-width: 11rem; }
    .obs-explain-table td:nth-child(2) { min-width: 7rem; }
    .obs-explain-table td:nth-child(3) { min-width: 8rem; }
    .obs-explain-table td:nth-child(4), .obs-explain-table td:nth-child(5) { min-width: 14rem; }
    .obs-explain-dl { display: grid; gap: 0.15rem; margin: 0; font-size: 0.85rem; }
    .obs-explain-dl dt { color: var(--obs-text); font-weight: 800; margin-top: 0.3rem; }
    .obs-explain-dl dd { margin: 0; color: var(--obs-muted); overflow-wrap: anywhere; }
    .obs-explain-dl dd dl { display: grid; grid-template-columns: max-content 1fr; gap: 0.1rem 0.8rem; margin: 0; }
    .obs-explain-dl dd dl dt { margin: 0; font-weight: 700; }
    @media (max-width: 640px) {
        .obs-explain-dl dd dl { grid-template-columns: 1fr; gap: 0; }
        .obs-explain-dl dd dl dd { margin-bottom: 0.3rem; }
    }
    [class*="st-key-obs_explain_"] button:focus-visible {
        outline: 3px solid #25243A !important;
        outline-offset: 2px !important;
    }

    /* Plain-language reading cards */
    [class*="st-key-obs_card_"] {
        padding: 0.85rem 0.95rem;
        border: 1px solid var(--obs-border);
        border-radius: var(--obs-radius);
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }
    [class*="st-key-obs_card_"] [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
    [class*="st-key-obs_card_"] [data-testid="stVerticalBlock"] { gap: 0.4rem; }
    .obs-card { display: grid; gap: 0.25rem; padding-left: 0.7rem; border-left: 4px solid var(--obs-border); }
    .obs-card--high { border-left-color: #B3261E; }
    .obs-card--medium { border-left-color: #8A5A00; }
    .obs-card--low { border-left-color: #1B6E3A; }
    [class*="st-key-obs_card_"] p { margin: 0; }
    [class*="st-key-obs_card_"] p.obs-card-title { color: var(--obs-text); font-size: 0.95rem; font-weight: 800; }
    [class*="st-key-obs_card_"] p.obs-card-value {
        color: var(--obs-text); font-size: 2rem; font-weight: 800; line-height: 1.1;
    }
    [class*="st-key-obs_card_"] p.obs-card-detail { color: var(--obs-text); font-size: 0.9rem; font-weight: 700; }
    [class*="st-key-obs_card_"] p.obs-card-text { color: var(--obs-muted); font-size: 0.85rem; line-height: 1.35; }
    [class*="st-key-obs_card_"] p.obs-card-level { color: var(--obs-text); font-size: 0.9rem; font-weight: 800; }
    [class*="st-key-obs_card_"] button:focus-visible,
    [data-testid="stPopover"] button:focus-visible {
        outline: 3px solid #25243A !important;
        outline-offset: 2px !important;
    }

    /* Stage selector in "Adjudicaciones abiertas por etapa" */
    .st-key-obs_stage_nav {
        padding: 0.8rem 0.9rem;
        border: 1px solid var(--obs-border);
        border-radius: var(--obs-radius);
        background: var(--obs-card);
        box-shadow: var(--obs-shadow);
    }
    .st-key-obs_stage_nav [data-testid="stHorizontalBlock"] {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(min(100%, 11.5rem), 1fr));
        gap: 0.6rem;
    }
    .st-key-obs_stage_nav [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        width: 100% !important;
        flex: none !important;
    }
    .st-key-obs_stage_nav [data-testid="stColumn"] [data-testid="stVerticalBlock"] { gap: 0.25rem; }
    .st-key-obs_stage_nav [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
    .st-key-obs_stage_nav .stButton button {
        justify-content: flex-start;
        text-align: left;
        min-height: 2.75rem;
    }
    .st-key-obs_stage_nav .stButton button:hover { transform: none !important; }
    .st-key-obs_stage_nav .stButton button:disabled { opacity: 0.75; }
    .st-key-obs_stage_nav p.obs-nav-title { margin: 0 0 0.2rem; }
    .st-key-obs_stage_nav p.obs-stage-note,
    .st-key-obs_stage_nav p.obs-nav-desc {
        margin: 0;
        color: var(--obs-muted);
        font-size: 0.82rem;
        line-height: 1.3;
    }
    .st-key-obs_stage_nav p.obs-stage-note { font-size: 0.85rem; margin-bottom: 0.4rem; }
    .st-key-obs_stage_nav p.obs-stage-empty {
        margin: 0.15rem 0 0;
        color: var(--obs-text);
        font-size: 0.8rem;
        font-weight: 700;
    }
    .st-key-obs_stage_nav button:focus-visible {
        outline: 3px solid #25243A !important;
        outline-offset: 2px !important;
    }
    @media (max-width: 640px) {
        .st-key-obs_stage_nav [data-testid="stHorizontalBlock"] {
            grid-template-columns: repeat(2, minmax(0, 1fr));
        }
        .st-key-obs_stage_nav p.obs-nav-desc { display: none; }
    }
    @media (max-width: 1100px) {
        .st-key-obs_main_nav [data-testid="stHorizontalBlock"] {
            grid-template-columns: repeat(2, minmax(0, 1fr));
        }
    }
    @media (max-width: 480px) {
        .st-key-obs_main_nav [data-testid="stHorizontalBlock"] {
            grid-template-columns: minmax(0, 1fr);
        }
    }
</style>
""", unsafe_allow_html=True)

OBSERVADOR_COLORS = [
    "#6C5CE7", "#4F9CF9", "#33B66B", "#F2A71B",
    "#EF5350", "#9B8AFB", "#25B7B0",
]
observador_plotly_template = go.layout.Template(pio.templates["plotly_white"])
observador_plotly_template.layout.update(
    font=dict(
        family='Inter, "Segoe UI", Arial, sans-serif',
        size=12,
        color="#555064",
    ),
    title=dict(
        font=dict(size=15, color="#25243A"),
        x=0.02,
        xanchor="left",
    ),
    legend=dict(
        font=dict(size=12, color="#555064"),
        title=dict(font=dict(size=12, color="#555064")),
    ),
    hoverlabel=dict(
        font=dict(
            family='Inter, "Segoe UI", Arial, sans-serif',
            size=13,
        )
    ),
    xaxis=dict(
        title_font=dict(size=12),
        tickfont=dict(size=12),
        gridcolor="#EFEEF5",
        zerolinecolor="#E5E3ED",
    ),
    yaxis=dict(
        title_font=dict(size=12),
        tickfont=dict(size=12),
        gridcolor="#EFEEF5",
        zerolinecolor="#E5E3ED",
    ),
    colorway=OBSERVADOR_COLORS,
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
)
pio.templates["observador"] = observador_plotly_template
pio.templates.default = "observador"
px.defaults.template = "observador"
px.defaults.color_discrete_sequence = OBSERVADOR_COLORS

if not hasattr(st, "_observador_original_plotly_chart"):
    st._observador_original_plotly_chart = st.plotly_chart


def _compact_plotly_chart(figure_or_data, *args, **kwargs):
    """Apply shared chart layout without changing data or interactions."""
    if isinstance(figure_or_data, go.Figure):
        analytical_context.annotate_figure(figure_or_data)
        style_dashboard_figure(figure_or_data)

    return st._observador_original_plotly_chart(
        figure_or_data, *args, **kwargs
    )


st.plotly_chart = _compact_plotly_chart

# ── Footer asset, rendered in normal flow after the active view ──
import base64 as _b64_for_logo
_logo_path = Path(__file__).parent / "assets" / "fa_logo.svg"
if _logo_path.exists():
    _logo_b64 = _b64_for_logo.b64encode(_logo_path.read_bytes()).decode("utf-8")

DATA_DIR = Path(__file__).parent / "data"
COSTA_RICA_TIMEZONE = ZoneInfo("America/Costa_Rica")

# ── external link helpers ─────────────────────────────────────────────────────

NEXUS_BASE_URL = "https://nexuspj.poder-judicial.go.cr/document"
CGR_SEARCH_URL = "https://cgrbuscador.cgr.go.cr/BuscadorWebCGR/queryGET?searchEsp=BeIF"


def _normalize_external_ref(ref_value):
    """Normalize IDs used to build external URLs (Nexus/CGR)."""
    if pd.isna(ref_value):
        return None

    ref = str(ref_value).strip()
    if not ref or ref.lower() == "nan":
        return None

    # Handle values read as floats (e.g., "2024000123.0").
    if ref.endswith(".0") and ref.replace(".", "", 1).isdigit():
        ref = ref[:-2]

    return ref


NEXUS_CASES_FILENAME = "nexus_cases.csv"


def _nexus_url(document_url):
    """Return the official Nexus document URL, or None.

    Nexus resolves documents by their document id (for example sen-1-0007-1422707);
    case numbers such as 26-012117-0007-CO are not valid in the URL.
    """
    url = _normalize_external_ref(document_url)
    return url if url and url.startswith(("https://", "http://")) else None


def _cgr_url(official_url=None):
    ref = _normalize_external_ref(official_url)
    return ref if ref and ref.startswith(("https://", "http://")) else CGR_SEARCH_URL

# ── product category mapping ─────────────────────────────────────────────────

import re

CATEGORY_RULES = [
    ("Infraestructura y Construcción", [
        r"construcci[oó]n", r"acera", r"paviment", r"asfalt", r"muro\b", r"puente",
        r"alcantarill", r"obra[s]?\b", r"cimenta", r"demolici", r"remodelaci",
        r"reparaci[oó]n.*(edifici|inmueble|infraestructur)", r"techado", r"cubierta.*techo",
        r"nave industrial", r"dise[ñn]o.*plano", r"topograf",
        r"acondicionamiento.*sal[oó]n", r"mejora.*parque", r"gavion",
        r"instalaci[oó]n.*(red|el[eé]ctric|mec[aá]nic)", r"soldadura",
    ]),
    ("Tecnología e Informática", [
        r"comput", r"servidor", r"laptop", r"notebook", r"portatil|portátil",
        r"software", r"licencia.*software", r"sistema.*inform",
        r"switch", r"router", r"firewall", r"ups\b", r"rack\b",
        r"imac\b", r"macbook", r"ipad\b", r"monitor\b",
        r"impresora", r"plotter", r"disco.*duro", r"webcam", r"web\s*cam",
        r"microsoft|office\s*365|sql.server", r"nube|cloud",
        r"red.*datos|fibra.*[oó]ptica|cableado.*estructurado",
        r"cibersegur|antivirus|fortinet|forti\w+", r"backup|respaldo.*autom",
        r"docking\b", r"arcgis|autocad|cad\b|zwcad", r"adobe",
        r"milestone|alarm\s*center", r"blip\b", r"elisiam",
        r"hosting|hospedaje.*nube", r"dominio.*web",
        r"firma.*digital", r"punto.*acceso.*inal[aá]mbric",
        r"tel[eé]fono.*ip|tel[eé]fono.*celular|iphone",
    ]),
    ("Vehículos y Transporte", [
        r"veh[ií]culo", r"cami[oó]n", r"automóvil|autom[oó]vil",
        r"motocicleta", r"flotilla", r"arrendamiento.*veh",
        r"gr[uú]a\b", r"remolque", r"llanta", r"neum[aá]tico",
        r"combustible|gasolina|di[eé]sel", r"lubricant",
        r"taller.*mec[aá]nic|mec[aá]nica.*automotriz",
        r"repuesto.*vehic", r"alquiler.*cami[oó]n",
    ]),
    ("Seguridad y Vigilancia", [
        r"seguridad", r"vigilancia", r"alarma", r"c[aá]mara.*seguridad",
        r"monitoreo|cctv", r"arma.*fuego|munici[oó]n",
        r"polic[ií]a", r"chaleco.*antibal", r"detector",
        r"control.*acceso", r"barrera.*autom",
    ]),
    ("Servicios Profesionales", [
        r"consultor[ií]a", r"asesor[ií]a", r"servicios.*profesionales",
        r"abogad[oa]|legal|jur[ií]dic", r"auditor[ií]a",
        r"contab|nicsp", r"notari", r"peritaje",
        r"estudio.*t[eé]cnico|estudio.*factibilidad",
        r"dise[ñn]o.*arquitect", r"arquitect",
        r"ingenier[ií]a.*civil|ingenier[ií]a.*el[eé]ctric",
        r"plan.*regulador|plan.*desarrollo",
    ]),
    ("Mantenimiento y Reparación", [
        r"mantenimiento", r"reparaci[oó]n", r"correctivo|preventivo",
        r"limpieza", r"fumigaci|plaga|desinfec",
        r"pintura.*edifici|pintura.*inmueble", r"fontaner",
        r"aire.*acondicionado.*manten", r"ascensor",
        r"jardin|chapea|poda|[aá]reas.*verdes",
    ]),
    ("Materiales y Suministros", [
        r"papel\b|papel.*bond", r"tinta\b|t[oó]ner", r"cartucho",
        r"material.*oficina", r"suministro", r"tuber[ií]a",
        r"pintura\b", r"cemento|concreto|bloques",
        r"herramienta", r"ferret", r"tornillo|clavo|tuerca",
        r"uniforme|indumentaria|vestuario|camisa",
        r"recipiente|basurer|contenedor",
        r"se[ñn]al[ée]tica|r[oó]tulo", r"letras.*volum[eé]tric",
    ]),
    ("Salud y Bienestar Social", [
        r"salud", r"m[eé]dic[oa]", r"hospital", r"cl[ií]nica",
        r"psicol[oó]g", r"rehabilitaci", r"discapacidad",
        r"esterilizaci[oó]n|castraci[oó]n", r"vacun",
        r"adulto.*mayor", r"ni[ñn]ez|cecudi",
        r"social\b|bienestar|vulnerab",
        r"mascarilla|equipo.*protecci[oó]n.*personal",
    ]),
    ("Capacitación y Eventos", [
        r"capacitaci[oó]n", r"taller\b", r"curso\b", r"congreso",
        r"seminario", r"charla\b", r"formaci[oó]n",
        r"evento|festival|feria\b|foro\b",
        r"alquiler.*hotel|alquiler.*instalacion|alquiler.*sal[oó]n",
        r"team.building|log[ií]stica.*evento",
        r"patrocin", r"rendici[oó]n.*cuentas",
    ]),
    ("Comunicación y Publicidad", [
        r"publicidad|public.*medios", r"campa[ñn]a.*divulgaci",
        r"medios.*comunicaci[oó]n", r"televisi[oó]n|tv\b|canal\b",
        r"radio\b|prensa\b|peri[oó]dico",
        r"dise[ñn]o.*gr[aá]fico|impresi[oó]n.*material",
        r"redes.*sociales", r"comunicaci[oó]n.*institucional",
        r"correo.*masivo",
    ]),
    ("Alquiler de Maquinaria y Equipos", [
        r"alquiler.*maquinaria", r"alquiler.*equipo",
        r"retroexcavadora|excavadora|compactador",
        r"hidrovaciador|tragante|pozo",
        r"arrendamiento.*impresora|arrendamiento.*comput",
        r"arrendamiento.*radio",
        r"caba[ñn]a.*sanitaria",
    ]),
    ("Alimentación", [
        r"aliment", r"comida\b", r"bebida", r"almuerzo",
        r"desayuno", r"catering|servicio.*comedor",
        r"jugo|quequit|refrescos", r"percolador|caf[eé]\b",
    ]),
    ("Medio Ambiente y Residuos", [
        r"residuo|desecho|reciclaje|reciclado",
        r"ambiente|ambiental|ecol[oó]g",
        r"reforestaci|pl[aá]ntula|vivero|[aá]rbol",
        r"agua.*potable|acueducto",
        r"contaminaci|emisiones",
        r"manejo.*residuo",
    ]),
]

def categorize_description(desc: str) -> str:
    if not desc or not isinstance(desc, str):
        return "Sin categoría"
    text = desc.lower().replace("\xa0", " ")
    for category, patterns in CATEGORY_RULES:
        for pat in patterns:
            if re.search(pat, text):
                return category
    return "Otros"

INSTITUTIONS = {
    "Municipalidad de Montes de Oca (3014042053)": "3014042053",
    "Municipalidad de San José (3014042058)": "3014042058",
    "Municipalidad de Desamparados (3014042048)": "3014042048",
    "Municipalidad de Pérez Zeledón (3014042056)": "3014042056",
    "Municipalidad de Belén (3014042090)": "3014042090",
    "Municipalidad de Heredia (Cantón Central) (3014042092)": "3014042092",
    "Municipalidad de Goicoechea (3014042051)": "3014042051",
    "Municipalidad de León Cortés (3014042052)": "3014042052",
    "Municipalidad de Moravia (3014042055)": "3014042055",
}
MUNICIPALITY_NAMES = {code: label.split(" (")[0] for label, code in INSTITUTIONS.items()}
PROVIDER_COLUMN_HELP = {
    "Proveedor": "proveedor_adjudicado", "Naturaleza jurídica": "tipo_proveedor",
    "Cédula": "cedula_proveedor", "Monto Total (₡)": "monto_adjudicado",
    "Tamaño": "tamano_proveedor", "Provincia": "ubicacion_proveedor",
    "Cantón": "ubicacion_proveedor",
}


def _provider_column_help(frame: pd.DataFrame) -> dict:
    return help_ui.column_help({k: v for k, v in PROVIDER_COLUMN_HELP.items() if k in frame.columns})

# ── data loading ──────────────────────────────────────────────────────────────

def data_files_version(pattern: str) -> tuple:
    """Cache key that changes whenever a matching data file is replaced."""
    return tuple((path.name, path.stat().st_mtime_ns) for path in sorted(DATA_DIR.glob(pattern)))


CLASSIFIER_VERSION = Path(classifier_module.__file__).stat().st_mtime_ns
PREPARATION_VERSION = tuple(
    path.stat().st_mtime_ns for path in (
        Path(__file__), Path(classifier_module.__file__),
        Path(parse_sicop_dates.__code__.co_filename),
        Path(normalize_text_series.__code__.co_filename),
        Path(supplier_relationships.__file__),
        Path(provider_profile.__file__),
    )
)


@st.cache_data(ttl=3600, show_spinner=False)
def load_cgr_expense_catalog(data_version: tuple = ()) -> dict[str, str]:
    path = DATA_DIR / "cgr_budget_execution_detail_2020_2026.parquet"
    return load_account_catalog(path) if path.exists() else {}


@st.cache_data(ttl=3600, show_spinner=False)
def _classify_cgr_pairs(
    pairs: tuple[tuple[str, str], ...], rules_version: int, data_version: tuple
) -> dict:
    catalog = load_cgr_expense_catalog(data_version)
    lookup = {}
    for description, category in pairs:
        result = classify_description(description, category)
        lookup[(description, category)] = (
            result.code,
            catalog.get(result.code, "") if result.code else "Sin clasificar",
            result.confidence,
            result.rule,
        )
    return lookup


def add_cgr_subaccount(frame: pd.DataFrame, category_column: str = "categoría") -> pd.DataFrame:
    """Add the CGR expense sub-account inferred from each procedure description."""
    columns = [
        "subcuenta_cgr", "subcuenta_cgr_descripcion",
        "subcuenta_cgr_confianza", "subcuenta_cgr_regla",
    ]
    output = frame.copy()
    if output.empty:
        for column in columns:
            output[column] = pd.Series(dtype="object")
        return output

    descriptions = output["descripción"].fillna("").astype(str)
    categories = (
        output[category_column].fillna("").astype(str)
        if category_column in output.columns
        else pd.Series("", index=output.index)
    )
    pairs = list(zip(descriptions, categories))
    lookup = _classify_cgr_pairs(
        tuple(dict.fromkeys(pairs)),
        CLASSIFIER_VERSION,
        data_files_version("cgr_budget_execution_detail_2020_2026.parquet"),
    )
    for position, column in enumerate(columns):
        output[column] = [lookup[pair][position] for pair in pairs]
    return output


@st.cache_data(ttl=3600)
def load_tables(cedula: str, data_version: tuple = ()) -> dict[str, pd.DataFrame]:
    tables = {}
    for name in ["adjudicaciones", "contratos", "ordenes_pedido",
                  "detalle_pliego", "proveedores", "ofertas", "adjudicatarios",
                  "estados_concurso"]:
        path = DATA_DIR / f"{cedula}_{name}.parquet"
        if path.exists():
            try:
                tables[name] = normalize_source_frame(pd.read_parquet(path))
                tables[name].attrs["source_available"] = True
            except (OSError, ValueError) as exc:
                from data_availability import DataAvailability, log_status, render_status

                log_status(DataAvailability.QUERY_ERROR, source=f"SICOP · {name}", field="table",
                           identifiers={"institution": cedula}, error_type=type(exc).__name__)
                render_status(DataAvailability.QUERY_ERROR, detail=f"Fuente SICOP: {name}.")
                tables[name] = pd.DataFrame()
                tables[name].attrs["retrieval_error"] = True
                tables[name].attrs["error_type"] = type(exc).__name__
        else:
            tables[name] = pd.DataFrame()
            tables[name].attrs["source_available"] = False
    return tables


@st.cache_data(ttl=3600, show_spinner=False)
def load_provider_registry(data_version: tuple = ()) -> pd.DataFrame:
    return provider_profile.load_registry(DATA_DIR)


@st.cache_data(ttl=3600, show_spinner=False)
def load_related_tables(cedula, source_version, registry_version, relation_version, _tables, _registry):
    return supplier_relationships.integrate_tables(_tables, _registry)


@st.cache_data(ttl=3600, show_spinner=False)
def load_provenance_infos(
    cedula, data_version, _tables, _award_dates, _cgr_rows, _laws, _cases, _audit, registry_rows,
):
    return data_provenance.build_infos(
        cedula, DATA_DIR, _tables, _award_dates, _cgr_rows, _laws, _cases, _audit, registry_rows,
    )


@st.cache_data(ttl=3600, show_spinner=False)
def load_provider_award_index(data_version: tuple = ()) -> pd.DataFrame:
    return provider_profile.award_index(DATA_DIR)


def _join_unique_text(frame: pd.DataFrame, key: str, column: str) -> pd.Series:
    groups = frame.groupby(key).size().index
    unique = frame[[key, column]].copy()
    unique[column] = normalize_text_series(unique[column], field=column)
    unique = unique.dropna().drop_duplicates().sort_values(column)
    if unique.empty and len(groups):
        return pd.Series("", index=groups, name=column)
    return unique.groupby(key)[column].agg(" | ".join).reindex(groups, fill_value="")


def prepare_data(tables: dict[str, pd.DataFrame]):
    tables = supplier_relationships.integrate_tables(tables)
    adj = supplier_relationships.latest_awards(tables["adjudicaciones"])
    con = tables["contratos"].copy()
    op  = tables["ordenes_pedido"].copy()
    dp  = tables["detalle_pliego"].copy()
    prov = tables["proveedores"].copy()
    awarded_prov = tables["adjudicatarios"].copy()

    # Normalize minimal schema so empty/incomplete source files do not crash the app.
    def _ensure_cols(df: pd.DataFrame, required: dict[str, object]) -> pd.DataFrame:
        for col, default in required.items():
            if col not in df.columns:
                df[col] = default
        return df

    adj = _ensure_cols(adj, {
        "fecha adj firme": pd.NA,
        "fecha comunicación": pd.NA,
        "número de procedimiento": pd.NA,
        "desierto": "",
        "monto adjudicado api": pd.NA,
        "descripción api": "",
        "tipo procedimiento api": pd.NA,
    })
    con = _ensure_cols(con, {
        "cédula proveedor": pd.NA,
        "nro procedimiento": pd.NA,
        "nro contrato": pd.NA,
        "vigencia contrato": pd.NA,
        "unidad vigencia": "",
    })
    op = _ensure_cols(op, {
        "monto orden pedido": pd.NA,
        "tipo cambio crc": pd.NA,
        "tipo moneda": "",
        "número procedimiento": pd.NA,
        "no contrato": pd.NA,
    })
    dp = _ensure_cols(dp, {
        "número procedimiento": pd.NA,
        "descripción": "",
        "tipo procedimiento": pd.NA,
        "modalidad procedimiento": pd.NA,
        "nombre unidad compra": pd.NA,
        "fecha publicación": pd.NA,
        "fecha cierre recepción": pd.NA,
    })
    prov = _ensure_cols(prov, {
        "cédula proveedor": pd.NA,
        "nombre proveedor": pd.NA,
        "tipo proveedor": pd.NA,
        "tamaño proveedor": pd.NA,
        "provincia": pd.NA,
    })
    awarded_prov = _ensure_cols(awarded_prov, {
        "número de procedimiento": pd.NA,
        "cédula proveedor": pd.NA,
        "nombre proveedor": pd.NA,
        "monto adjudicado": pd.NA,
        "moneda": pd.NA,
        "monto adjudicado crc": pd.NA,
    })

    # ── amounts ──
    op["monto"]     = normalize_numeric_series(op["monto orden pedido"], field="monto orden pedido")
    op["cambio"]    = normalize_numeric_series(op["tipo cambio crc"], field="tipo cambio crc")
    op["monto_crc"] = np.where(
        op["tipo moneda"].str.upper() == "CRC", op["monto"], op["monto"] * op["cambio"]
    )

    # ── dates ──
    adj["fecha_adj"] = pd.to_datetime(adj["fecha adj firme"], errors="coerce")
    adj["fecha_com"] = pd.to_datetime(adj.get("fecha comunicación", pd.Series(dtype="object")),
                                      errors="coerce")
    dp["descripción"] = dp["descripción"].fillna("").str.replace("\xa0", " ")

    # ── 1. amounts per procedure (from ordenes_pedido) ──
    op_proc = (
        op.groupby("número procedimiento")
        .agg(monto_total_crc=("monto_crc", lambda values: values.sum(min_count=1)),
             n_lineas_op=("monto_crc", "count"))
        .reset_index()
        .rename(columns={"número procedimiento": "_proc"})
    )

    # Adjudicatarios are authoritative; contracts are only an evidenced fallback.
    prov_proc = (
        pd.concat({
            "proveedores": _join_unique_text(awarded_prov, "número de procedimiento", "nombre proveedor"),
            "cedulas_prov": _join_unique_text(awarded_prov, "número de procedimiento", "cédula proveedor"),
            "fuente relación": _join_unique_text(awarded_prov, "número de procedimiento", "fuente relación"),
            "n_contratos": con.groupby("nro procedimiento")["nro contrato"].nunique().rename_axis("número de procedimiento"),
        }, axis=1)
        .reset_index()
        .rename(columns={"número de procedimiento": "_proc"})
    )

    # ── 3. description + tipo from detalle_pliego ──
    dp["categoría"] = dp["descripción"].apply(categorize_description)
    dp["fecha_publicacion"] = parse_sicop_dates(dp["fecha publicación"])
    dp["fecha_cierre"]      = parse_sicop_dates(dp["fecha cierre recepción"])
    dp_uniq = (
        dp.sort_values("número procedimiento")
        .drop_duplicates(subset="número procedimiento")
        [["número procedimiento", "descripción", "categoría", "tipo procedimiento",
          "modalidad procedimiento", "nombre unidad compra",
          "fecha_publicacion", "fecha_cierre"]]
        .rename(columns={"número procedimiento": "_proc"})
    )

    # ── 4. enrich adjudicaciones ──
    enriched = (
        adj
        .merge(op_proc,   left_on="número de procedimiento", right_on="_proc", how="left")
        .drop(columns=["_proc"], errors="ignore")
        .merge(prov_proc, left_on="número de procedimiento", right_on="_proc", how="left")
        .drop(columns=["_proc"], errors="ignore")
        .merge(dp_uniq,   left_on="número de procedimiento", right_on="_proc", how="left")
        .drop(columns=["_proc"], errors="ignore")
    )
    enriched["monto_total_crc"] = pd.to_numeric(
        enriched["monto_total_crc"], errors="coerce"
    )
    api_amount = normalize_numeric_series(enriched["monto adjudicado api"], field="monto adjudicado api")
    enriched["monto_total_crc"] = enriched["monto_total_crc"].combine_first(api_amount)

    api_description = (
        enriched["descripción api"].fillna("").astype(str).str.replace("\xa0", " ")
    )
    missing_description = enriched["descripción"].fillna("").str.strip().eq("")
    enriched.loc[missing_description, "descripción"] = api_description[missing_description]
    missing_category = enriched["categoría"].isna()
    enriched.loc[missing_category, "categoría"] = enriched.loc[
        missing_category, "descripción"
    ].apply(categorize_description)

    missing_type = enriched["tipo procedimiento"].fillna("").astype(str).str.strip().eq("")
    enriched.loc[missing_type, "tipo procedimiento"] = enriched.loc[
        missing_type, "tipo procedimiento api"
    ]
    enriched["n_contratos"]     = enriched["n_contratos"].fillna(0).astype(int)

    # ── 5. vigencia from contratos (contract duration) ──
    con["vigencia_num"] = pd.to_numeric(con["vigencia contrato"], errors="coerce")
    con["unidad_vig"]   = con.get("unidad vigencia", pd.Series(dtype="object")).fillna("").str.strip()
    con["vigencia_dias"] = np.where(
        con["unidad_vig"].str.lower().str.startswith("año"), con["vigencia_num"] * 365,
        np.where(con["unidad_vig"].str.lower().str.startswith("mes"), con["vigencia_num"] * 30, np.nan)
    )
    vig_proc = (
        con.groupby("nro procedimiento")
        .agg(vigencia_dias=("vigencia_dias", "mean"))
        .reset_index()
        .rename(columns={"nro procedimiento": "_proc"})
    )
    enriched = enriched.merge(vig_proc, left_on="número de procedimiento",
                              right_on="_proc", how="left").drop(columns=["_proc"], errors="ignore")

    # ── 6. compute plazo columns ──
    enriched["plazo_proceso_dias"] = (enriched["fecha_adj"] - enriched["fecha_publicacion"]).dt.days
    enriched["ventana_ofertas_dias"] = (enriched["fecha_cierre"] - enriched["fecha_publicacion"]).dt.days

    # ── 6b. annualized amount (monto / (vigencia_dias / 360)) ──
    enriched["monto_anualizado"] = np.where(
        enriched["vigencia_dias"] > 0,
        enriched["monto_total_crc"] / (enriched["vigencia_dias"] / 360),
        np.nan,
    )

    # ── 7. proveedor‑level amounts (for top‑proveedor ranking) ──
    op_con = supplier_relationships.link_orders(op, con, prov)

    # ── 8. classify procedures by stage ──
    enriched = add_cgr_subaccount(enriched)
    enriched = reassign_other_categories(enriched)
    con_procs = set(con["nro procedimiento"].dropna().unique())
    op_procs = set(op["número procedimiento"].dropna().unique())

    enriched["_has_contrato"] = enriched["número de procedimiento"].isin(con_procs)
    enriched["_has_op"] = enriched["número de procedimiento"].isin(op_procs)

    enriched["etapa"] = np.where(
        enriched["_has_contrato"] & enriched["_has_op"],
        "Completo",
        np.where(
            enriched["_has_contrato"],
            "Contrato sin Orden de Pedido",
            "Adjudicado sin Contrato",
        ),
    )

    # Split: only complete procedures for the Adjudicaciones view
    enriched_complete = enriched[enriched["etapa"] == "Completo"].copy()
    enriched_in_process = enriched[enriched["etapa"] != "Completo"].copy()

    # ── 9. detect statistical anomalies (unusual cycle times or amounts for their procedure type) ──
    def flag_anomalies(df):
        """Flag procedures with unusual characteristics using z-scores"""
        df_copy = df.copy()
        df_copy["es_anomalia"] = 0
        
        if len(df_copy) > 3 and "plazo_proceso_dias" in df_copy.columns:
            # Z-score based detection on cycle time
            mean_plazo = df_copy["plazo_proceso_dias"].mean()
            std_plazo = df_copy["plazo_proceso_dias"].std()
            
            if std_plazo > 0:
                z_scores = np.abs((df_copy["plazo_proceso_dias"] - mean_plazo) / std_plazo)
                df_copy["es_anomalia"] = np.where(z_scores > 2, 1, df_copy["es_anomalia"])
            
            # Z-score detection on amount (if available)
            if "monto_total_crc" in df_copy.columns:
                mean_monto = df_copy[df_copy["monto_total_crc"] > 0]["monto_total_crc"].mean()
                std_monto = df_copy[df_copy["monto_total_crc"] > 0]["monto_total_crc"].std()
                
                if std_monto > 0 and pd.notna(mean_monto):
                    z_scores_monto = np.abs((df_copy["monto_total_crc"] - mean_monto) / std_monto)
                    df_copy["es_anomalia"] = np.where(z_scores_monto > 2, 1, df_copy["es_anomalia"])
        
        return df_copy
    
    enriched_complete = flag_anomalies(enriched_complete)
    enriched_in_process = flag_anomalies(enriched_in_process)
    enriched = flag_anomalies(enriched)

    return enriched, enriched_complete, enriched_in_process, op_con, op


@st.cache_data(ttl=3600, max_entries=3, show_spinner=False)
def load_prepared_data(
    cedula: str, data_version: tuple, cgr_version: tuple, rules_version: tuple,
    _tables: dict[str, pd.DataFrame],
):
    # Explicit snapshot/rule versions cover the excluded, already-loaded tables.
    return prepare_data(_tables)


@st.cache_data(ttl=3600, max_entries=3, show_spinner=False)
def load_observed_cycles(
    cedula: str, data_version: tuple, rules_version: int,
    _tables: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    from timeline_analysis import calculate_cycle_times, calculate_sla_status

    for name in ("adjudicaciones", "contratos", "ordenes_pedido", "detalle_pliego"):
        path = DATA_DIR / f"{cedula}_{name}.parquet"
        if not path.exists():
            raise FileNotFoundError(f"No such file or directory: '{path}'")
    cycles = calculate_cycle_times(
        _tables["adjudicaciones"], _tables["contratos"],
        _tables["ordenes_pedido"], _tables["detalle_pliego"],
        proc_type_col="tipo procedimiento",
    )
    return calculate_sla_status(cycles, proc_type_col="tipo procedimiento")


def _reset_shared_filters():
    for key in ("dashboard_years", "dashboard_categories", "dashboard_types"):
        st.session_state[key] = []
    st.session_state["dashboard_include_unknown"] = True


def _change_institution():
    for key in ("dashboard_years", "dashboard_categories", "dashboard_types"):
        st.session_state.pop(key, None)


def _queue_saved_filters(filters):
    st.session_state["_pending_saved_filters"] = filters


_local_state_keys = {
    "dashboard_gasto_page", "dashboard_etapas_page", "dashboard_legal_page",
    "dashboard_selected_provider", "anual_rapidas", "anual_temporal", "anual_cat",
    "anual_tipo", "anual_top50", "anual_detail", "anual_anom", "prov_slider",
    "cgr_sub_conf", "of_status", "of_tipos", "of_cats", "legal_law_sel",
    "legal_cases_all", "legal_cases_jur", "legal_case_sel", "legal_audit_sel",
    "legal_corr_type", "main_glossary_search",
    "dur_only_atypical", "dur_classes", "dur_sort",
    "provider_history_query", "provider_history_sort", "provider_history_direction",
    "provider_history_size", "provider_history_page",
}
for _key in list(st.session_state):
    if _key in _local_state_keys or _key.startswith((
        "dashboard_cgr_page_", "cgr_detail_year_", "cgr_flow_",
        "cgr_account_search_", "cgr_account_level_",
        "cgr_account_expand_",
        "prov_filter_",
    )):
        st.session_state[_key] = st.session_state[_key]

if "_pending_saved_filters" in st.session_state:
    try:
        restored = saved_filter_state(st.session_state.pop("_pending_saved_filters"), INSTITUTIONS)
        st.session_state.update(restored)
        st.sidebar.success("Vista aplicada. Se restauraron los filtros compartidos.")
    except ValueError as exc:
        st.sidebar.error(str(exc))

st.sidebar.title("🏛️ Observatorio de Gasto Público")
st.sidebar.markdown("---")

if not st.session_state.get("_deeplink_handled"):
    # Direct access by URL: ?institucion=<cédula>&procedimiento=<número>
    st.session_state["_deeplink_handled"] = True
    _link_institution = st.query_params.get("institucion")
    _link_procedure = st.query_params.get("procedimiento")
    _link_label = next((name for name, code in INSTITUTIONS.items() if code == _link_institution), None)
    if _link_label:
        st.session_state["dashboard_institution"] = _link_label
    if _link_procedure:
        st.session_state["proc_lookup_input"] = _link_procedure
        st.session_state["procedure_dialog_open"] = True
        st.session_state["procedure_origin"] = "enlace directo"

st.session_state.setdefault("dashboard_institution", "Municipalidad de Montes de Oca (3014042053)")
sel_inst = st.sidebar.selectbox(
    "Institución",
    list(INSTITUTIONS.keys()),
    index=None, key="dashboard_institution", on_change=_change_institution,
)
cedula = INSTITUTIONS[sel_inst]
inst_label = sel_inst.split(" (")[0]

with st.spinner("Cargando datos de la institución...", show_time=True):
    institution_data_version = data_files_version(f"{cedula}_*.parquet")
    tables = load_tables(cedula, institution_data_version)
    registry_version = (
        data_files_version("*_proveedores.parquet"),
        Path(provider_profile.__file__).stat().st_mtime_ns,
        Path(supplier_relationships.__file__).stat().st_mtime_ns,
    )
    provider_registry = load_provider_registry(registry_version)
    tables = load_related_tables(
        cedula, institution_data_version, registry_version, PREPARATION_VERSION,
        tables, provider_registry,
    )
    enriched_all, enriched_complete, enriched_in_process, op_con, op_raw = load_prepared_data(
        cedula, institution_data_version,
        data_files_version("cgr_budget_execution_detail_2020_2026.parquet"),
        (PREPARATION_VERSION, registry_version), tables,
    )

# Master year filter: use the union of SICOP and CGR coverage.
valid_dates = enriched_all["fecha_adj"].dropna()
sicop_years = {
    int(year) for year in valid_dates.dt.year.unique()
}
try:
    cgr_aggregate, _ = load_cgr_budget_data(DATA_DIR, cgr_data_version(DATA_DIR))
    cgr_years = set(
        cgr_aggregate.loc[
            cgr_aggregate["institution_id"] == cedula, "fiscal_year"
        ].tolist()
    )
except (FileNotFoundError, ValueError) as exc:
    cgr_years = set()
    st.sidebar.error(f"No fue posible cargar los años de CGR: {exc}")

all_years = sorted(sicop_years | cgr_years)
categorias = sorted(enriched_all["categoría"].dropna().unique())
tipos = sorted(enriched_all["tipo procedimiento"].dropna().unique())
for _filter_key, _options in (
    ("dashboard_years", all_years), ("dashboard_categories", categorias),
    ("dashboard_types", tipos),
):
    if _filter_key in st.session_state:
        _values = st.session_state[_filter_key]
        _supported = [value for value in _values if value in _options]
        if _supported != _values:
            st.sidebar.warning(
                "La vista contiene valores no disponibles para esta institución. "
                "Se aplican solo los compatibles; una selección vacía significa todos."
            )
            st.session_state[_filter_key] = _supported
st.session_state.setdefault("dashboard_years", all_years)
sel_years = st.sidebar.multiselect(
    "Año(s)", all_years, key="dashboard_years",
    help="Sin selección significa todos los años disponibles, tanto en SICOP como en CGR.",
)

st.sidebar.caption(
    "Filtros de contrataciones (SICOP): producto, tipo y registros sin fecha o dimensión. "
    "No aplican al presupuesto CGR; se conservan al cambiar de módulo."
)
# categoría filter
sel_categorias = st.sidebar.multiselect("Categoría de Producto", categorias,
                                         placeholder="Todos", key="dashboard_categories",
                                         help=help_ui.tooltip("categoria_producto"))

# tipo procedimiento
sel_tipos = st.sidebar.multiselect("Tipo de Procedimiento", tipos,
                                    placeholder="Todos", key="dashboard_types",
                                    help=help_ui.tooltip("tipo_procedimiento"))
st.session_state.setdefault("dashboard_include_unknown", True)
include_unknown = st.sidebar.checkbox(
    "Incluir registros sin fecha o dimensión", key="dashboard_include_unknown",
    help="SICOP: incluye registros sin fecha de adjudicación, tipo o categoría. "
    "Al desmarcar, se excluyen esos registros de las vistas filtradas.",
)
st.sidebar.caption("Años, tipos o categorías vacíos equivalen a todos los disponibles.")
st.sidebar.button("Restablecer filtros de esta institución", on_click=_reset_shared_filters)

# ── SAVE/LOAD VIEWS ──
st.sidebar.markdown("---")

from export_reporting import load_saved_views, save_view, delete_view

# ── PROCEDURE LOOKUP/DRILL-THROUGH ──
with st.sidebar.expander("🔍 Investigar Procedimiento", expanded=False):
    proc_lookup = st.text_input(
        "Número de procedimiento:",
        placeholder="e.g., 3014042053-001",
        key="proc_lookup_input"
    )
    st.caption("Busca cualquier número de procedimiento adjudicado para ver detalles completos de la transacción.")

saved_views_error = None
try:
    saved_views = load_saved_views()
except ValueError as exc:
    saved_views, saved_views_error = {}, str(exc)

with st.sidebar.expander("💾 Guardar/Cargar Vistas", expanded=False):
    st.caption("Vistas compartidas en esta instalación, no preferencias privadas. "
               "La persistencia depende del almacenamiento del servidor.")
    if saved_views_error:
        st.error(saved_views_error)
    view_action = st.radio(
        "¿Qué quieres hacer?",
        ["Guardar vista actual", "Cargar vista guardada"],
        horizontal=True,
        label_visibility="collapsed"
    )
    
    if view_action == "Guardar vista actual":
        view_name = st.text_input(
            "Nombre para esta vista:",
            placeholder="e.g., 'Análisis Q2 2026'",
            key="save_view_name"
        )
        view_desc = st.text_area(
            "Descripción (opcional):",
            placeholder="Qué contiene esta vista...",
            height=60,
            key="save_view_desc"
        )
        overwrite = st.checkbox("Confirmar reemplazo de la vista existente",
                                key=f"confirm_overwrite_view_{view_name}") if view_name in saved_views else False
        if st.button("💾 Guardar Vista", use_container_width=True,
                     disabled=bool(saved_views_error) or (view_name in saved_views and not overwrite)):
            if view_name:
                filters = {
                    "institution": sel_inst,
                    "years": sel_years,
                    "categories": sel_categorias,
                    "procedure_types": sel_tipos,
                    "include_unknown": include_unknown,
                }
                if save_view(view_name, filters, view_desc, overwrite=overwrite):
                    st.success(f"✅ Vista '{view_name}' guardada")
                else:
                    st.error("❌ Error al guardar")
            else:
                st.warning("⚠️ Ingresa un nombre para la vista")
    
    else:  # Load view
        if saved_views:
            view_list = list(saved_views.keys())
            view_to_load = st.selectbox("Selecciona vista:", view_list)
            view_data = saved_views[view_to_load]
            view_valid = True
            try:
                saved_filter_state(view_data["filters"], INSTITUTIONS)
            except ValueError as exc:
                view_valid = False
                st.error(str(exc))
            if view_valid:
                st.info(
                f"📅 Creada: {str(view_data.get('created', 'N/A'))[:10]}\n\n"
                f"**Filtros almacenados:**\n"
                f"- Institución: {view_data['filters']['institution']}\n"
                f"- Años: {', '.join(map(str, view_data['filters'].get('years', []))) or 'Todos'}"
                )
            st.caption(str(view_data.get("description", "")))
            
            col_load1, col_load2 = st.columns(2)
            with col_load1:
                st.button(
                    "Aplicar vista", key="apply_saved_view", on_click=_queue_saved_filters,
                    args=(view_data["filters"],), use_container_width=True, disabled=not view_valid,
                )
            with col_load2:
                confirm_delete = st.checkbox("Confirmar eliminación", key=f"confirm_delete_view_{view_to_load}")
                if st.button("🗑️ Eliminar Vista", use_container_width=True, key="delete_view_btn",
                             disabled=not confirm_delete):
                    if delete_view(view_to_load):
                        st.success(f"✅ Vista eliminada")
                        st.rerun()
                    else:
                        st.error("No fue posible eliminar la vista. Reintenta o contacta al equipo de datos.")
        else:
            if not saved_views_error:
                st.info("📌 Sin vistas guardadas. Guarda tus filtros favoritos para reutilizarlos.")

st.sidebar.markdown("---")
st.sidebar.markdown("**🧭 Cómo navegar**")
st.sidebar.caption(
    "1) Elija **Analizar presupuesto**, **Revisar contrataciones**, "
    "**Investigar proveedores** o **Explorar anomalías** al inicio del panel.\n"
    "2) Defina la institución y los años; los filtros SICOP solo afectan contrataciones.\n"
    "3) Use **Otras vistas** para resumen ejecutivo, duración, contexto legal, etapas "
    "y glosario. Los filtros se conservan entre módulos."
)

# ── GUIDANCE PANEL ──
st.sidebar.markdown("---")

from interpretation_guidance import (
    get_random_tip,
    search_glossary,
    get_guidance_text,
    build_glossary_dataframe,
    INTERPRETATION_GUIDES,
    GLOSSARY_EXTENDED,
)

with st.sidebar.expander("❓ Guía de Lectura (Ayuda)", expanded=False):
    
    # Show random tip at top
    tip = get_random_tip()
    st.info(f"**{tip['title']}**\n\n{tip['content']}")
    
    st.markdown("---")
    
    # Tabs within expander: Guides, Glossary, Escalation
    guide_tab1, guide_tab2, guide_tab3 = st.tabs(["📚 Guías", "📖 Glosario", "🚨 Escalación"])
    
    with guide_tab1:
        st.markdown("### Entendiendo el Dashboard")
        
        guide_option = st.selectbox(
            "Selecciona un tema:",
            list(INTERPRETATION_GUIDES.keys()),
            key="guide_select"
        )
        
        if guide_option == "¿Qué tipo de información hay aquí?":
            st.markdown(INTERPRETATION_GUIDES[guide_option]["content"])
        
        elif guide_option == "¿Cómo interpretar cada sección?":
            sections = INTERPRETATION_GUIDES[guide_option]["sections"]
            section_option = st.selectbox(
                "Selecciona una sección:",
                list(sections.keys()),
                key="section_select"
            )
            if section_option:
                st.markdown(f"### {sections[section_option]['icon']} {section_option}")
                st.markdown(sections[section_option]["guidance"])
        
        elif guide_option == "¿Cuándo escalar a autoridades?":
            st.markdown(INTERPRETATION_GUIDES[guide_option]["content"])
    
    with guide_tab2:
        st.markdown("### Glosario Interactivo")
        st.caption("Busca términos específicos o explora por categoría.")
        
        search_term = st.text_input(
            "🔍 Buscar término...",
            placeholder="e.g., 'anomalía', 'concentración'",
            key="glossary_search"
        )
        
        if search_term:
            # Search mode
            results = search_glossary(search_term)
            
            if results:
                st.success(f"✅ Encontrados {len(results)} término(s)")
                for entry in results:
                    with st.expander(f"{entry['icon']} **{entry['term']}**"):
                        st.write(f"**Definición:** {entry['definition']}")
                        st.caption(f"📍 Sección: {entry['section']}")
            else:
                st.warning(f"❌ No se encontraron términos con '{search_term}'")
        
        else:
            # Browse mode
            st.write("**Navegar por categoría:**")
            
            sections = sorted(set(entry["section"] for entry in GLOSSARY_EXTENDED))
            for section in sections:
                with st.expander(f"📂 {section}"):
                    section_terms = [e for e in GLOSSARY_EXTENDED if e["section"] == section]
                    for entry in section_terms:
                        with st.expander(f"{entry['icon']} {entry['term']}", expanded=False):
                            st.write(entry["definition"])
    
    with guide_tab3:
        st.markdown("### ¿Cuándo Escalar?")
        st.markdown("""
**TL;DR:**
- 🔴 **Investigación immediata:** Múltiples indicadores + sin documentación
- 🟡 **Revisar internamente:** Indicadores moderados aislados
- 🟢 **Monitoreo routine:** Variación normal + contexto documentado
        """)
        
        escalation_text = get_guidance_text("¿Cuándo escalar a autoridades?")
        st.markdown(escalation_text)

# ── apply filters ──
def _apply_filters(base_df):
    return provider_history.filter_rows(
        base_df, years=sel_years, types=sel_tipos, categories=sel_categorias,
        include_unknown=include_unknown,
    )

df_all = _apply_filters(enriched_all)           # All firm adjudications
df = df_all.copy()                              # Adjudicaciones analysis
df_complete = _apply_filters(enriched_complete) # Contract and purchase order present
df_in_process = _apply_filters(enriched_in_process)  # In-process (for Open Adjudicaciones tab)
df_in_process = df_in_process[df_in_process["etapa"] != "Completo"].copy()

# filter op_con to match filtered procedures (all visualizations use this)
filtered_procs = set(df["número de procedimiento"].dropna().unique())
op_filtered = op_con[op_con["número procedimiento"].isin(filtered_procs)]

# add category to op_filtered via procedure mapping
proc_cat = df.drop_duplicates("número de procedimiento")[["número de procedimiento", "categoría"]]
op_filtered = op_filtered.merge(
    proc_cat, left_on="número procedimiento",
    right_on="número de procedimiento", how="left",
).drop(columns=["número de procedimiento"], errors="ignore")

# Build the provider view from SICOP final-award supplier subtotals. Older files
# retain the procedure-total fallback only for single-supplier awards.
awarded_filtered = tables["adjudicatarios"].copy()
_provider_gap = (0, 0)
if not awarded_filtered.empty:
    awarded_filtered = awarded_filtered[
        awarded_filtered["número de procedimiento"].isin(filtered_procs)
    ].copy()
    proc_provider_context = df.drop_duplicates("número de procedimiento")[[
        "número de procedimiento", "categoría", "monto_total_crc"
    ]]
    awarded_filtered = awarded_filtered.merge(
        proc_provider_context, on="número de procedimiento", how="left"
    )
    provider_counts = awarded_filtered.groupby("número de procedimiento")[
        "nombre proveedor"
    ].transform("size")
    extracted_amounts = pd.to_numeric(
        awarded_filtered.get(
            "monto adjudicado crc",
            pd.Series(pd.NA, index=awarded_filtered.index, dtype="Float64"),
        ),
        errors="coerce",
    )
    extracted_total = extracted_amounts.fillna(0).groupby(
        awarded_filtered["número de procedimiento"]
    ).transform("sum")
    reconciliation_tolerance = np.maximum(
        1.0, awarded_filtered["monto_total_crc"].abs() * 1e-6
    )
    procedure_reconciled = (
        extracted_amounts.notna().groupby(
            awarded_filtered["número de procedimiento"]
        ).transform("all")
        & extracted_total.sub(awarded_filtered["monto_total_crc"]).abs().le(
            reconciliation_tolerance
        )
    )
    extracted_amounts = extracted_amounts.where(procedure_reconciled)
    _provider_gap = (
        int(awarded_filtered.loc[~procedure_reconciled, "número de procedimiento"].nunique()),
        int(awarded_filtered["número de procedimiento"].nunique()),
    )
    single_supplier_fallback = awarded_filtered["monto_total_crc"].where(
        (provider_counts == 1) & awarded_filtered["cédula proveedor"].notna()
        & ~procedure_reconciled
    )
    awarded_filtered["monto_crc"] = extracted_amounts.combine_first(
        single_supplier_fallback
    )
    awarded_filtered["número procedimiento"] = awarded_filtered["número de procedimiento"]
    awarded_filtered = provider_profile.attach(awarded_filtered, provider_registry)

provider_filtered = (
    awarded_filtered if not awarded_filtered.empty
    else provider_profile.attach(op_filtered, provider_registry)
)
provider_filtered = provider_filtered.copy()
provider_filtered["nombre proveedor publicado"] = provider_filtered["nombre proveedor"]
_provider_names = provider_filtered.dropna(subset=["cédula proveedor"]).groupby(
    "cédula proveedor"
)["nombre proveedor"].first()
if "nombre proveedor" in provider_registry:
    _provider_names = provider_registry["nombre proveedor"].combine_first(_provider_names)
provider_filtered["nombre proveedor"] = provider_filtered["cédula proveedor"].map(
    _provider_names
).combine_first(provider_filtered["nombre proveedor"])

# ── helpers ───────────────────────────────────────────────────────────────────

def date_to_spanish(dt):
    """Convert datetime to Spanish format with Spanish month names"""
    months_es = {
        "January": "Enero", "February": "Febrero", "March": "Marzo",
        "April": "Abril", "May": "Mayo", "June": "Junio",
        "July": "Julio", "August": "Agosto", "September": "Setiembre",
        "October": "Octubre", "November": "Noviembre", "December": "Diciembre"
    }
    if pd.isna(dt):
        return "—"
    english_str = dt.strftime("%d de %B de %Y, %H:%M")
    for en, es in months_es.items():
        english_str = english_str.replace(en, es)
    return english_str


def timestamp_to_costa_rica(timestamp):
    """Convert a Unix timestamp to Costa Rica Standard Time."""
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).astimezone(
        COSTA_RICA_TIMEZONE
    )


def render_section_intro(
    icon,
    title,
    description,
    reference_icon=None,
    reference_label=None,
    reference_text=None,
):
    """Render a compact, consistent introduction for analytical sections."""
    reference_html = ""
    modifier = " observador-section-intro--simple"
    if reference_icon and reference_label and reference_text:
        modifier = ""
        reference_html = (
            '<div class="observador-section-reference" role="note">'
            f'<span aria-hidden="true">{escape(reference_icon)}</span>'
            "<span>"
            f"<strong>{escape(reference_label)}:</strong> "
            f"{escape(reference_text)}"
            "</span>"
            "</div>"
        )

    st.markdown(
        (
            f'<div class="observador-section-intro{modifier}">'
            '<div class="observador-section-title">'
            f'<span aria-hidden="true">{escape(icon)}</span>'
            f"<span>{escape(title)}</span>"
            "</div>"
            '<div class="observador-section-description">'
            f"{escape(description)}"
            "</div>"
            f"{reference_html}"
            "</div>"
        ),
        unsafe_allow_html=True,
    )

def monto_col(use_anual: bool) -> str:
    """Return the column name to use for amounts."""
    return "monto_anualizado" if use_anual else "monto_total_crc"

def monto_label(use_anual: bool) -> str:
    """Return the display label for amounts."""
    return "Monto Anualizado (₡)" if use_anual else "Monto (₡)"

# ── common data prep (shared across tabs) ─────────────────────────────────────

# Global counts (all adjudicaciones)
proc_dedup_all = df_all.drop_duplicates(subset="número de procedimiento")
n_procs_all = len(proc_dedup_all)
n_desierto = (proc_dedup_all.get("desierto", pd.Series("", index=proc_dedup_all.index)).astype(str).str.strip().str.upper() == "S").sum()

# All firm adjudications for the Adjudicaciones subtab
proc_dedup = df.drop_duplicates(subset="número de procedimiento")
n_procs    = len(proc_dedup)
n_complete = df_complete["número de procedimiento"].nunique()
total_monto = proc_dedup["monto_total_crc"].sum(min_count=1)
with_monto  = (proc_dedup["monto_total_crc"] > 0).sum()
avg_monto   = proc_dedup.loc[proc_dedup["monto_total_crc"] > 0, "monto_total_crc"].mean() if with_monto else 0
n_prov = (proc_dedup["cedulas_prov"].dropna()
          .str.split(r"\s*\|\s*").explode().replace("", pd.NA).nunique())
proc_summary = proc_dedup.copy()

# In-process counts
proc_in_process = df_in_process.drop_duplicates(subset="número de procedimiento")
n_in_process = len(proc_in_process)

prov_rank = (
    provider_filtered
    .groupby(["cédula proveedor", "nombre proveedor", "tipo proveedor",
              "tamaño proveedor", "provincia"], dropna=False)
    .agg(monto_total=("monto_crc", sum_available), ordenes=("monto_crc", "count"))
    .reset_index()
    .sort_values("monto_total", ascending=False)
)
prov_rank = prov_rank[prov_rank["monto_total"] > 0]
prov_rank["nombre proveedor"] = prov_rank["nombre proveedor"].fillna(
    prov_rank["cédula proveedor"]
)

# ── executive summary metrics ────────────────────────────────────────────────
summary_with_amounts = proc_summary[proc_summary["monto_total_crc"].fillna(0) > 0].copy()
summary_anomaly_count = 0
summary_anomaly_pct = 0.0
summary_anomalies_available = len(summary_with_amounts) >= 10
if summary_anomalies_available:
    summary_mean = summary_with_amounts["monto_total_crc"].mean()
    summary_std = summary_with_amounts["monto_total_crc"].std()
    summary_threshold_high = summary_mean + 2 * summary_std

    summary_type_stats = (
        summary_with_amounts.groupby("tipo procedimiento")["monto_total_crc"]
        .agg(["mean", "std"]).reset_index()
    )
    summary_type_stats.columns = ["tipo procedimiento", "type_mean", "type_std"]
    summary_with_amounts = summary_with_amounts.merge(
        summary_type_stats, on="tipo procedimiento", how="left"
    )
    summary_with_amounts["type_std"] = summary_with_amounts["type_std"].fillna(0)

    summary_is_anomaly = (
        (summary_with_amounts["monto_total_crc"] > summary_threshold_high)
        | (
            (summary_with_amounts["type_std"] > 0)
            & (summary_with_amounts["monto_total_crc"] > summary_with_amounts["type_mean"] + 2 * summary_with_amounts["type_std"])
        )
        | (
            (summary_with_amounts["type_std"] > 0)
            & (summary_with_amounts["monto_total_crc"] < summary_with_amounts["type_mean"] - 1.5 * summary_with_amounts["type_std"])
            & (summary_with_amounts["monto_total_crc"] > 0)
        )
    )
    summary_anomaly_count = int(summary_is_anomaly.sum())
    summary_anomaly_pct = (summary_anomaly_count / len(summary_with_amounts) * 100) if len(summary_with_amounts) else 0.0

summary_top10_share = 0.0
if len(prov_rank) > 0 and prov_rank["monto_total"].sum(min_count=1) > 0:
    summary_top10_share = float(prov_rank.head(10)["monto_total"].sum(min_count=1) / prov_rank["monto_total"].sum(min_count=1) * 100)
concentration_available = not prov_rank.empty and prov_rank["monto_total"].sum(min_count=1) > 0

summary_stage_counts = proc_in_process["etapa"].value_counts()
summary_contrato_sin_op = int(summary_stage_counts.get("Contrato sin Orden de Pedido", 0))

summary_sin_adjudicar = 0
summary_receiving_offers = 0
summary_deserted = 0
summary_other_status = 0
summary_unavailable = 0
summary_status_counts = pd.Series(dtype="int64")
if "número procedimiento" in tables["detalle_pliego"].columns:
    summary_adj_procs = set(enriched_all["número de procedimiento"].dropna().unique())
    summary_unawarded = (
        tables["detalle_pliego"].loc[
            ~tables["detalle_pliego"]["número procedimiento"].isin(summary_adj_procs)
            & valid_procedure_numbers(tables["detalle_pliego"]["número procedimiento"])
        ]
        .drop_duplicates(subset="número procedimiento")
        .copy()
    )
    contest_status = tables["estados_concurso"]
    if not contest_status.empty:
        status_lookup = (
            contest_status[["número procedimiento", "estado concurso"]]
            .dropna(subset=["número procedimiento"])
            .drop_duplicates(subset="número procedimiento", keep="last")
        )
        summary_unawarded = summary_unawarded.merge(
            status_lookup,
            on="número procedimiento",
            how="left",
        )
    else:
        summary_unawarded["estado concurso"] = pd.NA
    summary_unawarded["estado_sin_adjudicar"] = classify_unawarded_status(
        summary_unawarded["fecha cierre recepción"],
        summary_unawarded["estado concurso"],
    )
    summary_sin_adjudicar = len(summary_unawarded)
    summary_status_counts = summary_unawarded["estado_sin_adjudicar"].value_counts()
    summary_receiving_offers = int(
        summary_unawarded["estado_sin_adjudicar"]
        .str.lower()
        .str.contains("recepci", na=False)
        .sum()
    )
    summary_deserted = int(
        summary_unawarded["estado_sin_adjudicar"]
        .str.lower()
        .str.contains("desiert", na=False)
        .sum()
    )
    summary_unavailable = int(
        summary_unawarded["estado_sin_adjudicar"].eq(STATUS_UNAVAILABLE).sum()
    )
    summary_other_status = (
        summary_sin_adjudicar - summary_receiving_offers - summary_deserted
        - summary_unavailable
    )

summary_open_total = summary_receiving_offers
summary_closed_total = n_procs_all
summary_universe_total = n_procs_all + summary_sin_adjudicar
summary_backlog_pct = (
    (summary_open_total / summary_universe_total) * 100
    if summary_universe_total > 0 else 0.0
)
# Record counts behind the summary figures, reused by the drill-through banner.
_duration_review = duration_review.reviewed(proc_summary)
_duration_counts = duration_review.counts(_duration_review)
_drill_counts = {
    drilldown.AWARDS: n_procs_all,
    drilldown.ANOMALIES: summary_anomaly_count if summary_anomalies_available else 0,
    drilldown.NO_ORDER: summary_contrato_sin_op,
    drilldown.DURATION: _duration_counts["atipicos"],
    "stage": {str(status): int(total) for status, total in summary_status_counts.items()},
}
_receiving_statuses = [
    str(status) for status in summary_status_counts.index if "recepci" in str(status).lower()
]


def _exec_risk(value: float, warn: float, critical: float):
    """Return risk label and colors for executive threshold cards."""
    if value >= critical:
        return "ALTO", "#D7263D", "#FDEBEC"
    if value >= warn:
        return "MEDIO", "#B7791F", "#FFF6E5"
    return "BAJO", "#1B7F3A", "#EAF7EE"


@st.cache_data(ttl=3600)
def _load_legal_data(institution_id, data_version=()):
    return load_legal_sources(DATA_DIR, NEXUS_CASES_FILENAME, institution_id)


laws_df, all_cases_df, audit_df, legal_source_error = _load_legal_data(
    cedula,
    data_files_version("nexus_cases.csv")
    + data_files_version("sinalevi_sample.csv")
    + data_files_version("contraloria_informes.csv"),
)
summary_legal_total = (
    len(laws_df) + len(all_cases_df[all_cases_df["cedula_institucion"].eq(str(cedula))])
    + len(audit_df) if legal_source_error is None else None
)
if legal_source_error:
    st.error(legal_source_error)
    if st.button("Reintentar fuentes legales", key="retry_legal_sources"):
        _load_legal_data.clear()
        st.rerun()


def render_timing_overview(proc_summary, assistant_catalog: Catalog | None = None):
    st.markdown(
        """
        <div class="observador-subsection-heading">
            <strong>⏱️ Análisis de Plazos (en días)</strong>
            <span>Duración del proceso, plazo publicación–cierre y vigencia contractual</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    plazo_df = proc_summary.copy()
    has_proceso = plazo_df["plazo_proceso_dias"].notna() & (plazo_df["plazo_proceso_dias"] > 0)
    has_ventana = plazo_df["ventana_ofertas_dias"].notna() & (plazo_df["ventana_ofertas_dias"] > 0)
    has_vigencia = plazo_df["vigencia_dias"].notna() & (plazo_df["vigencia_dias"] > 0)

    timing_metrics = (
        ("plazo_proceso", "Plazo promedio del proceso", "plazo_proceso_dias", has_proceso,
         ("plazo promedio del proceso", "process duration")),
        ("ventana_ofertas", "Plazo promedio publicación–cierre", "ventana_ofertas_dias", has_ventana,
         ("ventana promedio de ofertas", "offer window")),
        ("vigencia_contrato", "Vigencia promedio del contrato", "vigencia_dias", has_vigencia,
         ("vigencia promedio del contrato", "contract duration")),
    )
    timing_values = {
        key: plazo_df.loc[mask, column].mean() if mask.sum() else None
        for key, _, column, mask, _ in timing_metrics
    }
    if assistant_catalog is not None:
        for key, label, column, _, aliases in timing_metrics:
            assistant_catalog.metric(
                key, label, timing_values[key], "dias", aliases,
                "SICOP / Analisis de Plazos",
                "Institucion y filtros principales; solo plazos positivos disponibles",
                f"Media de {column} positivo; sin imputar plazos faltantes.",
            )

    pk1, pk2, pk3 = st.columns(3)
    pk1.metric(
        "Plazo promedio del proceso",
        f"{timing_values['plazo_proceso']:.0f} días"
        if has_proceso.sum() else "—",
    )
    pk2.metric(
        "Plazo promedio publicación–cierre",
        f"{timing_values['ventana_ofertas']:.0f} días"
        if has_ventana.sum() else "—",
    )
    pk3.metric(
        "Vigencia promedio del contrato",
        f"{timing_values['vigencia_contrato']:.0f} días"
        if has_vigencia.sum() else "—",
    )

    col_p1, col_p2, col_p3 = st.columns(3)
    with col_p1:
        data_proc = plazo_df.loc[has_proceso, "plazo_proceso_dias"]
        if len(data_proc) > 0:
            fig_pp = px.histogram(
                data_proc,
                nbins=40,
                title="Duración del Proceso (días)",
                labels={"value": "Días", "count": "Procedimientos"},
                color_discrete_sequence=["#3498db"],
            )
            fig_pp.update_layout(showlegend=False, height=350)
            st.plotly_chart(fig_pp, use_container_width=True)
        else:
            st.info("Sin datos de plazo del proceso.")

    with col_p2:
        data_vent = plazo_df.loc[has_ventana, "ventana_ofertas_dias"]
        if len(data_vent) > 0:
            fig_pv = px.histogram(
                data_vent,
                nbins=40,
                title="Plazo publicación–cierre (días)",
                labels={"value": "Días", "count": "Procedimientos"},
                color_discrete_sequence=["#2ecc71"],
            )
            fig_pv.update_layout(showlegend=False, height=350)
            st.plotly_chart(fig_pv, use_container_width=True)
        else:
            st.info("Sin datos del plazo publicación–cierre.")

    with col_p3:
        data_vig = plazo_df.loc[has_vigencia, "vigencia_dias"]
        if len(data_vig) > 0:
            fig_pvg = px.histogram(
                data_vig,
                nbins=40,
                title="Vigencia del Contrato (días)",
                labels={"value": "Días", "count": "Procedimientos"},
                color_discrete_sequence=["#e67e22"],
            )
            fig_pvg.update_layout(showlegend=False, height=350)
            st.plotly_chart(fig_pvg, use_container_width=True)
        else:
            st.info("Sin datos de vigencia contractual.")

    plazo_scatter = plazo_df[has_proceso & (plazo_df["monto_total_crc"] > 0)].copy()
    if len(plazo_scatter) >= 5:
        fig_ps = px.scatter(
            plazo_scatter,
            x="plazo_proceso_dias",
            y="monto_total_crc",
            color="tipo procedimiento",
            hover_data=["número de procedimiento", "descripción"],
            title="Plazo del Proceso vs Monto Adjudicado",
            labels={
                "plazo_proceso_dias": "Plazo del Proceso (días)",
                "monto_total_crc": "Monto (₡)",
            },
        )
        fig_ps.update_layout(height=450)
        st.plotly_chart(fig_ps, use_container_width=True)

    plazo_tipo = plazo_df[has_proceso].copy()
    if len(plazo_tipo) >= 5:
        fig_pb = px.box(
            plazo_tipo,
            x="tipo procedimiento",
            y="plazo_proceso_dias",
            title="Plazo del Proceso por Tipo de Procedimiento",
            labels={"tipo procedimiento": "", "plazo_proceso_dias": "Días"},
            color="tipo procedimiento",
        )
        fig_pb.update_layout(height=400, showlegend=False, xaxis_tickangle=-30)
        st.plotly_chart(fig_pb, use_container_width=True)


def render_accelerated_cycles(proc_summary):
    st.subheader("⚡ Ciclo Acelerado vs. Tipo de Procedimiento")
    st.caption(
        "Procedimientos cuyo plazo fue inferior al promedio de su misma "
        "categoría y tipo de procedimiento"
    )

    with st.expander("❓ ¿Qué significa ciclo acelerado?"):
        st.markdown("""
        **Velocidad baja (< promedio) NO indica incumplimiento.**

        Razones legítimas para ciclo rápido:
        - **Licitación de Emergencia:** Autorizada por ley (desastres, urgencia pública)
        - **Procedimiento por Excepción:** Justificado (sole-source, acuerdo internacional)
        - **Procedimiento Simplificado:** Monto bajo permite trámite ágil
        - **Eficiencia operativa:** Procesamiento correcto sin demoras

        ⚠️ Solo investiga si:
        - Monto alto + ciclo muy corto (<5 días) + sin justificación documentada
        - Patrón repetido con mismo proveedor + cambios en reglas de evaluación
        """)

    rapidas_df = proc_summary[
        proc_summary["plazo_proceso_dias"].notna()
        & (proc_summary["plazo_proceso_dias"] > 0)
        & (proc_summary["monto_total_crc"] > 0)
    ].copy()
    rapidas_df["_cat_grp"] = rapidas_df["categoría"].fillna("Sin categoría")
    rapidas_df["_tipo_grp"] = rapidas_df["tipo procedimiento"].fillna("Sin tipo")

    if len(rapidas_df) < 5:
        st.info("Datos insuficientes de plazos para este análisis.")
        return

    tipo_avg = (
        rapidas_df.groupby(["_cat_grp", "_tipo_grp"])["plazo_proceso_dias"]
        .agg(promedio="mean", mediana="median", n="count")
        .reset_index()
    )
    rapidas_df = rapidas_df.merge(
        tipo_avg[["_cat_grp", "_tipo_grp", "promedio"]],
        on=["_cat_grp", "_tipo_grp"],
        how="left",
    )
    rapidas_df["días_bajo_promedio"] = (
        rapidas_df["promedio"] - rapidas_df["plazo_proceso_dias"]
    )
    rapidas_df["pct_bajo_promedio"] = (
        (rapidas_df["días_bajo_promedio"] / rapidas_df["promedio"]) * 100
    ).round(1)
    rapidas = rapidas_df[rapidas_df["días_bajo_promedio"] > 0].sort_values(
        "pct_bajo_promedio", ascending=False
    )

    rk1, rk2, rk3 = st.columns(3)
    rk1.metric("Más rápidas que promedio", f"{len(rapidas):,} de {len(rapidas_df):,}")
    rk2.metric("% más rápidas", f"{len(rapidas) / len(rapidas_df) * 100:.1f}%")
    rk3.metric(
        "Ahorro promedio de días",
        f"{rapidas['días_bajo_promedio'].mean():.0f} días" if len(rapidas) else "—",
    )

    st.markdown("##### Promedio de plazo por categoría y tipo de procedimiento")
    avg_disp = tipo_avg.copy()
    avg_disp.columns = [
        "Categoría", "Tipo Procedimiento", "Promedio (días)",
        "Mediana (días)", "Procedimientos",
    ]
    avg_disp["Promedio (días)"] = avg_disp["Promedio (días)"].round(1)
    avg_disp["Mediana (días)"] = avg_disp["Mediana (días)"].round(1)
    render_dataframe(avg_disp, hide_index=True, use_container_width=True)

    if len(rapidas) == 0:
        return

    st.markdown("##### Ranking de adjudicaciones más rápidas")
    anual_rapidas = st.toggle(
        "Mostrar montos anualizados", value=False, key="anual_rapidas"
    )
    amount_column = monto_col(anual_rapidas)
    amount_label = monto_label(anual_rapidas)
    rapidas_disp = rapidas[[
        "número de procedimiento", "descripción", "categoría", "tipo procedimiento",
        "plazo_proceso_dias", "promedio", "días_bajo_promedio",
        "pct_bajo_promedio", amount_column, "proveedores",
    ]].head(50).copy()
    rapidas_disp.columns = [
        "Procedimiento", "Descripción", "Categoría", "Tipo", "Plazo (días)",
        "Promedio Cat+Tipo (días)", "Días Bajo Promedio", "% Más Rápido",
        amount_label, "Proveedor(es)",
    ]
    rapidas_disp["Promedio Cat+Tipo (días)"] = rapidas_disp[
        "Promedio Cat+Tipo (días)"
    ].round(1)
    rapidas_disp[amount_label] = rapidas_disp[amount_label].apply(fmt_crc)
    rapidas_disp.index = range(1, len(rapidas_disp) + 1)
    render_dataframe(rapidas_disp, width="stretch", height=600)

    csv_rapidas = rapidas_disp.to_csv(index=False).encode("utf-8")
    st.download_button(
        "📥 Descargar ranking rápidas (CSV)",
        csv_rapidas,
        "adjudicaciones_rapidas_ranking.csv",
        "text/csv",
    )

    fig_rapidas = px.scatter(
        rapidas.head(100),
        x="plazo_proceso_dias",
        y=amount_column,
        color="tipo procedimiento",
        size="pct_bajo_promedio",
        hover_data=[
            "número de procedimiento", "descripción",
            "días_bajo_promedio", "proveedores",
        ],
        title="Plazo vs Monto — Más Rápidas que el Promedio de su Categoría+Tipo",
        labels={
            "plazo_proceso_dias": "Plazo (días)",
            amount_column: amount_label,
            "tipo procedimiento": "Tipo",
            "pct_bajo_promedio": "% Más Rápido",
        },
    )
    fig_rapidas.update_layout(height=500)
    st.plotly_chart(fig_rapidas, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# TABS
# ══════════════════════════════════════════════════════════════════════════════

_quick_guide_path = (Path(__file__).resolve().parent / "observador_quick_start_guide.html").resolve()
_title_col, _guide_col = st.columns([6, 1.35], vertical_alignment="center")

if "show_quick_guide_fallback" not in st.session_state:
    st.session_state.show_quick_guide_fallback = False

with _title_col:
    st.markdown(
        f"""
        <div class="observador-header">
            <div class="observador-eyebrow">Transparencia y fiscalización democrática</div>
            <h1>Observatorio de Gasto Público</h1>
            <p>{escape(inst_label)} · Panel integrado de contratación SICOP y presupuesto CGR</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with _guide_col:
    if _quick_guide_path.exists():
        if st.button("Guía Rápida", use_container_width=True, type="primary"):
            if hasattr(st, "dialog"):
                st.session_state.show_quick_guide_fallback = False
                st.session_state.open_quick_guide_dialog = True
            else:
                st.session_state.show_quick_guide_fallback = True
    else:
        st.button("Guía Rápida", disabled=True, use_container_width=True, help="No se encontró el archivo de la guía rápida.")
    _assistant_launcher = st.container()

if _quick_guide_path.exists():
    _quick_guide_html = _quick_guide_path.read_text(encoding="utf-8")

    if hasattr(st, "dialog"):
        @st.dialog("Guía Rápida", width="large")
        def _show_quick_guide_dialog():
            with st.container(key="quick_guide_content"):
                components.html(_quick_guide_html, height=640, scrolling=True)

        if st.session_state.get("open_quick_guide_dialog", False):
            st.session_state.open_quick_guide_dialog = False
            _show_quick_guide_dialog()
    elif st.session_state.show_quick_guide_fallback:
        st.info("Tu versión de Streamlit no soporta modal; se muestra la guía embebida.")
        _close_col, _spacer_col = st.columns([1.3, 8])
        with _close_col:
            if st.button("Cerrar guía", use_container_width=True, type="secondary"):
                st.session_state.show_quick_guide_fallback = False
                st.rerun()
        with _spacer_col:
            st.caption("Visualizando Guía Rápida embebida")
        with st.container(key="quick_guide_content"):
            components.html(_quick_guide_html, height=640, scrolling=True)
        st.markdown("---")

_analysis_bar_container = st.container(key="obs_analysis_context")
st.html(analytical_context.STYLES)

_main_pages = [
    "📌 Resumen Ejecutivo", "🏦 CGR Presupuesto", "💰 Gasto", "📊 Marco Legal y Contexto",
    "⏱️ Duración de Procesos", "📢 Adjudicaciones abiertas por etapa",
    "⚖️ Correlaciones Legales", "📖 Glosario",
]


def _go_to_view(page, spending_view=None):
    st.session_state["dashboard_active_page"] = page
    if spending_view:
        st.session_state["dashboard_gasto_page"] = spending_view


def _navigate_dashboard():
    page = st.session_state["dashboard_page_shortcut"]
    if page is not None:
        _go_to_view(page)


def _render_main_navigation():
    page = st.session_state.get("dashboard_active_page", _main_pages[0])
    spending_view = st.session_state.get("dashboard_gasto_page")
    active_key = active_destination(page, spending_view)
    with st.container(key="obs_main_nav"):
        st.markdown('<p class="obs-nav-title">¿Qué desea hacer?</p>', unsafe_allow_html=True)
        st.markdown(
            '<div class="obs-nav-status" role="status" aria-live="polite" aria-atomic="true"'
            f' data-active-destination="{escape(active_key or "")}">'
            '<strong>Ubicación actual:</strong> ' + escape(location_text(page, spending_view))
            + "</div>",
            unsafe_allow_html=True,
        )
        for column, item in zip(st.columns(len(PRIMARY_DESTINATIONS)), PRIMARY_DESTINATIONS):
            with column:
                st.button(
                    item.label, key=f"nav_{item.key}", icon=item.icon,
                    type="primary" if item.key == active_key else "secondary",
                    width="stretch", on_click=_go_to_view,
                    args=(item.page, item.spending_view),
                )
                st.markdown(
                    f'<p class="obs-nav-desc" id="nav-desc-{item.key}">{escape(item.description)}</p>',
                    unsafe_allow_html=True,
                )
        st.session_state["dashboard_page_shortcut"] = page if page in SUPPORTING_PAGES else None
        st.selectbox(
            "Otras vistas", SUPPORTING_PAGES, index=None, format_func=plain_label,
            placeholder="Resumen, duración, contexto legal, etapas y glosario",
            key="dashboard_page_shortcut", on_change=_navigate_dashboard,
        )
    st.html(f"<script>{ACCESSIBILITY_SCRIPT}</script>", unsafe_allow_javascript=True)
    accessibility.inject()


_render_main_navigation()

# ── Compact legal disclaimer ──
st.markdown(
    """
    <div class="observador-legal" role="note" aria-label="Aviso legal">
        <span class="observador-legal-icon" aria-hidden="true">⚖️</span>
        <span>
            <strong>AVISO LEGAL:</strong> Este dashboard presenta análisis
            <strong>descriptivos</strong> de datos públicos. No constituye auditoría,
            investigación legal, o conclusión de incumplimiento. Cualquier hallazgo debe
            verificarse con autoridades competentes.
        </span>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Data freshness badge (dates come from data_manifest / the CGR retrieval date) ──
_data_dir_ts = Path(__file__).parent / "data"
_parquet_files_ts = list(_data_dir_ts.glob(f"{cedula}_*.parquet"))
_prov_infos = load_provenance_infos(
    cedula,
    institution_data_version + data_files_version("*_proveedores.parquet")
    + data_files_version("data_manifest.json") + data_files_version("cgr_budget_execution*.parquet")
    + data_files_version("nexus_cases.csv") + data_files_version("sinalevi_sample.csv")
    + data_files_version("contraloria_informes.csv"),
    tables, enriched_all["fecha_adj"],
    cgr_aggregate[cgr_aggregate["institution_id"].eq(cedula)] if cgr_years else None,
    laws_df if legal_source_error is None else None,
    all_cases_df[all_cases_df["cedula_institucion"].eq(str(cedula))] if legal_source_error is None else None,
    audit_df if legal_source_error is None else None,
    len(provider_registry),
)
_prov_provider_ids = provider_filtered.drop_duplicates("cédula proveedor")
_prov_registry_date = (
    f"{_prov_infos['proveedores'].updated:%d/%m/%Y}" if _prov_infos["proveedores"].updated else None
)
data_provenance.set_context(data_provenance.Context(_prov_infos, [
    finding for finding in (
        data_provenance.amount_discrepancy(proc_summary),
        data_provenance.provider_amount_gap(*_provider_gap),
        data_provenance.registry_gap(
            int((_prov_provider_ids["tipo proveedor"] == provider_profile.UNIDENTIFIED).sum()),
            len(_prov_provider_ids), _prov_registry_date,
        ),
    ) if finding is not None
]))
_sicop_oldest, _sicop_newest = data_provenance.freshness_range(_prov_infos, data_provenance.BADGE_KEYS)
if _sicop_newest is not None:
    _refresh_str_ts = f"{date_to_spanish(_sicop_newest)} CST"
    _sicop_span = (
        f"actualizados el {_sicop_newest:%d/%m/%Y}" if _sicop_oldest.date() == _sicop_newest.date()
        else f"actualizados entre el {_sicop_oldest:%d/%m/%Y} y el {_sicop_newest:%d/%m/%Y}"
    )
    _refresh_html = (
        f'<span class="observador-refresh">↻ Datos SICOP {_sicop_span} '
        "(la fecha varía por conjunto; ver «Fuentes»)</span>"
    )
else:
    _refresh_str_ts = "No disponible"
    _refresh_html = ""

st.markdown(
    f"""
    <div class="observador-statusbar" role="status">
        <span>
            <strong>{n_procs_all:,}</strong> procedimientos adjudicados ·
            <strong>{n_complete:,}</strong> completos (con orden de pedido) ·
            <strong>{summary_open_total:,}</strong> en recepción de ofertas ·
            <strong>{summary_deserted:,}</strong> desiertos ·
            <strong>{summary_other_status:,}</strong> en otros estados oficiales ·
            <strong>{summary_unavailable:,}</strong> sin estado oficial disponible
        </span>
        {_refresh_html}
    </div>
    """,
    unsafe_allow_html=True,
)
help_ui.term_row(["fecha_actualizacion", "fuente", "procedimiento"])

_assistant_catalog = Catalog(
    freshness=(
        f"{_refresh_str_ts} (modificacion local de archivos SICOP, no fecha de la fuente)"
        if _parquet_files_ts else "No disponible"
    )
)
_assistant_scope = (
    "SICOP: institucion, anos, tipos y categorias seleccionados; "
    + ("se conservan registros sin fecha o dimension."
       if include_unknown else "se excluyen registros sin fecha, tipo o categoria.")
)
_filtered_scope_label = (
    f"Institución: {inst_label}. Años SICOP: "
    f"{', '.join(map(str, sorted(sel_years))) or 'todos los disponibles'}. "
    f"Tipos: {', '.join(sel_tipos) or 'todos'}. "
    f"Categorías: {', '.join(sel_categorias) or 'todas'}. "
    + ("Se conservan registros sin fecha o dimensión cuando corresponde."
       if include_unknown else "Se excluyen registros sin fecha, tipo o categoría.")
)
_institution_scope_label = (
    f"Institución: {inst_label}. No aplican los filtros principales de año, "
    "tipo ni categoría."
)
_drill_scope_texts = {"filtered": _filtered_scope_label, "institution": _institution_scope_label}
_main_filters_active = bool(sel_years or sel_tipos or sel_categorias or not include_unknown)
_saved_scope_filters = (
    ("Años guardados", analytical_context.years_text(tuple(sorted(sel_years))) if sel_years else "Todos los disponibles"),
    ("Tipos guardados", ", ".join(sel_tipos) or "Todos"),
    ("Categorías guardadas", ", ".join(sel_categorias) or "Todas"),
    ("Sin fecha/dimensión", "Incluidos" if include_unknown else "Excluidos"),
)
_scope_sicop = analytical_context.Scope(
    inst_label, tuple(sorted(sel_years)) if sel_years else tuple(sorted(sicop_years)),
    data_provenance.freshness_text(_prov_infos, data_provenance.BADGE_KEYS)
    + " (descarga o archivo local; ver Fuentes)", "SICOP",
    (("Tipos", ", ".join(sel_tipos) or "Todos"),
     ("Categorías", ", ".join(sel_categorias) or "Todas"),
     ("Sin fecha/dimensión", "Incluidos" if include_unknown else "Excluidos")),
    "Período por fecha de adjudicación. Los años anteriores no certifican cierre fiscal SICOP.",
)
_scope_institution = replace(
    _scope_sicop, years=None, filters=(),
    note="Histórico institucional: no se aplican los filtros globales de año, tipo ni categoría.",
)
_scope_legal = replace(
    _scope_institution,
    updated=data_provenance.freshness_text(_prov_infos, ("nexus", "cgr_informes", "sinalevi")),
    source="Nexus, CGR y SINALEVI",
    note="Registros legales y catálogo; no se aplica el período de adjudicación SICOP.",
)
_analysis_page = st.session_state.get("dashboard_active_page", nav_pages.PAGE_SUMMARY)
_page_scope = _scope_sicop
_stage_institution = (
    _analysis_page == nav_pages.PAGE_OPEN_STAGES
    and st.session_state.get("dashboard_etapas_page", "📢 Sin Adjudicar") == "📢 Sin Adjudicar"
)
if _analysis_page == nav_pages.PAGE_BUDGET and cgr_years:
    _cgr_selected = cgr_aggregate[cgr_aggregate["institution_id"].eq(cedula)]
    _cgr_years = analytical_context.effective_years(_cgr_selected["fiscal_year"], sel_years)
    _page_scope = analytical_context.cgr_scope(
        _scope_institution, _cgr_selected[_cgr_selected["fiscal_year"].isin(_cgr_years)], _cgr_years,
    )
elif _analysis_page == nav_pages.PAGE_BUDGET:
    _page_scope = replace(_scope_institution, years=(), source="CGR-SIPP", updated="No disponible",
                          note="No hay datos CGR disponibles; la selección se conserva.")
elif _analysis_page in (nav_pages.PAGE_LEGAL_LINKS, nav_pages.PAGE_GLOSSARY):
    _page_scope = _scope_legal
elif _analysis_page == nav_pages.PAGE_LEGAL_CONTEXT:
    _page_scope = replace(_scope_institution, note="Comparaciones municipales y referencias; no se aplican filtros SICOP.")
elif _stage_institution:
    _page_scope = _scope_institution
elif _analysis_page == nav_pages.PAGE_SUMMARY:
    _page_scope = replace(
        _scope_sicop,
        note="Adjudicaciones filtradas; recepción de ofertas y registros legales usan el histórico sin filtro temporal.",
    )
elif _analysis_page == nav_pages.PAGE_DURATION:
    _page_scope = replace(
        _scope_sicop, note="Resumen filtrado; el detalle de ciclos usa el histórico institucional sin filtro temporal.",
    )
analytical_context.activate(_page_scope, bar=True)
with _analysis_bar_container:
    _analysis_bar_content = st.empty()
    _analysis_bar_content.html(analytical_context.bar_html(_page_scope, _saved_scope_filters))
    st.button("Limpiar filtros", key="reset_shared_filters", on_click=_reset_shared_filters,
              help="Limpia años, tipos y categorías globales; conserva institución y filtros locales.")
st.html(f"<script>{analytical_context.RUNTIME}</script>", unsafe_allow_javascript=True)
with st.sidebar.expander("Fuentes, cobertura y alcance"):
    data_provenance.render_sidebar(
        "Barra de estado: adjudicados y completos con filtros SICOP; estados sin "
        "adjudicar a nivel institucional. " + _filtered_scope_label
    )
    st.caption("Este análisis es descriptivo, no una auditoría ni conclusión legal. "
               "Valida cualquier interpretación con los registros y autoridades oficiales.")


tab_exec, tab_cgr, tab_gasto, tab_marco, tab_tiempo, tab_ofertas, tab_legal, tab_glosario = st.tabs(
    _main_pages,
    key="dashboard_active_page", on_change="rerun",
)

# ── PROCEDURE DRILL-THROUGH PANEL ──
def _render_related_procedures(number):
    with analytical_context.using_scope(_scope_sicop):
        related_procedures_view.render_group(
            number, enriched_all, "provider", inst_label, filtered_procs,
            tuple(name for name, key in (
                ("adjudicaciones", "adjudicaciones"),
                ("adjudicatarios", "_source_adjudicatarios"), ("contratos", "contratos"),
            ) if tables.get(key, pd.DataFrame()).attrs.get("retrieval_error")),
        )

    with analytical_context.using_scope(_scope_institution):
        related_procedures_view.render_group(
            number, enriched_all, "category", inst_label,
            failed_sources=tuple(name for name in ("adjudicaciones",)
                                 if tables.get(name, pd.DataFrame()).attrs.get("retrieval_error")),
        )


def _render_procedure_details(proc_lookup):
    st.markdown("---")
    number = proc_lookup.strip()
    try:
        record = procedure_detail.build_record(
            number, tables, enriched_all, inst_label, cedula,
            _scope_sicop.updated, provider_registry, provenance_infos=_prov_infos,
        )
    except (ValueError, KeyError, TypeError) as exc:
        logger.error("Procedure lookup unavailable (%s)", type(exc).__name__)
        record = None

    if record is None:
        st.markdown("## 🔍 Detalles de Procedimiento")
        st.error("No fue posible cargar el procedimiento. Borra la consulta para continuar o contacta al equipo de datos.")
    elif record.found:
        st.button(
            "← Volver a los resultados", key="procedure_back_top", on_click=_close_procedure,
            help="Cierra el detalle y conserva la vista, los filtros y la municipalidad.",
        )
        event = next((event for event in record.timeline if event.label == "Adjudicación en firme" and event.when is not None), None)
        if event is None:
            event = next((event for event in record.timeline if event.label == "Publicación del procedimiento" and event.when is not None), None)
        _record_scope = replace(
            _scope_sicop, years=(event.when.year,) if event is not None else (),
            updated=record.updated or "No disponible", source=f"SICOP · Expediente {number}",
            filters=(), note="Período propio del expediente; actualización de conjuntos, no del procedimiento.",
            period_label="" if event is not None else "Período no disponible en la fuente",
        )
        with analytical_context.using_scope(_record_scope):
            st.markdown("## 🔍 Detalles de Procedimiento")
            st.caption("Contexto del expediente: " + _record_scope.caption + ". Actualización de conjuntos: " + _record_scope.updated)
            procedure_detail.render_record(
                record, st.session_state.get("procedure_origin"),
                "Selección de origen (no limita la consulta del expediente): " + _filtered_scope_label, proc_summary,
                related_renderer=(lambda: _render_related_procedures(number)),
                comparison_scope=_scope_sicop,
            )
        st.markdown("---")
    else:
        st.markdown("## 🔍 Detalles de Procedimiento")
        st.error(f"❌ No se encontró procedimiento: **{proc_lookup}**")
        st.caption("Verifica que el número sea correcto. Ejemplo: 3014042053-001")

    st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# TAB: CGR PRESUPUESTO
# ══════════════════════════════════════════════════════════════════════════════

def _open_procedure(number):
    st.session_state.pop("procedure_focus_contracts", None)
    st.session_state["proc_lookup_input"] = number
    st.session_state["procedure_dialog_open"] = True
    st.session_state["procedure_origin"] = current_view_text(
        st.session_state.get("dashboard_active_page"), st.session_state.get("dashboard_gasto_page"),
    )
    st.query_params["institucion"] = INSTITUTIONS[st.session_state["dashboard_institution"]]
    st.query_params["procedimiento"] = number


def _open_provider_contracts(number):
    _open_procedure(number)
    st.session_state["procedure_focus_contracts"] = number


def _close_procedure():
    st.session_state["procedure_dialog_open"] = False
    st.session_state["proc_lookup_input"] = ""
    st.session_state.pop("procedure_origin", None)
    st.session_state.pop("procedure_focus_contracts", None)
    if "procedimiento" in st.query_params:
        del st.query_params["procedimiento"]


def _clear_provider_filters():
    st.session_state["prov_filter_kinds"] = []
    st.session_state["prov_filter_text"] = ""
    provider_search.request_search()


@st.dialog("Detalles del procedimiento", width="large", on_dismiss=_close_procedure)
def _show_procedure_dialog():
    if not st.session_state.get("procedure_dialog_open"):
        st.rerun()
    _render_procedure_details(st.session_state["proc_lookup_input"])
    st.button("Volver a la vista", key="close_procedure_detail", on_click=_close_procedure)


if proc_lookup and proc_lookup.strip():
    if st.session_state.get("procedure_dialog_open"):
        _show_procedure_dialog()
    else:
        _render_procedure_details(proc_lookup)


with tab_cgr:
    if tab_cgr.open:
        help_ui.term_row(["sipp", "fuente", "subcuenta_cgr"])
        st.caption(
            f"Alcance CGR: {inst_label}; años del filtro principal: "
            f"{', '.join(map(str, sorted(sel_years))) or 'todos los disponibles'}. "
            "No aplican tipo ni categoría SICOP. Los filtros de cuenta, flujo y nivel "
            "solo afectan el detalle por cuenta."
        )
        if tab_cgr.open:
            _assistant_catalog.freshness = "Fecha CGR no disponible"
        data_provenance.render("presupuesto")
        render_cgr_budget_view(
            cedula,
            inst_label,
            sel_years,
            DATA_DIR,
            render_section_intro,
            assistant_catalog=_assistant_catalog if tab_cgr.open else None,
        )


# ══════════════════════════════════════════════════════════════════════════════
# TAB: RESUMEN EJECUTIVO
# ══════════════════════════════════════════════════════════════════════════════

with tab_exec:
    if tab_exec.open:
        st.header("📌 Resumen Ejecutivo")
        st.caption("Adjudicaciones, gasto, proveedores y anomalías: " + _filtered_scope_label)
        st.caption(
            "Recepción de ofertas y estados sin adjudicar: " + _institution_scope_label
            + " Registros legales: catálogo nacional de leyes y casos/informes de la institución; "
            "no siguen los filtros SICOP."
        )
        help_ui.term_row(["monto_adjudicado", "anomalia", "proveedor_adjudicado", "etapa", "estado_expediente"])
        data_provenance.render("resumen", scope_text=_filtered_scope_label)

        # ── EXPORT OPTIONS WITH IMPROVED STYLING ──
        from export_reporting import (
            export_dataframe_to_csv,
            generate_audit_report_text,
            create_audit_report_data,
            get_report_filename
        )


        st.markdown("---")
    
        ek1, ek2, ek3, ek4, ek5 = st.columns(5)
        ek1.metric("💰 Gasto", fmt_crc_millions(total_monto), "Valor de contratación; no pagos ni ejecución CGR",
                   help=help_ui.tooltip("monto_adjudicado"))
        ek2.metric(
            "🚨 Anomalías",
            f"{summary_anomaly_count:,}" if summary_anomalies_available else "No evaluado",
            f"{summary_anomaly_pct:.1f}% del universo con monto" if summary_anomalies_available
            else f"Muestra: {len(summary_with_amounts)}; mínimo 10 con monto positivo",
            help=help_ui.tooltip("anomalia"),
        )
        ek3.metric("🔎 Proveedores", f"{n_prov:,}", "Proveedores adjudicados únicos; concentración en el indicador Top 10",
                   help=help_ui.tooltip("proveedor_adjudicado"))
        with ek4:
            with analytical_context.using_scope(_scope_institution):
                st.metric(
                    "📢 Recepción de ofertas", f"{summary_open_total:,}",
                    f"{summary_deserted:,} desiertos · {summary_other_status:,} otros estados · "
                    f"{summary_unavailable:,} sin estado",
                    help=help_ui.tooltip("estado_recepcion_ofertas"),
                )
        with ek5:
            with analytical_context.using_scope(_scope_legal):
                st.metric(
                    "⚖️ Legal", f"{summary_legal_total:,}" if summary_legal_total is not None else "N/D",
                    "Registros legales cargados" if legal_source_error is None else "Error de carga; reintenta",
                    help=help_ui.tooltip("fuente"),
                )
        # Only indicators whose figure equals the records of an existing view are links.
        with ek1:
            if n_procs_all > 0:
                drilldown.render_access(
                    drilldown.AWARDS, f"Ver las {n_procs_all:,} adjudicaciones", "awards",
                    help_text="Abre la tabla de adjudicaciones con los filtros principales actuales.",
                )
        with ek2:
            if summary_anomalies_available and summary_anomaly_count > 0:
                drilldown.render_access(
                    drilldown.ANOMALIES, f"Ver las {summary_anomaly_count:,} anomalías", "anomalies",
                    help_text="Abre la tabla de anomalías de monto con los filtros principales actuales.",
                )
        with ek4:
            if summary_open_total > 0 and len(_receiving_statuses) == 1:
                drilldown.render_access(
                    drilldown.STAGE, f"Ver los {summary_open_total:,} procedimientos", "receiving",
                    param=_receiving_statuses[0],
                    help_text="Abre los procedimientos sin adjudicar en recepción de ofertas.",
                )
    
        with st.container(border=True):
            st.markdown("### 📥 Exportar Datos")

            exp_col1, exp_col2 = st.columns(2)

            with exp_col1:
                # Export KPIs as CSV
                kpi_export_data = pd.DataFrame({
                    "Métrica": [
                        "Gasto Total", "Adjudicaciones Cerradas", "Recepción de ofertas",
                        "Desiertas",
                        "Tasa de Anomalías", "Concentración Top 10", "Proveedores Únicos"
                    ],
                    "Valor": [
                        total_monto, summary_closed_total, summary_open_total,
                        summary_deserted,
                        f"{summary_anomaly_pct:.1f}%" if summary_anomalies_available else "No evaluado: menos de 10 procedimientos con monto positivo",
                        f"{summary_top10_share:.1f}%" if concentration_available else "N/D",
                        n_prov,
                    ]
                })
                csv_data = export_dataframe_to_csv(kpi_export_data, "resumen_kpis.csv")
                st.download_button(
                    label="📊 Descargar KPIs (CSV)",
                    data=csv_data,
                    file_name=f"SICOP_KPIs_{inst_label}_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv",
                    use_container_width=True,
                    help="Métricas clave para análisis en Excel o Power BI"
                )

            with exp_col2:
                # Export audit report as text
                try:
                    report_text = generate_audit_report_text(
                        institution=inst_label,
                        filtered_data=df,
                        kpis={
                            "n_total": n_procs_all,
                            "n_completo": n_complete,
                            "n_in_process": summary_open_total,
                            "n_open": summary_open_total,
                            "n_closed": summary_closed_total,
                            "total_monto": total_monto,
                            "anomaly_count": summary_anomaly_count if summary_anomalies_available else None,
                            "anomaly_pct": summary_anomaly_pct if summary_anomalies_available else None,
                        },
                        anomalies=None,
                        concentration=summary_top10_share if concentration_available else None,
                        top_procedures=proc_summary.nlargest(10, "monto_total_crc")[
                            ["número de procedimiento", "monto_total_crc", "proveedores"]
                        ].rename(columns={
                            "número de procedimiento": "Número Procedimiento",
                            "monto_total_crc": "Monto", "proveedores": "Proveedor",
                        }),
                        reporting_context={
                            "FUENTE": "SICOP / Resumen Ejecutivo",
                            "FILTROS Y PERIODO": _filtered_scope_label,
                            "RECEPCIÓN DE OFERTAS": _institution_scope_label,
                            "MUESTRA PARA ANOMALÍAS": f"{len(summary_with_amounts)} procedimientos con monto positivo; mínimo 10",
                        },
                    )
                    st.download_button(
                        label="📄 Reporte Completo (TXT)",
                        data=report_text.encode("utf-8"),
                        file_name=get_report_filename(inst_label),
                        mime="text/plain",
                        use_container_width=True,
                        help="Análisis descriptivo con resultados, filtros y limitaciones"
                    )
                except (ValueError, KeyError, TypeError, OSError) as exc:
                    logger.error("Descriptive export unavailable (%s)", type(exc).__name__)
                    st.error("No fue posible generar el análisis. Reintenta o contacta al equipo de datos.")

            st.caption("💡 Usa estas descargas para compartir análisis con colegas o importar datos en herramientas de BI.")
    

        conc_level, conc_color, conc_bg = _exec_risk(summary_top10_share, warn=45, critical=60)
        anom_level, anom_color, anom_bg = _exec_risk(summary_anomaly_pct, warn=5, critical=10)
        back_level, back_color, back_bg = _exec_risk(summary_backlog_pct, warn=30, critical=50)

        st.markdown("### 🚦 Semáforo Ejecutivo")
        sx1, sx2, sx3 = st.columns(3)

        with sx1:
            if not concentration_available:
                st.info(
                    f"**Concentración de proveedores: N/D**\n\n"
                    f"{n_prov:,} proveedores adjudicados únicos. No hay montos desglosados por proveedor "
                    "para calcular la participación del Top 10."
                )
            else:
                reading_card.render_reading_card(
                    "concentration", "Gasto concentrado en pocos proveedores",
                    f"{summary_top10_share:.1f}%",
                    "Parte del gasto adjudicado que se llevan los 10 proveedores con mayor monto.",
                    help_ui.popover_text("concentracion_top10"),
                    level=conc_level,
                    comparison="atención media desde 45 % y alta desde 60 % (umbrales de la plataforma).",
                    render_action=lambda: st.button(
                        "Ver proveedores", key="drill_open_concentration", type="tertiary",
                        on_click=_go_to_view,
                        args=(nav_pages.PAGE_SPENDING, nav_pages.SPENDING_SUPPLIERS),
                        help="Abre el análisis de proveedores (sin filtro adicional).",
                    ),
                )
                fig_conc_exec = go.Figure(
                    go.Indicator(
                        mode="gauge+number",
                        value=summary_top10_share,
                        domain={"x": [0.08, 0.92], "y": [0.08, 0.88]},
                        number={"suffix": "%", "valueformat": ".1f", "font": {"size": 22}},
                        gauge={
                            "axis": {"range": [0, 100], "tickfont": {"size": 8}},
                            "bar": {"color": conc_color},
                            "steps": [
                                {"range": [0, 45], "color": "#EAF7EE"},
                                {"range": [45, 60], "color": "#FFF6E5"},
                                {"range": [60, 100], "color": "#FDEBEC"},
                            ],
                            "threshold": {"line": {"color": "#374151", "width": 2}, "value": 60},
                        },
                        title={"text": "Top 10 (%)", "font": {"size": 9}},
                    )
                )
                fig_conc_exec.update_layout(
                    height=145,
                    margin=dict(l=4, r=4, t=30, b=10),
                )
                with st.expander("Ver gráfico de apoyo"):
                    st.plotly_chart(fig_conc_exec, use_container_width=True)
                    st.caption(
                        f"El medidor muestra {summary_top10_share:.1f} % en una escala de 0 a 100 %. "
                        "Verde: menos de 45 %; amarillo: de 45 % a 60 %; rojo: 60 % o más."
                    )

        with sx2:
            if not summary_anomalies_available:
                st.info(
                    f"Anomalías no evaluadas: {len(summary_with_amounts)} procedimientos "
                    "con monto positivo; se requieren al menos 10. "
                    "No se asigna un nivel de riesgo."
                )
            else:
                reading_card.render_reading_card(
                    "anomalies", "Adjudicaciones con montos fuera de lo habitual",
                    f"{summary_anomaly_pct:.1f}%",
                    "Adjudicaciones con un monto mucho mayor o menor que el normal para su tipo. "
                    "Es una señal para revisar, no una prueba de irregularidad.",
                    help_ui.popover_text("anomalia"),
                    level=anom_level,
                    detail=f"{summary_anomaly_count:,} de {len(summary_with_amounts):,} adjudicaciones con monto",
                    comparison="atención media desde 5 % y alta desde 10 % (umbrales de la plataforma).",
                    render_action=(
                        (lambda: drilldown.render_access(
                            drilldown.ANOMALIES, f"Ver las {summary_anomaly_count:,} anomalías",
                            "anomalies_gauge",
                            help_text="Abre la tabla de anomalías de monto con los filtros principales actuales.",
                        )) if summary_anomaly_count > 0 else None
                    ),
                )
                fig_anom_exec = go.Figure(
                    go.Indicator(
                        mode="gauge+number",
                        value=summary_anomaly_pct,
                        domain={"x": [0.08, 0.92], "y": [0.08, 0.88]},
                        number={"suffix": "%", "valueformat": ".1f", "font": {"size": 22}},
                        gauge={
                            "axis": {
                                "range": [0, max(15, round(summary_anomaly_pct + 5, 1))],
                                "tickfont": {"size": 8},
                            },
                            "bar": {"color": anom_color},
                            "steps": [
                                {"range": [0, 5], "color": "#EAF7EE"},
                                {"range": [5, 10], "color": "#FFF6E5"},
                                {"range": [10, max(15, round(summary_anomaly_pct + 5, 1))], "color": "#FDEBEC"},
                            ],
                            "threshold": {"line": {"color": "#374151", "width": 2}, "value": 10},
                        },
                        title={"text": "Anomalías (%)", "font": {"size": 9}},
                    )
                )
                fig_anom_exec.update_layout(
                    height=145,
                    margin=dict(l=4, r=4, t=30, b=10),
                )
                with st.expander("Ver gráfico de apoyo"):
                    st.plotly_chart(fig_anom_exec, use_container_width=True)
                    st.caption(
                        f"El medidor muestra {summary_anomaly_pct:.1f} %. Verde: menos de 5 %; "
                        "amarillo: de 5 % a 10 %; rojo: 10 % o más."
                    )

        with sx3:
            analytical_context.activate(replace(
                _scope_sicop, years=None,
                note="Numerador: recepción institucional sin filtro temporal. Denominador: universo combinado.",
            ))
            reading_card.render_reading_card(
                "backlog", "Procedimientos esperando ofertas",
                f"{summary_backlog_pct:.1f}%",
                "Parte de los procedimientos considerados que todavía reciben ofertas.",
                help_ui.popover_text("cartera"),
                level=back_level,
                detail=f"{summary_open_total:,} de {summary_universe_total:,} procedimientos considerados",
                comparison="atención media desde 30 % y alta desde 50 % (umbrales de la plataforma).",
                render_action=(
                    (lambda: drilldown.render_access(
                        drilldown.STAGE, f"Ver los {summary_open_total:,} procedimientos en recepción",
                        "receiving_gauge", param=_receiving_statuses[0],
                        help_text="Abre el numerador del indicador: procedimientos en recepción de ofertas.",
                    )) if summary_open_total > 0 and len(_receiving_statuses) == 1 else None
                ),
            )
            fig_back_exec = go.Figure(
                go.Indicator(
                    mode="gauge+number",
                    value=summary_backlog_pct,
                    domain={"x": [0.08, 0.92], "y": [0.08, 0.88]},
                    number={"suffix": "%", "valueformat": ".1f", "font": {"size": 22}},
                    gauge={
                        "axis": {"range": [0, 100], "tickfont": {"size": 8}},
                        "bar": {"color": back_color},
                        "steps": [
                            {"range": [0, 30], "color": "#EAF7EE"},
                            {"range": [30, 50], "color": "#FFF6E5"},
                            {"range": [50, 100], "color": "#FDEBEC"},
                        ],
                        "threshold": {"line": {"color": "#374151", "width": 2}, "value": 50},
                    },
                    title={"text": "Cartera (%)", "font": {"size": 9}},
                )
            )
            fig_back_exec.update_layout(
                height=145,
                margin=dict(l=4, r=4, t=30, b=10),
            )
            with st.expander("Ver gráfico de apoyo"):
                st.plotly_chart(fig_back_exec, use_container_width=True)
                st.caption(
                    f"El medidor muestra {summary_backlog_pct:.1f} % en una escala de 0 a 100 %. "
                    "Verde: menos de 30 %; amarillo: de 30 % a 50 %; rojo: 50 % o más."
                )
            st.caption(
                f"Numerador: {summary_receiving_offers:,} en recepción de ofertas institucional. "
                f"Denominador: {n_procs_all:,} adjudicados con filtros + "
                f"{summary_sin_adjudicar:,} sin adjudicar institucionales. "
                "Alcance mixto: no comparar como un universo filtrado homogéneo."
            )

        analytical_context.activate(_scope_sicop)
        st.caption(
            "Umbrales usados: Concentración (Medio ≥45%, Alto ≥60%) · "
            "Anomalías (Medio ≥5%, Alto ≥10%) · "
            "Cartera (Medio ≥30%, Alto ≥50%)."
        )

        _duration_average = duration_review.global_average(proc_summary)
        sd1, _sd2, _sd3 = st.columns(3)
        with sd1:
            if _duration_counts["evaluados"] == 0:
                st.info(
                    "Plazos no evaluados: se requieren al menos 10 procesos con duración positiva "
                    "(días entre la publicación y la adjudicación en firme). No se asigna ninguna clasificación."
                )
            else:
                reading_card.render_reading_card(
                    "duration_atypical", "Procesos con plazo atípico",
                    f"{_duration_counts['atipicos']:,}",
                    "Procesos cuya duración se encuentra fuera del rango esperado según las reglas de plazo. "
                    "Es una señal para revisar, no una prueba de irregularidad.",
                    help_ui.popover_text("clasificacion_plazo"),
                    detail=f"{_duration_counts['atipicos']:,} de {_duration_counts['evaluados']:,} procesos con "
                           "duración evaluada",
                    comparison=f"duración promedio de todos los procesos: {_duration_average:.0f} días.",
                    render_action=(
                        (lambda: drilldown.render_access(
                            drilldown.DURATION,
                            f"Ver los {_duration_counts['atipicos']:,} procesos con plazo atípico",
                            "duration_atypical",
                            help_text="Abre la lista de procesos con duración, fechas y criterio, ya filtrada.",
                        )) if _duration_counts["atipicos"] > 0 else None
                    ),
                )

        ex1, ex2 = st.columns([1, 2])
        with ex1:
            analytical_context.activate(replace(
                _scope_institution, note="Etapas con alcance mixto: estados institucionales y contratos con filtros SICOP.",
            ))
            st.caption(
                "Estados sin adjudicar: institución completa. Contrato sin orden: "
                "filtros SICOP principales. No sumar como un universo homogéneo."
            )
            st.markdown(
                '<div class="observador-subsection-heading">📊 Etapas abiertas'
                "<span>Procedimientos pendientes por etapa</span></div>",
                unsafe_allow_html=True,
            )
            stage_df = summary_status_counts.rename_axis("Etapa").reset_index(
                name="Procedimientos"
            )
            if summary_contrato_sin_op:
                stage_df = pd.concat(
                    [
                        stage_df,
                        pd.DataFrame({
                            "Etapa": ["Contrato sin Orden de Pedido"],
                            "Procedimientos": [summary_contrato_sin_op],
                        }),
                    ],
                    ignore_index=True,
                )
            stage_df = stage_df[stage_df["Procedimientos"] > 0]

            if len(stage_df) > 0:
                fig_stage = px.bar(
                    stage_df,
                    x="Procedimientos",
                    y="Etapa",
                    orientation="h",
                    text="Procedimientos",
                    color_discrete_sequence=["#6C5CE7"],
                )
                fig_stage.update_layout(
                    height=220,
                    showlegend=False,
                    margin=dict(l=4, r=20, t=12, b=8),
                    yaxis={"categoryorder": "total ascending"},
                )
                fig_stage.update_traces(
                    textposition="outside",
                    marker={"color": "#6C5CE7"},
                )
                st.plotly_chart(fig_stage, use_container_width=True)
                st.markdown(
                    '<p class="obs-drill-list-title">Ver los registros de cada etapa</p>',
                    unsafe_allow_html=True,
                )
                for _stage_index, _stage_row in enumerate(stage_df.itertuples(index=False)):
                    _is_no_order = _stage_row.Etapa == drilldown.NO_ORDER_STAGE
                    drilldown.render_access(
                        drilldown.NO_ORDER if _is_no_order else drilldown.STAGE,
                        f"{_stage_row.Etapa}: {int(_stage_row.Procedimientos):,}",
                        f"stage_{_stage_index}",
                        param=None if _is_no_order else str(_stage_row.Etapa),
                        help_text=f"Abre los {int(_stage_row.Procedimientos):,} procedimientos de esta etapa.",
                    )
            else:
                st.info("No hay procedimientos abiertos con los filtros actuales.")

        with ex2:
            analytical_context.activate(_scope_sicop)
            st.markdown(
                '<div class="observador-subsection-heading">🧭 Qué cubre cada vista'
                "<span>Guía rápida de navegación</span></div>",
                unsafe_allow_html=True,
            )
            st.markdown(
                (
                    '<div class="observador-view-guide">'
                    '<div class="observador-view-guide-row">'
                    '<span class="observador-view-guide-icon">💰</span>'
                    "<span><strong>Gasto</strong> · Volumen adjudicado, proveedores líderes "
                    "y patrones de ejecución.</span></div>"
                    '<div class="observador-view-guide-row">'
                    '<span class="observador-view-guide-icon">🚨</span>'
                    "<span><strong>Anomalías</strong> · Casos atípicos por monto y por "
                    "comportamiento frente a su grupo.</span></div>"
                    '<div class="observador-view-guide-row">'
                    '<span class="observador-view-guide-icon">🔎</span>'
                    "<span><strong>Proveedores</strong> · Concentración de mercado y "
                    "distribución por categoría.</span></div>"
                    '<div class="observador-view-guide-row">'
                    '<span class="observador-view-guide-icon">📢</span>'
                    "<span><strong>Adjudicaciones abiertas</strong> · Procedimientos en "
                    "trámite y avance operativo.</span></div>"
                    '<div class="observador-view-guide-row">'
                    '<span class="observador-view-guide-icon">⚖️</span>'
                    "<span><strong>Correlaciones legales</strong> · Evidencia normativa, "
                    "judicial y de fiscalización.</span></div>"
                    "</div>"
                ),
                unsafe_allow_html=True,
            )

        st.markdown(
            (
                '<div class="observador-statusbar observador-executive-status" role="status">'
                "<span>Institución activa: "
                f"<strong>{escape(inst_label)}</strong> · Cerrados: "
                f"<strong>{summary_closed_total:,}</strong> · Recepción de ofertas: "
                f"<strong>{summary_open_total:,}</strong> · Desiertas: "
                f"<strong>{summary_deserted:,}</strong> · Otros estados: "
                f"<strong>{summary_other_status:,}</strong> · Sin estado oficial: "
                f"<strong>{summary_unavailable:,}</strong></span>"
                "</div>"
            ),
            unsafe_allow_html=True,
        )

# ══════════════════════════════════════════════════════════════════════════════
# TAB: GASTO
# ══════════════════════════════════════════════════════════════════════════════

with tab_gasto:
    if tab_gasto.open:
        drilldown.render_banner(
            "💰 Gasto", _drill_counts, _drill_scope_texts, _reset_shared_filters,
            _main_filters_active,
        )
        st.caption("Alcance SICOP de esta vista: " + _filtered_scope_label)

        subtab_adj, subtab_anomalias, subtab_oferentes, subtab_bidders, subtab_adj_sin_con = st.tabs(
            ["📊 Adjudicaciones", "🚨 Anomalías", "🔎 Proveedores", "📨 Oferentes", "📋 Adjudicado sin Contrato"],
            key="dashboard_gasto_page", on_change="rerun",
        )

        # ── SUBTAB: ADJUDICACIONES ────────────────────────────────────────────
        with subtab_adj:
            if subtab_adj.open:
                data_provenance.render("gasto_adjudicaciones", scope_text=_filtered_scope_label)
                def _render_award_detail(expanded=False):
                    st.subheader("📑 Detalle Completo")
                    st.caption(
                        "Tabla con todos los procedimientos y sus datos principales, exportable a CSV. "
                        "Los montos se obtienen de las órdenes de pedido y los proveedores de los contratos registrados en SICOP. "
                        "Procedimientos sin contrato o sin orden de pedido mostrarán '—' en esos campos."
                    )
                    anual_detail = st.toggle("Mostrar montos anualizados", value=False, key="anual_detail")
                    _mc_d = monto_col(anual_detail)
                    st.caption("Base de montos del detalle: " + monto_label(anual_detail))
                    _ml_d = monto_label(anual_detail)

                    detail = proc_summary[[
                        "número de procedimiento", "descripción", "categoría",
                        "subcuenta_cgr", "subcuenta_cgr_descripcion", "subcuenta_cgr_confianza",
                        "proveedores",
                        "cedulas_prov",
                        _mc_d, "tipo procedimiento", "modalidad procedimiento",
                        "fecha_adj", "desierto", "permite recursos", "n_contratos",
                    ]].copy()
                    detail.columns = [
                        "Procedimiento", "Descripción", "Categoría",
                        "Subcuenta CGR", "Descripción subcuenta CGR", "Confianza subcuenta CGR",
                        "Proveedor(es)",
                        "Cédula Jurídica",
                        _ml_d, "Tipo", "Modalidad",
                        "Fecha Adj. Firme", "Desierto", "Recursos", "Contratos",
                    ]
                    detail = detail.sort_values(_ml_d, ascending=False)
                    detail[_ml_d] = detail[_ml_d].apply(fmt_crc)
                    detail["Fecha Adj. Firme"] = pd.to_datetime(
                        detail["Fecha Adj. Firme"], errors="coerce"
                    ).dt.strftime("%Y-%m-%d")
                    detail.index = range(1, len(detail) + 1)

                    with st.expander("Ver tabla y abrir un procedimiento", expanded=expanded):
                        selection = render_dataframe(
                            detail, width="stretch", height=480, key="dashboard_procedure_table",
                            on_select="rerun", selection_mode="single-row",
                            column_config=help_ui.column_help({
                                _ml_d: "monto_adjudicado", "Fecha Adj. Firme": "adjudicacion_firme",
                                "Tipo": "tipo_procedimiento", "Categoría": "categoria_producto",
                                "Subcuenta CGR": "subcuenta_cgr",
                            }),
                        )
                        selected_rows = selection.selection.rows
                        selected_number = str(detail.iloc[selected_rows[0]]["Procedimiento"]) if selected_rows else ""
                        st.button(
                            "Abrir detalle del procedimiento seleccionado",
                            key="open_selected_procedure", disabled=not selected_rows,
                            on_click=_open_procedure, args=(selected_number,),
                            help="Selecciona una fila. El detalle se abre sin cambiar la vista ni los filtros.",
                        )
                        data_reporting.render_rows(
                            detail, module="adjudicacion", identifiers={"procedure": "Procedimiento"},
                            source="SICOP / montos y clasificaciones de la plataforma",
                            key="adjudicaciones",
                        )
                    csv_all = detail.to_csv(index=False).encode("utf-8")
                    st.download_button("📥 Descargar todo (CSV)", csv_all,
                                       "adjudicaciones_completo.csv", "text/csv")

                # Coming from the summary, show the awards table first, already open.
                _drill_awards = drilldown.current_drill(st.session_state)
                _drill_awards = bool(_drill_awards and _drill_awards[0].kind == drilldown.AWARDS)
                st.caption(
                    "Esta sección muestra todos los procedimientos con adjudicación firme. "
                    "La etapa indica si ya cuentan con contrato y orden de pedido."
                )
                help_ui.term_row(["monto_adjudicado", "adjudicacion_firme", "anualizado"])
                if _drill_awards:
                    _render_award_detail(expanded=True)
                    st.markdown("---")

                # ── TEMPORAL ──
                st.subheader("📈 Análisis Temporal")
                st.caption("Evolución del gasto adjudicado por mes y cantidad de procedimientos por año")
                anual_temporal = st.toggle("Mostrar montos anualizados", value=False, key="anual_temporal")
                _mc_t = monto_col(anual_temporal)
                st.caption("Base de montos de estos gráficos: " + monto_label(anual_temporal)
                           + ". No cambia los indicadores del Resumen Ejecutivo.")
                col_monthly, col_yearly = st.columns(2)

                with col_monthly:
                    dft = df[df["fecha_adj"].notna()].copy()
                    dft["mes"] = dft["fecha_adj"].dt.to_period("M").astype(str)
                    monthly = (
                        dft.drop_duplicates("número de procedimiento")
                        .groupby("mes")
                        .agg(monto=(_mc_t, sum_available), n=(_mc_t, "count"))
                        .reset_index()
                    )
                    if tab_gasto.open and subtab_adj.open:
                        _assistant_catalog.chart(
                            "gasto_mensual", "Monto adjudicado por mes", monthly, "mes", "monto",
                            ("monto", "gasto", "spending", "expense", "amount"),
                            ("mes", "mensual", "month", "monthly"), "CRC",
                            "SICOP / Monto Adjudicado por Mes",
                            f"{_assistant_scope} Anualizado: {anual_temporal}. Solo fechas disponibles.",
                            temporal="month",
                        )
                    fig_m = px.bar(monthly, x="mes", y="monto",
                                   title="Monto Adjudicado por Mes",
                                   labels={"mes": "", "monto": monto_label(anual_temporal)})
                    fig_m.update_layout(xaxis_tickangle=-45)
                    st.plotly_chart(fig_m, use_container_width=True)

                with col_yearly:
                    dfy = df[df["fecha_adj"].notna()].copy()
                    dfy["año"] = dfy["fecha_adj"].dt.year.astype(int)
                    yearly = (
                        dfy.drop_duplicates("número de procedimiento")
                        .groupby("año")
                        .agg(monto=("monto_total_crc", sum_available), n=("monto_total_crc", "count"))
                        .reset_index()
                    )
                    if tab_gasto.open and subtab_adj.open:
                        _assistant_catalog.chart(
                            "procedimientos_anuales", "Procedimientos por ano", yearly, "año", "n",
                            ("procedimientos", "records", "count", "registros"),
                            ("ano", "anual", "year", "yearly"), "registros",
                            "SICOP / Cantidad de Procedimientos por Ano",
                            f"{_assistant_scope} El grafico cuenta montos no nulos, no todos los registros.",
                            temporal="year",
                        )
                    fig_y = px.bar(yearly, x="año", y="n",
                                   title="Cantidad de Procedimientos por Año",
                                   labels={"año": "", "n": "Procedimientos"}, text="n")
                    fig_y.update_traces(textposition="outside")
                    st.plotly_chart(fig_y, use_container_width=True)

                st.markdown("---")

                # ── CATEGORÍA ──
                st.subheader("🏷️ Distribución por Categoría de Producto")
                st.caption("Clasificación automática del gasto por categoría de bien o servicio")
                anual_cat = st.toggle("Mostrar montos anualizados", value=False, key="anual_cat")
                _mc_cat = monto_col(anual_cat)
                _ml_cat = monto_label(anual_cat)
                st.caption("Base de montos por categoría: " + _ml_cat)
                col_cat_chart, col_cat_table = st.columns([3, 2])

                with col_cat_chart:
                    cat_data = (
                        proc_summary.groupby("categoría")
                        .agg(monto=(_mc_cat, sum_available), n=(_mc_cat, "count"))
                        .reset_index().sort_values("monto", ascending=False)
                    )
                    cat_data["pct"] = (cat_data["monto"] / cat_data["monto"].sum(min_count=1) * 100).round(1)
                    cat_data["pct_label"] = cat_data["pct"].apply(lambda x: f"{x:.1f}%")
                    if tab_gasto.open and subtab_adj.open:
                        _assistant_catalog.chart(
                            "categorias_monto", "Categorias por monto", cat_data, "categoría", "monto",
                            ("monto", "gasto", "amount", "spending", "expense"),
                            ("categoria", "categorias", "category", "categories"), "CRC",
                            "SICOP / Distribucion por Categoria de Producto",
                            f"{_assistant_scope} Anualizado: {anual_cat}. Porcentaje del grafico redondeado a 1 decimal.",
                            share="pct",
                        )
                        _assistant_catalog.chart(
                            "categorias_conteo", "Categorias por procedimientos con monto", cat_data,
                            "categoría", "n", ("procedimientos", "records", "registros", "count"),
                            ("categoria", "categorias", "category", "categories"), "registros",
                            "SICOP / Tabla de Categorias",
                            f"{_assistant_scope} Conteo existente de valores no nulos de {_mc_cat}.",
                        )
                    fig_cat = px.bar(
                        cat_data, y="categoría", x="monto", orientation="h",
                        title="Monto por Categoría de Producto",
                        labels={"monto": _ml_cat, "categoría": ""},
                        color="monto", color_continuous_scale="Viridis",
                        text="pct_label",
                    )
                    fig_cat.update_traces(textposition="outside", textfont_size=11)
                    fig_cat.update_layout(
                        yaxis={"categoryorder": "total ascending"},
                        height=max(400, len(cat_data) * 35), coloraxis_showscale=False,
                    )
                    st.plotly_chart(fig_cat, use_container_width=True)

                with col_cat_table:
                    cat_tbl = cat_data[["categoría", "monto", "n"]].copy()
                    cat_tbl["pct"] = (cat_tbl["monto"] / cat_tbl["monto"].sum(min_count=1) * 100).round(1)
                    cat_tbl.columns = ["Categoría", _ml_cat, "Procedimientos", "% del Total"]
                    cat_tbl[_ml_cat] = cat_tbl[_ml_cat].apply(fmt_crc)
                    cat_tbl.index = range(1, len(cat_tbl) + 1)
                    render_dataframe(cat_tbl, width="stretch", hide_index=True)
                    csv_cat = cat_data.to_csv(index=False).encode("utf-8")
                    st.download_button("📥 Descargar categorías (CSV)", csv_cat,
                                       "categorias_producto.csv", "text/csv")

                st.markdown("---")

                # ── TIPO / MODALIDAD ──
                st.subheader("📋 Distribución por Tipo de Procedimiento")
                st.caption("Composición del gasto según el tipo de contratación")
                anual_tipo = st.toggle("Mostrar montos anualizados", value=False, key="anual_tipo")
                _mc_tp = monto_col(anual_tipo)
                st.caption("Base de montos por tipo: " + monto_label(anual_tipo))
                _ml_tp = monto_label(anual_tipo)

                tipo_data = (
                    proc_summary.groupby("tipo procedimiento")
                    .agg(monto=(_mc_tp, sum_available), n=(_mc_tp, "count"))
                    .reset_index().sort_values("monto", ascending=False)
                )
                if tab_gasto.open and subtab_adj.open:
                    _assistant_catalog.chart(
                        "tipos_monto", "Tipos de procedimiento por monto", tipo_data,
                        "tipo procedimiento", "monto", ("monto", "gasto", "amount", "spending"),
                        ("tipo", "tipos", "type", "types"), "CRC",
                        "SICOP / Distribucion por Tipo de Procedimiento",
                        f"{_assistant_scope} Anualizado: {anual_tipo}.",
                    )
                col_tipo_chart, col_tipo_table = st.columns([3, 2])
                with col_tipo_chart:
                    fig_t = px.pie(tipo_data, names="tipo procedimiento", values="monto",
                                   title="Monto por Tipo de Procedimiento")
                    st.plotly_chart(fig_t, use_container_width=True)
                with col_tipo_table:
                    tipo_tbl = tipo_data.copy()
                    tipo_tbl.columns = ["Tipo Procedimiento", _ml_tp, "Cantidad"]
                    tipo_tbl[_ml_tp] = tipo_tbl[_ml_tp].apply(fmt_crc)
                    render_dataframe(tipo_tbl, width="stretch", hide_index=True)

                st.markdown("---")

                # ── TOP PROVEEDORES ──
                st.subheader("🏆 Top Proveedores por Monto Adjudicado")
                st.caption("Proveedores con mayor monto total adjudicado en el período seleccionado")

                top_n = st.slider("Proveedores a mostrar", 10, 50, 25, key="prov_slider")
                top_prov = prov_rank.head(top_n).copy()
                if tab_gasto.open and subtab_adj.open:
                    _assistant_catalog.chart(
                        "proveedores_top", "Proveedores por monto", top_prov,
                        "nombre proveedor", "monto_total", ("monto", "gasto", "amount", "spending"),
                        ("proveedor", "proveedores", "supplier", "suppliers"), "CRC",
                        "SICOP / Top Proveedores por Monto Adjudicado",
                        f"{_assistant_scope} Solo los {top_n} proveedores mostrados; montos reconciliados.",
                    )

                col_chart, col_table = st.columns([3, 2])
                with col_chart:
                    fig_prov = px.bar(
                        top_prov, y="nombre proveedor", x="monto_total", orientation="h",
                        title=f"Top {top_n} Proveedores (₡)",
                        labels={"monto_total": "Monto (₡)", "nombre proveedor": ""},
                        color="monto_total", color_continuous_scale="Blues",
                    )
                    fig_prov.update_layout(
                        yaxis={"categoryorder": "total ascending"},
                        height=max(450, top_n * 28), coloraxis_showscale=False,
                    )
                    st.plotly_chart(fig_prov, use_container_width=True)

                with col_table:
                    tbl_prov = top_prov[["nombre proveedor", "tipo proveedor", "cédula proveedor",
                                          "monto_total", "ordenes", "tamaño proveedor",
                                          "provincia"]].copy()
                    tbl_prov.columns = ["Proveedor", "Naturaleza jurídica", "Cédula", "Monto Total (₡)",
                                         "Órdenes", "Tamaño", "Provincia"]
                    tbl_prov["Monto Total (₡)"] = tbl_prov["Monto Total (₡)"].apply(fmt_crc)
                    tbl_prov.index = range(1, len(tbl_prov) + 1)
                    render_dataframe(
                        tbl_prov, width="stretch", height=max(450, top_n * 28),
                        column_config=_provider_column_help(tbl_prov),
                    )

                    csv_prov = prov_rank.to_csv(index=False).encode("utf-8")
                    st.download_button("📥 Descargar lista completa proveedores",
                                       csv_prov, "proveedores_por_monto.csv", "text/csv")

                st.markdown("---")

                # ── CONCENTRACIÓN ──
                st.subheader("🔬 Concentración del Gasto")
                st.caption("Distribución del gasto entre proveedores y nivel de concentración en los principales")

                # Context callout for concentration
                with st.expander("❓ ¿Cómo interpretar concentración?"):
                    st.markdown("""
            **Concentración alta (>60%) NO significa necesariamente problema.**
            
            Contexto legítimo para concentración:
            - **Especialización:** Categorías con pocos proveedores calificados (ej: IT, infraestructura)
            - **Sole-source:** Provedor único autorizado por ley (ej: licencias exclusivas)
            - **Economía de escala:** Proveedor histórico con mejor precio/servicio
            
            Pasos para investigar:
            1. Revisar categoría (¿cuántos proveedores existen en el mercado?)
            2. Consultar si son contracts nuevos o extensiones de existentes
            3. Verificar cumplimiento de procedimientos de licitación
            4. Revisar hallazgos históricos de auditoría (CGR)
            """)
                if len(prov_rank) >= 2:
                    prov_rank_all = prov_rank.copy()
                    prov_rank_all["pct"] = prov_rank_all["monto_total"] / prov_rank_all["monto_total"].sum(min_count=1) * 100
                    prov_rank_all["pct_acum"] = prov_rank_all["pct"].cumsum()

                    top10_share = prov_rank_all.head(10)["pct"].sum()
                    top5_share  = prov_rank_all.head(5)["pct"].sum()

                    cc1, cc2, cc3 = st.columns(3)
                    cc1.metric("Top 5 proveedores", f"{top5_share:.1f}% del gasto")
                    cc2.metric("Top 10 proveedores", f"{top10_share:.1f}% del gasto")
                    cc3.metric("Total proveedores con montos", f"{len(prov_rank_all):,}")

                    fig_conc = px.line(
                        prov_rank_all.head(30), x="nombre proveedor", y="pct_acum",
                        title="Curva de concentración (primeros 30 proveedores)",
                        labels={"nombre proveedor": "", "pct_acum": "% acumulado del gasto"},
                        markers=True,
                    )
                    fig_conc.update_layout(xaxis_tickangle=-45, height=400)
                    st.plotly_chart(fig_conc, use_container_width=True)

                st.markdown("---")

                # ── TOP 50 ──
                st.subheader("💰 Top 50 Adjudicaciones por Monto")
                st.caption(
                    "Los 50 procedimientos con mayor monto adjudicado. "
                    "Los montos provienen de las **órdenes de pedido** en SICOP. "
                    "Procedimientos que aún no generan órdenes de pedido aparecen con monto '—'."
                )
                anual_top50 = st.toggle("Mostrar montos anualizados", value=False, key="anual_top50")
                _mc50 = monto_col(anual_top50)
                st.caption("Base de montos del Top 50: " + monto_label(anual_top50))

                top50 = proc_summary.copy()
                top50["_sort_monto"] = top50[_mc50].fillna(0)
                top50 = top50.sort_values("_sort_monto", ascending=False).head(50)
                if tab_gasto.open and subtab_adj.open:
                    _assistant_catalog.chart(
                        "adjudicaciones_top", "Adjudicaciones por monto", top50,
                        "número de procedimiento", _mc50, ("monto", "gasto", "amount", "spending"),
                        ("adjudicaciones", "items", "awards"), "CRC",
                        "SICOP / Top 50 Adjudicaciones",
                        f"{_assistant_scope} Solo Top 50. Anualizado: {anual_top50}.",
                    )
                top50_disp = top50[[
                    "número de procedimiento", "descripción", "categoría", "proveedores",
                    "cedulas_prov",
                    _mc50, "tipo procedimiento", "modalidad procedimiento",
                    "fecha_adj", "n_contratos",
                ]].copy()
                top50_disp.columns = [
                    "Procedimiento", "Descripción", "Categoría", "Proveedor(es)",
                    "Cédula Jurídica",
                    monto_label(anual_top50), "Tipo", "Modalidad", "Fecha Adj. Firme", "Contratos",
                ]
                top50_disp[monto_label(anual_top50)] = top50_disp[monto_label(anual_top50)].apply(fmt_crc)
                top50_disp["Fecha Adj. Firme"] = pd.to_datetime(
                    top50_disp["Fecha Adj. Firme"], errors="coerce"
                ).dt.strftime("%Y-%m-%d")
                top50_disp.index = range(1, len(top50_disp) + 1)
                with st.expander("Ver las 50 adjudicaciones", expanded=False):
                    render_dataframe(top50_disp, width="stretch", height=480)
                csv50 = top50_disp.to_csv(index=False).encode("utf-8")
                st.download_button("📥 Descargar Top 50 (CSV)", csv50,
                                   "top50_adjudicaciones.csv", "text/csv")
                st.markdown("---")

                # ── DETALLE COMPLETO ──
                if not _drill_awards:
                    _render_award_detail()

                st.markdown("---")
                st.subheader("🧾 Adjudicado por subcuenta del presupuesto CGR")
                st.caption(
                    "Cada procedimiento se asigna a una subcuenta de egresos del CGR a partir de su "
                    "descripción y categoría. Es una clasificación automática por reglas: revise la "
                    "confianza antes de sacar conclusiones. El monto adjudicado se asigna según la fecha "
                    "de adjudicación y no equivale necesariamente al gasto ejecutado del año."
                )
                cgr_conf_options = ["Alta", "Media", "Baja", "Sin clasificar"]
                sel_cgr_conf = st.multiselect(
                    "Confianza de la clasificación", cgr_conf_options,
                    default=cgr_conf_options, key="cgr_sub_conf",
                )
                valid_procedure_number = valid_procedure_numbers(proc_summary["número de procedimiento"])
                excluded_invalid = int((~valid_procedure_number).sum())
                if excluded_invalid:
                    st.caption(
                        f"Se excluyen {excluded_invalid:,} registros sin número de procedimiento válido "
                        "(filas mal formadas en la fuente de adjudicaciones)."
                    )
                sub_df = proc_summary[
                    valid_procedure_number
                    & proc_summary["subcuenta_cgr_confianza"].isin(sel_cgr_conf)
                ]
                sub_summary = (
                    sub_df.groupby(["subcuenta_cgr", "subcuenta_cgr_descripcion"], dropna=False)
                    .agg(
                        procedimientos=("número de procedimiento", "nunique"),
                        adjudicado=("monto_total_crc", sum_available),
                    )
                    .reset_index()
                )

                cgr_detail_path = DATA_DIR / "cgr_budget_execution_detail_2020_2026.parquet"
                if cgr_detail_path.exists():
                    cgr_expense = pd.read_parquet(
                        cgr_detail_path,
                        columns=["institution_id", "fiscal_year", "flow", "account_level",
                                 "account_code", "budgeted_crc", "executed_crc"],
                    )
                    cgr_expense = cgr_expense[
                        (cgr_expense["institution_id"] == cedula)
                        & (cgr_expense["flow"] == "EGRESO")
                        & (cgr_expense["account_level"] == 3)
                    ]
                    if sel_years:
                        cgr_expense = cgr_expense[cgr_expense["fiscal_year"].isin(sel_years)]
                    cgr_expense = cgr_expense.groupby("account_code", as_index=False).agg(
                        presupuestado=("budgeted_crc", "sum"), ejecutado=("executed_crc", "sum"),
                    )
                    sub_summary = sub_summary.merge(
                        cgr_expense, left_on="subcuenta_cgr", right_on="account_code", how="left",
                    ).drop(columns="account_code")
                else:
                    sub_summary["presupuestado"] = np.nan
                    sub_summary["ejecutado"] = np.nan

                sub_summary = sub_summary.sort_values("adjudicado", ascending=False)
                if len(sub_summary) > 0:
                    top_sub = sub_summary.head(15).copy()
                    top_sub["Subcuenta"] = (
                        top_sub["subcuenta_cgr"].fillna("—") + " · " + top_sub["subcuenta_cgr_descripcion"]
                    )
                    fig_sub = px.bar(
                        top_sub.sort_values("adjudicado"), x="adjudicado", y="Subcuenta",
                        orientation="h",
                        title="Top 15 subcuentas por monto adjudicado en SICOP",
                        labels={"adjudicado": "Monto adjudicado (₡)", "Subcuenta": ""},
                    )
                    fig_sub.update_layout(height=520)
                    st.plotly_chart(fig_sub, use_container_width=True)

                    sub_disp = sub_summary.copy()
                    sub_disp["% adjudicado / ejecutado CGR"] = np.where(
                        sub_disp["ejecutado"] > 0,
                        sub_disp["adjudicado"] / sub_disp["ejecutado"] * 100,
                        np.nan,
                    ).round(1)
                    for money_column in ("adjudicado", "presupuestado", "ejecutado"):
                        sub_disp[money_column] = sub_disp[money_column].apply(fmt_crc)
                    sub_disp["subcuenta_cgr"] = sub_disp["subcuenta_cgr"].fillna("—")
                    sub_disp.columns = [
                        "Subcuenta CGR", "Descripción", "Procedimientos", "Adjudicado SICOP (₡)",
                        "Presupuesto CGR (₡)", "Ejecutado CGR (₡)", "% adjudicado / ejecutado CGR",
                    ]
                    sub_disp.index = range(1, len(sub_disp) + 1)
                    render_dataframe(sub_disp, width="stretch", height=480)
                    st.download_button(
                        "📥 Descargar subcuentas (CSV)",
                        sub_disp.to_csv(index=False).encode("utf-8"),
                        "adjudicado_por_subcuenta_cgr.csv", "text/csv", key="dl_subcuentas_cgr",
                    )
                else:
                    st.info("No hay procedimientos con la confianza seleccionada.")


        # ── SUBTAB: ANOMALÍAS ──────────────────────────────────────────
        with subtab_anomalias:
            if subtab_anomalias.open:
                help_ui.term_row(["anomalia", "plazo_atipico", "duracion_proceso"])
                data_provenance.render("gasto_anomalias", scope_text=_filtered_scope_label)
                st.subheader("🚨 Procedimientos Estadísticamente Inusuales")
                st.caption(
                    "Procedimientos con montos o ciclos ≥2 desviaciones estándar de la media. "
                    "⚠️ **Nota:** Estadísticamente inusual no implica incumplimiento legal. "
                    "Contexto: consulte justificación (emergencia, especialización, complejidad)."
                )
                anual_anom = st.toggle("Mostrar montos anualizados", value=False, key="anual_anom")
                _mc_a = monto_col(anual_anom)
                _ml_a = monto_label(anual_anom)

                _amount_context = anomaly_rules.amount_context(proc_summary, _mc_a)

                if _amount_context is not None:
                    with_amounts = _amount_context.frame
                    mean_amt = _amount_context.mean
                    std_amt = _amount_context.std
                    threshold_high = _amount_context.threshold

                    amount_signals = anomaly_rules.flag_amounts(_amount_context, _mc_a)
                    with_amounts["anomalía"] = [anomaly_rules.legacy_text(s) for s in amount_signals]
                    with_amounts["_senales"] = amount_signals

                    anomalies = with_amounts[with_amounts["anomalía"] != ""].sort_values(_mc_a, ascending=False)

                    col_anom_kpi1, col_anom_kpi2, col_anom_kpi3 = st.columns(3)
                    col_anom_kpi1.metric("Anomalías detectadas", f"{len(anomalies):,}")
                    col_anom_kpi2.metric(
                        "Umbral global 2σ", fmt_crc(threshold_high),
                        help="Monto desde el cual una adjudicación se considera muy alta: el promedio más "
                             "dos veces la desviación típica (medida de cuánto varían normalmente los montos).",
                    )
                    col_anom_kpi3.metric("% del total", f"{len(anomalies)/len(with_amounts)*100:.1f}%")
                    if tab_gasto.open and subtab_anomalias.open:
                        _assistant_catalog.metric(
                            "anomalias_monto", "Anomalias detectadas", len(anomalies), "registros",
                            ("anomalias", "anomalies"), "SICOP / Anomalias de monto",
                            f"{_assistant_scope} Anualizado: {anual_anom}.",
                            "Reglas estadisticas existentes globales y por tipo; no demuestra incumplimiento.",
                        )
                        _assistant_catalog.metric(
                            "umbral_monto", "Umbral global de monto 2 sigma", threshold_high, "CRC",
                            ("umbral global", "threshold"), "SICOP / Anomalias de monto",
                            f"{_assistant_scope} Anualizado: {anual_anom}.",
                            "Media mas dos desviaciones estandar sobre montos positivos.",
                        )

                    reading_card.render_reading_card(
                        "monto_anomalies", "Adjudicaciones con montos fuera de lo habitual",
                        f"{len(anomalies):,}",
                        "Adjudicaciones con un monto mucho mayor o menor que el normal para su tipo. "
                        "Es una señal para revisar, no una prueba de irregularidad.",
                        help_ui.popover_text("anomalia"),
                        detail=f"{len(anomalies)/len(with_amounts)*100:.1f}% de {len(with_amounts):,} adjudicaciones con monto",
                        comparison=f"monto desde el cual se considera muy alto: {fmt_crc(threshold_high)}.",
                    )
                    with_amounts["es_anomalía"] = with_amounts["anomalía"] != ""
                    fig_anom = px.scatter(
                        with_amounts, x="fecha_adj", y=_mc_a,
                        color="es_anomalía",
                        color_discrete_map={True: "#e74c3c", False: "#95a5a6"},
                        hover_data=["número de procedimiento", "descripción", "proveedores"],
                        title=f"{'Monto Anualizado' if anual_anom else 'Monto'} por Procedimiento (anomalías en rojo)",
                        labels={"fecha_adj": "Fecha", _mc_a: _ml_a,
                                "es_anomalía": "Anomalía"},
                    )
                    fig_anom.add_hline(y=threshold_high, line_dash="dash", line_color="red")
                    fig_anom.add_hline(y=mean_amt, line_dash="dot", line_color="blue")
                    fig_anom.update_layout(height=500)
                    with st.expander("Ver gráfico: monto de cada adjudicación en el tiempo"):
                        st.plotly_chart(fig_anom, use_container_width=True)
                        st.caption(
                            "Cada punto es una adjudicación; los puntos rojos son las marcadas como fuera "
                            "de lo habitual. La línea roja discontinua señala el monto desde el cual se "
                            f"considera muy alto ({fmt_crc(threshold_high)}); la línea azul punteada es el "
                            f"monto promedio ({fmt_crc(mean_amt)}). Los datos están en la tabla de abajo."
                        )

                    if len(anomalies) > 0:
                        anom_disp = anomalies[[
                            "número de procedimiento", "descripción", "proveedores",
                            _mc_a, "tipo procedimiento", "fecha_adj",
                            "vigencia_dias", "anomalía",
                        ]].copy()
                        anom_disp.columns = ["Procedimiento", "Descripción", "Proveedor(es)",
                                             _ml_a, "Tipo", "Fecha",
                                             "Vigencia Contrato (días)", "Razón"]
                        anom_disp[_ml_a] = anom_disp[_ml_a].apply(fmt_crc)
                        anom_disp["Monto/Día (₡)"] = np.where(
                            anom_disp["Vigencia Contrato (días)"].notna() & (anom_disp["Vigencia Contrato (días)"] > 0),
                            anomalies[_mc_a] / anom_disp["Vigencia Contrato (días)"],
                            np.nan,
                        )
                        anom_disp["Monto/Día (₡)"] = anom_disp["Monto/Día (₡)"].apply(
                            lambda v: fmt_crc(v) if pd.notna(v) else "—"
                        )
                        anom_disp["Fecha"] = pd.to_datetime(anom_disp["Fecha"], errors="coerce").dt.strftime("%Y-%m-%d")
                        anom_disp.index = range(1, len(anom_disp) + 1)
                        _primary = [anomaly_explainer.primary_signal_columns(s) for s in anomalies["_senales"]]
                        anom_disp.insert(1, "Anomalía detectada", [p[0] for p in _primary])
                        anom_disp.insert(2, "Valor observado", [p[1] for p in _primary])
                        anom_disp.insert(3, "Referencia", [p[2] for p in _primary])
                        anom_selection = render_dataframe(
                            anom_disp, width="stretch", height=500, key="anomaly_table_monto",
                            on_select="rerun", selection_mode="single-row",
                            column_config={
                                **help_ui.column_help({
                                    "Razón": "anomalia", _ml_a: "monto_adjudicado",
                                    "Tipo": "tipo_procedimiento",
                                    "Vigencia Contrato (días)": "vigencia_contrato",
                                }),
                                "Anomalía detectada": st.column_config.TextColumn(
                                    help="Resumen de la primera condición detectada. "
                                         "Use «¿Por qué se marcó?» debajo para ver el detalle."),
                                "Referencia": st.column_config.TextColumn(
                                    help="Valor o rango con el que se comparó el valor observado."),
                            },
                        )
                        _anom_rows = anom_selection.selection.rows
                        anomaly_explainer.render_explainer(
                            "monto", anomalies, _mc_a, _open_procedure,
                            preselected=str(anom_disp.iloc[_anom_rows[0]]["Procedimiento"]) if _anom_rows else None,
                        )

                        csv_anom = anom_disp.to_csv(index=False).encode("utf-8")
                        st.download_button("📥 Descargar anomalías (CSV)", csv_anom,
                                           "anomalias_adjudicaciones.csv", "text/csv")
                    else:
                        st.info("No se detectaron anomalías con los filtros actuales.")
                else:
                    st.info("Datos insuficientes para detectar anomalías.")

                st.markdown("---")

                # ── ANOMALÍAS DE PLAZOS ──
                st.subheader("⏱️ Anomalías de Plazos")
                st.caption("Procedimientos cuya duración es estadísticamente atípica para su tipo")

                _duration_context = anomaly_rules.duration_context(proc_summary)

                if _duration_context is not None:
                    plazo_anom = _duration_context.frame
                    global_mean = _duration_context.mean
                    global_std = _duration_context.std

                    duration_signals = anomaly_rules.flag_durations(_duration_context)
                    plazo_anom["anomalía_plazo"] = [anomaly_rules.legacy_text(s) for s in duration_signals]
                    plazo_anom["_senales"] = duration_signals

                    plazo_anomalies = plazo_anom[plazo_anom["anomalía_plazo"] != ""].sort_values(
                        "plazo_proceso_dias", ascending=False
                    )

                    ak1, ak2, ak3 = st.columns(3)
                    ak1.metric("Anomalías de plazo detectadas", f"{len(plazo_anomalies):,}")
                    ak2.metric("Plazo promedio global", f"{global_mean:.0f} días")
                    ak3.metric(
                        "Umbral global 2σ", f"{global_mean + 2*global_std:.0f} días",
                        help="Duración desde la cual un proceso se considera muy largo: el promedio más "
                             "dos veces la desviación típica (medida de cuánto varían normalmente las duraciones).",
                    )
                    reading_card.render_reading_card(
                        "plazo_anomalies", "Procesos con duración atípica",
                        f"{len(plazo_anomalies):,}",
                        "Procesos cuya duración se encuentra fuera del rango esperado para su tipo.",
                        help_ui.popover_text("plazo_atipico"),
                        detail=f"{len(plazo_anomalies)/len(plazo_anom)*100:.1f}% de {len(plazo_anom):,} procesos con plazo conocido",
                        comparison=f"plazo promedio de todos los procesos: {global_mean:.0f} días.",
                    )

                    plazo_anom["es_anomalía_plazo"] = plazo_anom["anomalía_plazo"] != ""
                    fig_plazo_anom = px.scatter(
                        plazo_anom.dropna(subset=["monto_total_crc"]),
                        x="plazo_proceso_dias", y="monto_total_crc",
                        color="es_anomalía_plazo",
                        color_discrete_map={True: "#e74c3c", False: "#95a5a6"},
                        size="monto_total_crc",
                        hover_data=["número de procedimiento", "descripción", "tipo procedimiento",
                                    "ventana_ofertas_dias", "vigencia_dias"],
                        title="Plazo del Proceso vs Monto (anomalías de plazo en rojo)",
                        labels={"plazo_proceso_dias": "Plazo del Proceso (días)",
                                "monto_total_crc": "Monto (₡)",
                                "es_anomalía_plazo": "Anomalía"},
                    )
                    fig_plazo_anom.add_vline(
                        x=global_mean + 2 * global_std, line_dash="dash", line_color="red",
                    )
                    fig_plazo_anom.add_vline(
                        x=global_mean, line_dash="dot", line_color="blue",
                    )
                    fig_plazo_anom.update_layout(height=550)
                    fig_plazo_anom.update_traces(marker=dict(
                        sizemin=4, sizeref=2.*max(plazo_anom["monto_total_crc"].max(), 1)/(40.**2),
                    ))
                    with st.expander("Ver gráfico: plazo y monto de cada proceso"):
                        st.plotly_chart(fig_plazo_anom, use_container_width=True)
                        if plazo_anom["monto_total_crc"].isna().any():
                            st.caption(
                                f"{plazo_anom['monto_total_crc'].isna().sum():,} procesos sin monto "
                                "no se ubican en este gráfico; permanecen en la tabla de duración."
                            )
                        st.caption(
                            "Cada punto es un proceso: más a la derecha, más días de duración; más arriba, "
                            "mayor monto. Los puntos rojos son los de duración atípica. La línea roja "
                            f"discontinua señala {global_mean + 2*global_std:.0f} días, a partir de lo cual "
                            f"la duración se considera muy larga; la línea azul punteada es el promedio "
                            f"({global_mean:.0f} días). Los datos están en la tabla de abajo."
                        )

                    fig_box_plazo = px.box(
                        plazo_anom, x="tipo procedimiento", y="plazo_proceso_dias",
                        color="tipo procedimiento",
                        points="outliers",
                        title="Duración habitual por tipo de procedimiento (días)",
                        labels={"tipo procedimiento": "", "plazo_proceso_dias": "Días"},
                    )
                    fig_box_plazo.update_layout(height=400, showlegend=False, xaxis_tickangle=-30)
                    with st.expander("Ver gráfico: duración habitual por tipo de procedimiento"):
                        st.plotly_chart(fig_box_plazo, use_container_width=True)
                        st.caption(
                            "Para cada tipo, la caja cubre la mitad central de los procesos y la línea "
                            "dentro de la caja marca el valor del medio. Los puntos sueltos son procesos "
                            "mucho más largos o cortos que el resto de su tipo."
                        )

                    fast_track = plazo_anom[
                        (plazo_anom["plazo_proceso_dias"] <= 7) & (plazo_anom["monto_total_crc"] > 0)
                    ].sort_values("monto_total_crc", ascending=False)

                    if len(fast_track) > 0:
                        st.markdown("---")
                        st.subheader("⚡ Adjudicaciones Rápidas (≤ 7 días)")
                        st.caption(f"{len(fast_track)} procedimientos adjudicados en 7 días o menos")

                        fast_disp = fast_track[[
                            "número de procedimiento", "descripción", "tipo procedimiento",
                            "plazo_proceso_dias", "ventana_ofertas_dias", "monto_total_crc",
                            "proveedores",
                        ]].head(30).copy()
                        fast_disp.columns = ["Procedimiento", "Descripción", "Tipo",
                                             "Plazo (días)", "Plazo publicación–cierre (días)",
                                             "Monto (₡)", "Proveedor(es)"]
                        fast_disp["Monto (₡)"] = fast_disp["Monto (₡)"].apply(fmt_crc)
                        fast_disp.index = range(1, len(fast_disp) + 1)
                        render_dataframe(
                            fast_disp, width="stretch", height=400,
                            column_config=help_ui.column_help({
                                "Plazo (días)": "duracion_proceso",
                                "Plazo publicación–cierre (días)": "ventana_ofertas",
                                "Monto (₡)": "monto_adjudicado", "Tipo": "tipo_procedimiento",
                            }),
                        )

                    if len(plazo_anomalies) > 0:
                        st.markdown("---")
                        pa_disp = plazo_anomalies[[
                            "número de procedimiento", "descripción", "tipo procedimiento",
                            "plazo_proceso_dias", "ventana_ofertas_dias", "vigencia_dias",
                            "monto_total_crc", "anomalía_plazo",
                        ]].copy()
                        pa_disp.columns = ["Procedimiento", "Descripción", "Tipo",
                                           "Plazo Proceso (días)", "Plazo publicación–cierre (días)",
                                           "Vigencia (días)", "Monto (₡)", "Razón"]
                        pa_disp["Monto (₡)"] = pa_disp["Monto (₡)"].apply(fmt_crc)
                        pa_disp.index = range(1, len(pa_disp) + 1)
                        _primary_pa = [anomaly_explainer.primary_signal_columns(s) for s in plazo_anomalies["_senales"]]
                        pa_disp.insert(1, "Anomalía detectada", [p[0] for p in _primary_pa])
                        pa_disp.insert(2, "Valor observado", [p[1] for p in _primary_pa])
                        pa_disp.insert(3, "Referencia", [p[2] for p in _primary_pa])
                        pa_disp.insert(4, "Clasificación del plazo", pa_disp["Procedimiento"].astype(str).map(
                            _duration_review.set_index("número de procedimiento")["plazo_etiqueta"]))
                        pa_selection = render_dataframe(
                            pa_disp, width="stretch", height=500, key="anomaly_table_plazo",
                            on_select="rerun", selection_mode="single-row",
                            column_config={
                                **help_ui.column_help({
                                    "Plazo Proceso (días)": "duracion_proceso",
                                    "Plazo publicación–cierre (días)": "ventana_ofertas",
                                    "Vigencia (días)": "vigencia_contrato",
                                    "Monto (₡)": "monto_adjudicado", "Tipo": "tipo_procedimiento",
                                    "Razón": "plazo_atipico",
                                    "Clasificación del plazo": "clasificacion_plazo",
                                }),
                                "Anomalía detectada": st.column_config.TextColumn(
                                    help="Resumen de la primera condición detectada. "
                                         "Use «¿Por qué se marcó?» debajo para ver el detalle."),
                                "Referencia": st.column_config.TextColumn(
                                    help="Valor o rango con el que se comparó el valor observado."),
                            },
                        )
                        _pa_rows = pa_selection.selection.rows
                        anomaly_explainer.render_explainer(
                            "plazo", plazo_anomalies, "monto_total_crc", _open_procedure,
                            preselected=str(pa_disp.iloc[_pa_rows[0]]["Procedimiento"]) if _pa_rows else None,
                        )

                        csv_pa = pa_disp.to_csv(index=False).encode("utf-8")
                        st.download_button("📥 Descargar anomalías de plazo (CSV)", csv_pa,
                                           "anomalias_plazos.csv", "text/csv")
                else:
                    st.info("Datos insuficientes de plazos para detectar anomalías.")

                st.markdown("---")

                # ── CONCENTRACIÓN DE PROVEEDORES POR CATEGORÍA ──
                st.subheader("🏢 Concentración Anómala de Proveedores por Categoría")
                st.caption("Categorías donde un solo proveedor acapara una proporción desproporcionada del monto")

                op_cat = op_filtered[
                    (op_filtered["monto_crc"] > 0) & op_filtered["categoría"].notna()
                    & (op_filtered["categoría"] != "Sin categoría")
                ].copy()

                if len(op_cat) >= 20:
                    cat_totals = op_cat.groupby("categoría").agg(
                        monto_cat=("monto_crc", sum_available),
                        n_proveedores=("cédula proveedor", "nunique"),
                        n_contratos=("número procedimiento", "nunique"),
                    ).reset_index()
                    cat_totals = cat_totals[cat_totals["monto_cat"] > 0]

                    prov_cat = op_cat.groupby(["categoría", "cédula proveedor", "nombre proveedor"]).agg(
                        monto_prov=("monto_crc", sum_available),
                        n_contratos_prov=("número procedimiento", "nunique"),
                    ).reset_index()
                    idx_top = prov_cat.groupby("categoría")["monto_prov"].idxmax()
                    top_prov = prov_cat.loc[idx_top]

                    conc = cat_totals.merge(
                        top_prov[["categoría", "nombre proveedor", "cédula proveedor",
                                   "monto_prov", "n_contratos_prov"]],
                        on="categoría", how="left",
                    )
                    conc["pct_concentración"] = (conc["monto_prov"] / conc["monto_cat"] * 100).round(1)

                    def calc_hhi(grp):
                        shares = grp["monto_crc"] / grp["monto_crc"].sum(min_count=1) * 100
                        return (shares ** 2).sum()
                    hhi_cat = op_cat.groupby("categoría").apply(calc_hhi, include_groups=False).reset_index()
                    hhi_cat.columns = ["categoría", "hhi"]
                    conc = conc.merge(hhi_cat, on="categoría", how="left")

                    conc["es_anomalía"] = (
                        (conc["pct_concentración"] > 60) |
                        (conc["hhi"] > 4000) |
                        ((conc["n_proveedores"] == 1) & (conc["n_contratos"] >= 3))
                    )
                    conc = conc.sort_values("pct_concentración", ascending=False)

                    anomalías_conc = conc[conc["es_anomalía"]]
                    n_anom_conc = len(anomalías_conc)
                    avg_conc = conc["pct_concentración"].mean()
                    max_conc = conc["pct_concentración"].max()

                    ck1, ck2, ck3 = st.columns(3)
                    ck1.metric("Categorías con concentración anómala", f"{n_anom_conc}")
                    ck2.metric("Concentración promedio del top proveedor", f"{avg_conc:.1f}%")
                    ck3.metric("Mayor concentración", f"{max_conc:.1f}%")

                    fig_conc_bar = px.bar(
                        conc.sort_values("pct_concentración", ascending=True),
                        x="pct_concentración", y="categoría",
                        color="es_anomalía",
                        color_discrete_map={True: "#e74c3c", False: "#3498db"},
                        hover_data=["nombre proveedor", "monto_prov", "monto_cat",
                                    "n_proveedores", "hhi"],
                        title="% del Monto Concentrado en el Proveedor Principal (por Categoría)",
                        labels={"pct_concentración": "Concentración (%)",
                                "categoría": "",
                                "es_anomalía": "Anomalía",
                                "nombre proveedor": "Proveedor principal",
                                "monto_prov": "Monto proveedor (₡)",
                                "monto_cat": "Monto categoría (₡)",
                                "n_proveedores": "# Proveedores",
                                "hhi": "HHI"},
                        orientation="h",
                    )
                    fig_conc_bar.add_vline(x=60, line_dash="dash", line_color="red",
                                           annotation_text="Umbral 60%")
                    fig_conc_bar.update_layout(height=max(400, len(conc) * 35), showlegend=True)
                    st.plotly_chart(fig_conc_bar, use_container_width=True)

                    fig_hhi = px.scatter(
                        conc, x="n_proveedores", y="hhi",
                        size="monto_cat", color="es_anomalía",
                        color_discrete_map={True: "#e74c3c", False: "#95a5a6"},
                        hover_data=["categoría", "nombre proveedor", "pct_concentración"],
                        title="Índice HHI vs Número de Proveedores por Categoría",
                        labels={"n_proveedores": "# Proveedores en la Categoría",
                                "hhi": "Índice HHI",
                                "monto_cat": "Monto Total (₡)",
                                "es_anomalía": "Anomalía"},
                    )
                    fig_hhi.add_hline(y=4000, line_dash="dash", line_color="red",
                                      annotation_text="HHI > 4000: Alta concentración")
                    fig_hhi.add_hline(y=2500, line_dash="dot", line_color="orange",
                                      annotation_text="HHI > 2500: Moderada")
                    fig_hhi.update_layout(height=500)
                    fig_hhi.update_traces(marker=dict(sizemin=6,
                                          sizeref=2.*max(conc["monto_cat"])/(40.**2)))
                    st.plotly_chart(fig_hhi, use_container_width=True)

                    if n_anom_conc > 0:
                        st.markdown("#### Detalle de Categorías con Concentración Anómala")
                        conc_disp = anomalías_conc[[
                            "categoría", "nombre proveedor", "pct_concentración",
                            "monto_prov", "monto_cat", "n_proveedores", "n_contratos",
                            "n_contratos_prov", "hhi",
                        ]].copy()
                        conc_disp.columns = [
                            "Categoría", "Proveedor Principal", "Concentración (%)",
                            "Monto Proveedor (₡)", "Monto Categoría (₡)",
                            "# Proveedores", "# Contratos Total",
                            "# Contratos Proveedor", "HHI",
                        ]
                        conc_disp["Monto Proveedor (₡)"] = conc_disp["Monto Proveedor (₡)"].apply(fmt_crc)
                        conc_disp["Monto Categoría (₡)"] = conc_disp["Monto Categoría (₡)"].apply(fmt_crc)
                        conc_disp["HHI"] = conc_disp["HHI"].round(0).astype(int)
                        conc_disp.index = range(1, len(conc_disp) + 1)
                        render_dataframe(conc_disp, width="stretch", height=400)

                        csv_conc = conc_disp.to_csv(index=False).encode("utf-8")
                        st.download_button("📥 Descargar concentración anómala (CSV)", csv_conc,
                                           "concentracion_anomala_categorias.csv", "text/csv")
                else:
                    st.info("Datos insuficientes para analizar concentración por categoría.")



        # ── SUBTAB: PROVEEDORES ─────────────────────────────────────────
        with subtab_oferentes:
            if subtab_oferentes.open:
                provider_award_index = load_provider_award_index(
                    (data_files_version("*_adjudicatarios.parquet"), PREPARATION_VERSION)
                )
                provider_updates = {
                    "registry": f"{_prov_infos['proveedores'].updated:%d/%m/%Y}" if _prov_infos["proveedores"].updated else None,
                    "awards": f"{_prov_infos['adjudicatarios'].updated:%d/%m/%Y}" if _prov_infos["adjudicatarios"].updated else None,
                }
                op_ofer = provider_filtered.copy()
                op_ofer["nombre proveedor"] = op_ofer["nombre proveedor"].fillna(op_ofer["cédula proveedor"])
                op_ofer["categoría"] = op_ofer["categoría"].fillna("Sin categoría")
                for provider_col in ["tipo proveedor", "tamaño proveedor", "provincia"]:
                    op_ofer[provider_col] = op_ofer[provider_col].fillna(provider_profile.UNIDENTIFIED)

                provider_candidates = provider_profile.attach(tables["adjudicatarios"], provider_registry)
                provider_candidates["nombre proveedor"] = provider_candidates["cédula proveedor"].map(
                    _provider_names
                ).combine_first(provider_candidates["nombre proveedor"])
                kind_choices = provider_profile.kind_options(provider_candidates)
                st.session_state["prov_filter_kinds"] = [
                    kind for kind in st.session_state.get("prov_filter_kinds", []) if kind in kind_choices
                ]
                with st.container(key="prov_filters"):
                    st.subheader("Buscar proveedores")
                    prov_text = st.text_input(
                        "Buscar proveedor", key="prov_filter_text",
                        placeholder="Nombre o cédula jurídica", on_change=provider_search.request_search,
                        help="Escriba el nombre o la cédula y pulse Enter o Buscar proveedores.",
                    )
                    filter_kind_col, filter_action_col = st.columns([3, 2], vertical_alignment="bottom")
                    sel_kinds = filter_kind_col.multiselect(
                        "Naturaleza jurídica", kind_choices, key="prov_filter_kinds",
                        placeholder="Todas", help=help_ui.tooltip("tipo_proveedor"),
                        on_change=provider_search.request_search,
                    )
                    filter_action_col.button(
                        "Buscar proveedores", key="prov_search_submit", on_click=provider_search.request_search,
                    )
                    filter_chips = provider_profile.active_filter_text(sel_kinds, prov_text)
                    if filter_chips:
                        st.markdown(
                            '<p class="obs-filter-summary" role="status">Filtros activos: '
                            + "".join(f'<span class="obs-filter-chip">{escape(chip)}</span>' for chip in filter_chips)
                            + "</p>", unsafe_allow_html=True,
                        )
                        st.button(
                            "Limpiar filtros de proveedores", key="prov_filters_clear",
                            on_click=_clear_provider_filters,
                        )
                help_ui.term_row(["proveedor_adjudicado", "tipo_proveedor", "oferente"])
                data_provenance.render("gasto_proveedores", scope_text=_filtered_scope_label)
                _provider_scope = replace(
                    _scope_sicop,
                    filters=(*_scope_sicop.filters, ("Buscar proveedor", prov_text or "Sin búsqueda"),
                             ("Naturaleza jurídica", ", ".join(sel_kinds) or "Todas")),
                    note=_scope_sicop.note + " La búsqueda identifica proveedores del registro institucional; "
                    "el período y los filtros SICOP delimitan sus adjudicaciones, no su existencia.",
                )
                analytical_context.activate(_provider_scope, bar=True)
                _analysis_bar_content.html(analytical_context.bar_html(_provider_scope, _saved_scope_filters))
                provider_results_area = st.container(key="provider_search_results")
                provider_detail_area = st.container(key="provider_search_detail")
                with provider_results_area:
                    provider_search.heading()
                market_ofer = op_ofer.copy()
                op_ofer = provider_profile.filter_providers(op_ofer, sel_kinds, prov_text)
                try:
                    with provider_results_area, st.spinner("Buscando proveedores y sus adjudicaciones…"):
                        from data_availability import DataAvailability, render_status, source_missing_state

                        for history_source in ("_source_adjudicatarios", "adjudicaciones"):
                            availability = source_missing_state(tables.get(history_source))
                            if availability in (DataAvailability.UNKNOWN, DataAvailability.QUERY_ERROR):
                                render_status(availability, detail="No se puede verificar el total de adjudicaciones.")
                                st.button("Reintentar carga de adjudicaciones", key="provider_awards_retry")
                                st.stop()
                        history_universe = provider_history.build_awards(
                            tables["adjudicatarios"], enriched_all, cedula,
                        )
                        market_history = _apply_filters(history_universe)
                        history_scope = market_history.merge(
                            op_ofer.groupby(
                                ["número de procedimiento", "cédula proveedor"], as_index=False, dropna=False,
                            ).agg(monto_crc=("monto_crc", sum_available)),
                            on=["número de procedimiento", "cédula proveedor"], how="inner",
                            validate="one_to_one",
                        )
                except (KeyError, ValueError, TypeError) as exc:
                    from data_availability import DataAvailability, log_status, render_status

                    logger.error("Provider award query unavailable (%s)", type(exc).__name__)
                    log_status(DataAvailability.QUERY_ERROR, source="adjudicatarios/adjudicaciones",
                               field="history", identifiers={"institution": cedula},
                               error_type=type(exc).__name__, logger=logger)
                    with provider_results_area:
                        render_status(DataAvailability.QUERY_ERROR,
                                      detail="No se puede verificar el total. Sus filtros se conservan.")
                        st.button("Reintentar carga de adjudicaciones", key="provider_awards_retry")
                    st.stop()
                history_scope["institución compradora"] = sel_inst
                history_scope["moneda"] = pd.Series(
                    "CRC", index=history_scope.index, dtype="string",
                ).where(history_scope["monto_crc"].notna())
                reference_count = len(
                    op_ofer[["número de procedimiento", "cédula proveedor"]].drop_duplicates()
                ) - len(history_scope)
                op_ofer = op_ofer.merge(
                    history_scope[["número de procedimiento", "cédula proveedor"]],
                    on=["número de procedimiento", "cédula proveedor"], how="inner",
                    validate="many_to_one",
                )
                market_ofer = market_ofer.merge(
                    market_history[["número de procedimiento", "cédula proveedor"]],
                    on=["número de procedimiento", "cédula proveedor"], how="inner",
                    validate="many_to_one",
                )
                provider_candidates = provider_profile.filter_providers(
                    provider_candidates, sel_kinds, prov_text,
                )
                st.caption(
                    f"Adjudicaciones únicas encontradas con estos filtros: {len(history_scope):,}. "
                    f"Relaciones solo contractuales o sin adjudicatario identificable no contabilizadas: "
                    f"{reference_count:,}. No se exige contrato ni orden de pedido para contar una adjudicación publicada."
                )
                if op_ofer.empty:
                    st.caption(
                        "No hay adjudicaciones publicadas con los filtros activos. "
                        "Los proveedores conocidos pueden consultarse con cero adjudicaciones en este período."
                    )

                market_agg = (
                    market_ofer.groupby(["cédula proveedor", "nombre proveedor", "tipo proveedor",
                                     "tipo proveedor (SICOP)", "tamaño proveedor", "provincia", "cantón"], dropna=False)
                    .agg(
                        monto_total=("monto_crc", sum_available),
                        n_adjudicaciones=("número procedimiento", "nunique"),
                        n_procedimientos=("número procedimiento", "nunique"),
                        n_categorias=("categoría", "nunique"),
                    )
                    .reset_index()
                    .sort_values("monto_total", ascending=False)
                )

                market_cat = (
                    market_ofer.groupby(["nombre proveedor", "cédula proveedor", "categoría"], dropna=False)
                    .agg(monto=("monto_crc", sum_available), adjudicaciones=("número procedimiento", "nunique"),
                         procedimientos=("número procedimiento", "nunique"))
                    .reset_index()
                    .sort_values("monto", ascending=False)
                )
                prov_agg = provider_profile.filter_providers(market_agg, sel_kinds, prov_text)
                prov_cat = market_cat[market_cat["cédula proveedor"].isin(prov_agg["cédula proveedor"])]
                with provider_results_area:
                    sel_provider, provider_options = provider_search.render_results(
                        provider_candidates, prov_agg,
                        (cedula, tuple(sorted(sel_years)), tuple(sorted(sel_tipos)), tuple(sorted(sel_categorias)),
                         tuple(sorted(sel_kinds)), prov_text, include_unknown),
                    )

                _market_scope = replace(
                    _scope_sicop,
                    note=_scope_sicop.note + " Mercado institucional: la búsqueda, naturaleza jurídica "
                    "y selección de proveedor no se aplican a estos gráficos.",
                )
                analytical_context.activate(_market_scope)
                with st.container(border=True, key="provider_market_heading"):
                    st.subheader("Panorama del mercado · todos los proveedores")
                    st.caption(_filtered_scope_label)
                    st.markdown(
                        "Los tres gráficos siguientes comparan el mercado de la institución con los "
                        "filtros principales de año, tipo y categoría. **La búsqueda, naturaleza jurídica "
                        "y selección de proveedor no los filtran.** No representan todo el mercado nacional."
                    )
                total_ofer = market_agg["cédula proveedor"].nunique()
                total_gasto = market_agg["monto_total"].sum(min_count=1)
                avg_gasto = market_agg["monto_total"].mean() if len(market_agg) else None
                cats_activas = market_ofer["categoría"].nunique()

                st.caption(
                    f"Mercado institucional · **{total_ofer:,}** proveedores · **{cats_activas}** categorías · "
                    "Los montos reconciliados provienen del subtotal asignado a cada adjudicatario en el acto final de SICOP; "
                    "para archivos aún no enriquecidos, el total solo se atribuye cuando existe un único proveedor."
                )
                st.markdown("---")

                ok1, ok2, ok3, ok4 = st.columns(4)
                ok1.metric("Proveedores", f"{total_ofer:,}")
                ok2.metric("Gasto Total (₡)", fmt_crc(total_gasto))
                ok3.metric("Gasto Promedio / Proveedor", fmt_crc(avg_gasto))
                ok4.metric("Categorías Activas", f"{cats_activas}")
                st.markdown("---")

                # ── 1. TREEMAP ──
                st.subheader("🗺️ Gasto por Proveedor y Categoría")
                st.caption("Mapa de calor del gasto distribuido entre proveedores y categorías de producto")
                treemap_data = market_cat[market_cat["monto"] > 0].copy()
                treemap_top = treemap_data.sort_values("monto", ascending=False).head(100)

                fig_tree = px.treemap(
                    treemap_top, path=["categoría", "nombre proveedor"], values="monto",
                    title="Mercado · Distribución del gasto: Categoría → Proveedor (Top 100 combinaciones)",
                    color="monto", color_continuous_scale="YlOrRd",
                )
                fig_tree.update_layout(height=600)
                st.plotly_chart(fig_tree, use_container_width=True)
                st.markdown("---")

                # ── 2. TOP PROVEEDORES POR CATEGORÍA ──
                st.subheader("🏅 Top Proveedores por Categoría")
                st.caption("Los 5 proveedores con mayor monto adjudicado en cada categoría de producto")
                cat_totals = market_cat.groupby("categoría")["monto"].sum(min_count=1).reset_index()
                cat_totals.columns = ["categoría", "monto_cat_total"]
                prov_cat_pct = market_cat.merge(cat_totals, on="categoría")
                prov_cat_pct["pct_cat"] = (prov_cat_pct["monto"] / prov_cat_pct["monto_cat_total"] * 100).round(1)

                top_per_cat = (
                    prov_cat_pct.sort_values(["categoría", "monto"], ascending=[True, False])
                    .groupby("categoría").head(5)
                )

                facet_rows = (top_per_cat["categoría"].nunique() + 2) // 3
                facet_label_lines = max(
                    (wrap_chart_label(str(name), 20).count("<br>") + 1
                     for name in top_per_cat["nombre proveedor"]),
                    default=1,
                )
                facet_height = max(520, facet_rows * (facet_label_lines * 16 * 5 + 64) + 120)
                fig_top_cat = px.bar(
                    top_per_cat, x="monto", y="nombre proveedor", color="categoría",
                    facet_col="categoría", facet_col_wrap=3, orientation="h",
                    facet_col_spacing=0.16,
                    facet_row_spacing=min(0.04, 64 / max(facet_height - 200, 1)),
                    title="Mercado · Top 5 Proveedores por Categoría",
                    labels={"monto": "Monto (₡)", "nombre proveedor": ""},
                )
                fig_top_cat.update_layout(
                    height=facet_height,
                    showlegend=False,
                )
                fig_top_cat.for_each_yaxis(
                    lambda y: y.update(categoryorder="total ascending", matches=None, showticklabels=True)
                )
                fig_top_cat.for_each_annotation(
                    lambda a: a.update(text=wrap_chart_label(a.text.split("=")[-1], 20))
                )
                st.caption("En pantallas pequeñas, desplaza horizontalmente el gráfico para consultar todas las categorías.")
                with st.container(key="provider_category_plot"):
                    st.plotly_chart(fig_top_cat, width=1100)
                st.markdown("---")

                # ── 3. CONCENTRACIÓN POR CATEGORÍA ──
                st.subheader("📊 Concentración del Gasto por Categoría")
                st.caption("Porcentaje del gasto de cada categoría controlado por el Top 1 y Top 3 proveedores")
                st.caption(
                    "Top 1: participación del proveedor principal. Top 3: participación conjunta de los "
                    "tres principales (incluye al Top 1; no se suman ambos porcentajes). "
                    "El denominador es el gasto de todos los proveedores de esa categoría con los filtros principales."
                )

                conc_rows = []
                for cat, grp in market_cat.groupby("categoría"):
                    grp_sorted = grp.sort_values("monto", ascending=False)
                    cat_total = grp_sorted["monto"].sum(min_count=1)
                    if cat_total == 0:
                        continue
                    top1 = grp_sorted.head(1)["monto"].sum(min_count=1) / cat_total * 100
                    top3 = grp_sorted.head(3)["monto"].sum(min_count=1) / cat_total * 100
                    n_ofer = len(grp_sorted)
                    lider = grp_sorted.iloc[0]["nombre proveedor"]
                    conc_rows.append({
                        "Categoría": cat, "Gasto Total": cat_total,
                        "Top 1 (%)": round(top1, 1), "Top 3 (%)": round(top3, 1),
                        "# Proveedores": n_ofer, "Líder": lider,
                    })

                conc_df = pd.DataFrame(conc_rows)
                if conc_df.empty:
                    st.info("No hay datos de proveedores suficientes para calcular concentración por categoría.")
                else:
                    conc_df = conc_df.sort_values("Gasto Total", ascending=False)
                    conc_disp = conc_df.copy()
                    conc_disp["Gasto Total"] = conc_disp["Gasto Total"].apply(fmt_crc)
                    conc_disp.index = range(1, len(conc_disp) + 1)
                    render_dataframe(conc_disp, width="stretch", hide_index=True)

                st.markdown("---")

                # ── 4. MULTI-CATEGORÍA ──
                st.subheader("🔗 Proveedores Multi-Categoría")
                st.caption("Proveedores que participan en múltiples categorías de gasto")

                multi_cat = market_agg[market_agg["n_categorias"] >= 2].sort_values(
                    "n_categorias", ascending=False
                ).head(30).copy()

                if len(multi_cat) > 0:
                    fig_multi = px.scatter(
                        multi_cat, x="n_categorias", y="monto_total",
                        size="n_procedimientos", color="tipo proveedor",
                        hover_data=["nombre proveedor", "provincia"],
                        title="Mercado · Proveedores por # de categorías vs monto total",
                        labels={"n_categorias": "Categorías", "monto_total": "Monto Total (₡)",
                                "n_procedimientos": "Procedimientos"},
                    )
                    fig_multi.update_layout(height=500)
                    st.plotly_chart(fig_multi, use_container_width=True)

                    multi_tbl = multi_cat[["nombre proveedor", "tipo proveedor", "cédula proveedor",
                                            "n_categorias", "n_procedimientos", "monto_total",
                                            "tamaño proveedor"]].copy()
                    multi_tbl.columns = ["Proveedor", "Naturaleza jurídica", "Cédula", "Categorías",
                                          "Procedimientos", "Monto Total (₡)", "Tamaño"]
                    multi_tbl["Monto Total (₡)"] = multi_tbl["Monto Total (₡)"].apply(fmt_crc)
                    multi_tbl.index = range(1, len(multi_tbl) + 1)
                    render_dataframe(
                        multi_tbl, width="stretch",
                        column_config=_provider_column_help(multi_tbl),
                    )
                else:
                    st.info("No hay proveedores que participen en múltiples categorías con los filtros actuales.")

                st.markdown("---")

                analytical_context.activate(_provider_scope)
                with provider_detail_area:
                    if sel_provider is not None:
                        selected_id = str(provider_options.at[sel_provider, "cédula proveedor"])
                        sel_ofer = display_text(provider_options.at[sel_provider, "nombre proveedor"])
                        analytical_context.activate(replace(
                            _provider_scope,
                            filters=(*_provider_scope.filters, ("Proveedor seleccionado", f"{sel_ofer} · {selected_id}")),
                            note=_provider_scope.note + " Solo este proveedor; no es el mercado institucional.",
                        ))
                        provider_search.detail_heading(selected_id, sel_ofer)
                        selected_history = provider_history.for_provider(history_scope, selected_id)
                        selected_rows = prov_agg[prov_agg["cédula proveedor"].eq(selected_id)]
                        if selected_rows.empty:
                            selected_rows = provider_options.loc[[sel_provider]].copy()
                            selected_rows["n_adjudicaciones"] = len(selected_history)
                            selected_rows["n_procedimientos"] = selected_history["número de procedimiento"].nunique()
                            selected_rows["monto_total"] = None
                        for _, selected_row in selected_rows.iterrows():
                            profile_fields = provider_profile.profile_items(
                                selected_row.to_dict(),
                                provider_profile.registry_row(provider_registry, selected_row["cédula proveedor"]),
                                provider_profile.related_municipalities(
                                    provider_award_index, selected_row["cédula proveedor"], MUNICIPALITY_NAMES,
                                ),
                                provider_updates["registry"], provider_updates["awards"],
                            )
                            st.markdown(
                                procedure_detail.items_html(
                                    "Ficha del proveedor",
                                    profile_fields,
                                ),
                                unsafe_allow_html=True,
                            )
                            data_reporting.render(
                                data_reporting.capture_context(
                                    "proveedor", {"supplier": selected_id, "institution": cedula},
                                    source="SICOP (adjudicatarios y registro de proveedores)",
                                ),
                                tuple(data_reporting.Field(item.label, display_text(item.value), item.source)
                                      for item in profile_fields),
                                key=f"proveedor_{selected_id}",
                            )
                        history_period = ", ".join(map(str, sorted(sel_years))) or "Todos los años disponibles"
                        history_filters = (
                            f"Tipos: {', '.join(sel_tipos) or 'todos'} · "
                            f"Categorías: {', '.join(sel_categorias) or 'todas'} · "
                            f"Naturaleza jurídica: {', '.join(sel_kinds) or 'todas'} · "
                            f"Búsqueda: {prov_text or 'sin restricción'} · "
                            f"Sin fecha o dimensión: {'incluidos' if include_unknown else 'excluidos'}"
                        )
                        provider_history.render_history(
                            selected_history,
                            (cedula, sel_provider, tuple(sorted(sel_years)), tuple(sorted(sel_tipos)),
                             tuple(sorted(sel_categorias)), tuple(sorted(sel_kinds)), prov_text, include_unknown),
                            f"Institución: {sel_inst} · Período: {history_period} (fecha de adjudicación en firme). "
                            f"Estados: todas las etapas con adjudicación publicada. {history_filters}. "
                            f"Registros sin fecha incluidos explícitamente: {selected_history['fecha_adj'].isna().sum():,}. "
                            "El selector ofrece todos los proveedores identificados en los archivos institucionales, "
                            "aunque no tengan adjudicaciones en el período seleccionado.",
                            _open_procedure,
                            source_rows=tables.get("_source_adjudicatarios"),
                            provider_id=selected_id,
                            provider_name=sel_ofer, open_contracts=_open_provider_contracts,
                        )
                        ofer_data = prov_cat[prov_cat["cédula proveedor"].eq(selected_id)].copy()
                        ofer_total = ofer_data["monto"].sum(min_count=1)

                        st.subheader("Resultados del proveedor seleccionado")
                        st.caption(
                            f"Solo {sel_ofer} · Cédula: {selected_id} · {_filtered_scope_label}. "
                            "Esta distribución no es un indicador de concentración del mercado."
                        )
                        do1, do2, do3 = st.columns(3)
                        do1.metric("Monto Total", fmt_crc(ofer_total))
                        do2.metric("Categorías", f"{ofer_data['categoría'].nunique()}")
                        do3.metric("Procedimientos", f"{selected_history['número de procedimiento'].nunique():,}")
                        if tab_gasto.open and subtab_oferentes.open:
                            _assistant_catalog.metric(
                                "proveedor_seleccionado_monto", "Monto del proveedor seleccionado",
                                ofer_total, "CRC",
                                ("monto del proveedor seleccionado", "selected supplier amount"),
                                "SICOP / Detalle por Proveedor",
                                f"{_assistant_scope} Proveedor seleccionado: {sel_ofer}.",
                                "Total existente del detalle del proveedor; no es el gasto general.",
                            )
                            _assistant_catalog.chart(
                                "proveedor_categorias", "Categorias del proveedor seleccionado",
                                ofer_data, "categoría", "monto",
                                ("monto", "gasto", "amount", "spending"),
                                ("categoria", "categorias", "category", "categories"), "CRC",
                                "SICOP / Distribucion del gasto del proveedor",
                                f"{_assistant_scope} Solo {sel_ofer}; suma de subtotales ya reconciliados.",
                            )

                        col_ofer_pie, col_ofer_tbl = st.columns([3, 2])
                        with col_ofer_pie:
                            fig_ofer = px.pie(
                                ofer_data, names="categoría", values="monto",
                                title=f"Distribución del gasto — {sel_ofer[:50]}",
                            )
                            st.plotly_chart(fig_ofer, use_container_width=True)
                        with col_ofer_tbl:
                            ofer_disp = ofer_data[["categoría", "monto", "adjudicaciones", "procedimientos"]].copy()
                            ofer_disp["pct"] = (ofer_disp["monto"] / ofer_disp["monto"].sum(min_count=1) * 100).round(1)
                            ofer_disp.columns = ["Categoría", "Monto (₡)", "Adjudicaciones", "Procedimientos", "% del Total"]
                            ofer_disp = ofer_disp.sort_values("Monto (₡)", ascending=False)
                            ofer_disp["Monto (₡)"] = ofer_disp["Monto (₡)"].apply(fmt_crc)
                            ofer_disp.index = range(1, len(ofer_disp) + 1)
                            render_dataframe(ofer_disp, width="stretch", hide_index=True)

                analytical_context.activate(_provider_scope)
                st.markdown("---")

                # ── Full provider table ──
                st.subheader("📋 Tabla Completa de Proveedores")
                ofer_full = prov_agg[["nombre proveedor", "tipo proveedor", "cédula proveedor",
                                       "monto_total", "n_adjudicaciones", "n_procedimientos",
                                       "n_categorias", "tamaño proveedor", "provincia", "cantón"]].copy()
                ofer_full.columns = ["Proveedor", "Naturaleza jurídica", "Cédula", "Monto Total (₡)",
                                      "Adjudicaciones", "Procedimientos", "Categorías", "Tamaño",
                                      "Provincia", "Cantón"]
                ofer_full["Monto Total (₡)"] = ofer_full["Monto Total (₡)"].apply(fmt_crc)
                ofer_full.index = range(1, len(ofer_full) + 1)
                render_dataframe(
                    ofer_full, width="stretch", height=600,
                    column_config=_provider_column_help(ofer_full),
                )
                st.caption(
                    "Naturaleza jurídica, tamaño y ubicación provienen del registro de proveedores de SICOP "
                    f"(actualizado el {provider_updates['registry'] or 'fecha no disponible'}). "
                    "«No identificado» significa que el proveedor no aparece en ese registro o no trae el dato; "
                    "no se deduce del nombre."
                )

                csv_ofer = prov_agg.to_csv(index=False).encode("utf-8")
                st.download_button("📥 Descargar proveedores (CSV)", csv_ofer,
                           "proveedores_completo.csv", "text/csv")

        # ── SUBTAB: OFERENTES ───────────────────────────────────────────
        with subtab_bidders:
            if subtab_bidders.open:
                data_provenance.render("gasto_oferentes", scope_text=_filtered_scope_label)
                bids = tables.get("ofertas", pd.DataFrame()).copy()
                required_bid_columns = {
                    "número de procedimiento": pd.NA,
                    "cédula proveedor": pd.NA,
                    "fecha presenta oferta": pd.NA,
                    "tipo oferta": pd.NA,
                    "elegible": pd.NA,
                    "estado": pd.NA,
                }
                for bid_column, default in required_bid_columns.items():
                    if bid_column not in bids.columns:
                        bids[bid_column] = default

                bids = bids[bids["número de procedimiento"].isin(filtered_procs)].copy()
                bid_submissions = bids.drop_duplicates(
                    subset=["número de procedimiento", "cédula proveedor"]
                )
                unique_bidders = bid_submissions["cédula proveedor"].nunique()
                procedures_with_bids = bid_submissions["número de procedimiento"].nunique()

                st.caption(
                    "Oferentes identificados por cédula en los datos SICOP publicados por Hacienda "
                    "para 2022–2024. Un oferente puede presentar líneas para varios productos."
                )
                bk1, bk2, bk3, bk4 = st.columns(4)
                bk1.metric("Oferentes únicos", f"{unique_bidders:,}")
                bk2.metric("Procedimientos con ofertas", f"{procedures_with_bids:,}")
                bk3.metric("Presentaciones", f"{len(bid_submissions):,}")
                bk4.metric("Líneas ofertadas", f"{len(bids):,}")

                if bid_submissions.empty:
                    st.info("No hay datos de oferentes para los filtros actuales.")
                else:
                    bidder_summary = (
                        bid_submissions.groupby("cédula proveedor", dropna=False)
                        .agg(
                            procedimientos=("número de procedimiento", "nunique"),
                            presentaciones=("número de procedimiento", "size"),
                            primera_oferta=("fecha presenta oferta", "min"),
                            última_oferta=("fecha presenta oferta", "max"),
                        )
                        .reset_index()
                        .sort_values(["procedimientos", "presentaciones"], ascending=False)
                    )
                    bidder_summary.columns = [
                        "Cédula oferente", "Procedimientos", "Presentaciones",
                        "Primera oferta", "Última oferta",
                    ]
                    st.subheader("Oferentes por participación")
                    render_dataframe(bidder_summary, width="stretch", hide_index=True, height=520)

                    status_summary = (
                        bid_submissions["estado"].fillna("No disponible").value_counts().rename_axis("Estado")
                        .reset_index(name="Presentaciones")
                    )
                    st.subheader("Estado de las ofertas")
                    render_dataframe(status_summary, width="stretch", hide_index=True)

                    bids_csv = bids.to_csv(index=False).encode("utf-8")
                    st.download_button(
                        "📥 Descargar ofertas completas (CSV)", bids_csv,
                        "ofertas_completas.csv", "text/csv",
                    )

        # ── SUBTAB: ADJUDICADO SIN CONTRATO ───────────────────────────────────
        with subtab_adj_sin_con:
            if subtab_adj_sin_con.open:
                data_provenance.render("gasto_sin_contrato", scope_text=_filtered_scope_label)

                adj_no_con = df_in_process[df_in_process["etapa"] == "Adjudicado sin Contrato"].copy()
                adj_no_con = adj_no_con.drop_duplicates(subset="número de procedimiento")

                st.subheader("📋 Adjudicado sin Contrato")
                st.caption(
                    f"**{len(adj_no_con):,}** procedimientos que fueron adjudicados pero aún "
                    "no tienen contrato registrado en SICOP. Estos montos están incluidos en el gasto total."
                )

                if len(adj_no_con) > 0:
                    ofertas_df = tables.get("ofertas", pd.DataFrame())
                    if not ofertas_df.empty:
                        _of_col = "número de procedimiento" if "número de procedimiento" in ofertas_df.columns else None
                        if _of_col:
                            ofertas_count = ofertas_df.groupby(_of_col).size().reset_index(name="n_ofertas")
                        else:
                            ofertas_count = pd.DataFrame(columns=["número de procedimiento", "n_ofertas"])
                    else:
                        ofertas_count = pd.DataFrame(columns=["número de procedimiento", "n_ofertas"])

                    if not ofertas_count.empty and "número de procedimiento" in ofertas_count.columns:
                        adj_no_con = adj_no_con.merge(ofertas_count, on="número de procedimiento", how="left")
                        adj_no_con["n_ofertas"] = adj_no_con["n_ofertas"].fillna(0).astype(int)
                    else:
                        adj_no_con["n_ofertas"] = 0

                    ac1, ac2, ac3 = st.columns(3)
                    ac1.metric("Procedimientos", f"{len(adj_no_con):,}")
                    n_des = (adj_no_con["desierto"].str.strip().str.upper() == "S").sum()
                    ac2.metric("Desiertos", f"{n_des:,}")
                    ac3.metric("Ofertas recibidas", f"{adj_no_con['n_ofertas'].sum():,}")

                    st.markdown("---")

                    ac_display = adj_no_con[[
                        "número de procedimiento", "descripción", "categoría",
                        "tipo procedimiento", "fecha_adj", "desierto", "n_ofertas",
                    ]].copy()
                    ac_display.columns = [
                        "Procedimiento", "Descripción", "Categoría",
                        "Tipo", "Fecha Adj. Firme", "Desierto", "# Ofertas",
                    ]
                    ac_display["Fecha Adj. Firme"] = pd.to_datetime(
                        ac_display["Fecha Adj. Firme"], errors="coerce"
                    ).dt.strftime("%Y-%m-%d")
                    ac_display = ac_display.sort_values("Fecha Adj. Firme", ascending=False)

                    ac_display["🔗 SICOP"] = ac_display["Procedimiento"].apply(
                        lambda p: "https://www.sicop.go.cr/app/module/bid/public/tenders" if pd.notna(p) else None
                    )

                    procedure_detail.dataframe_with_open(
                        ac_display, "adj_sin_contrato", "Procedimiento", _open_procedure,
                        use_container_width=True, hide_index=True, height=600,
                        column_config={
                            "Descripción": st.column_config.TextColumn(width="large"),
                            "🔗 SICOP": st.column_config.LinkColumn("🔗 SICOP", display_text="Buscar"),
                        },
                    )

                    csv_ac = ac_display.to_csv(index=False).encode("utf-8")
                    st.download_button("📥 Descargar (CSV)", csv_ac,
                                       "adjudicado_sin_contrato.csv", "text/csv", key="dl_adj_no_con")

                    tipo_counts = adj_no_con.groupby("tipo procedimiento").size().reset_index(name="Cantidad")
                    tipo_counts = tipo_counts.sort_values("Cantidad", ascending=False)
                    fig_ac = px.bar(tipo_counts, x="Cantidad", y="tipo procedimiento", orientation="h",
                                    labels={"tipo procedimiento": "", "Cantidad": "Procedimientos"},
                                    color="Cantidad", color_continuous_scale="Oranges")
                    fig_ac.update_layout(yaxis={"categoryorder": "total ascending"},
                                         coloraxis_showscale=False,
                                         height=max(300, len(tipo_counts) * 35))
                    st.plotly_chart(fig_ac, use_container_width=True)
                else:
                    st.info("No hay procedimientos en esta etapa con los filtros actuales.")




# ══════════════════════════════════════════════════════════════════════════════
# TAB: MARCO LEGAL Y CONTEXTO REGULATORIO
# ══════════════════════════════════════════════════════════════════════════════

with tab_marco:
    if tab_marco.open:
        st.caption(
            "Comparaciones municipales: institución completa; no siguen los filtros "
            "principales de año, tipo ni categoría. Los umbrales son referencias "
            "del catálogo configurado, no una validación de cumplimiento."
        )
        data_provenance.render("marco")

        from legal_benchmarks import (
            get_lgcp_thresholds_dataframe,
            get_legal_risk_indicators_dataframe,
            build_peer_comparison_data,
            get_concentration_risk_level,
            get_anomaly_rate_risk_level,
        )

        render_section_intro(
            "📊",
            "Marco Legal y Contexto Regulatorio",
            "Análisis del cumplimiento con la Ley General de Contratación Pública "
            "(LGCP 8764) y comparación con estándares de pares municipales en Costa Rica.",
            "⚖️",
            "Referencia Legal",
            "Ley General de Contratación Pública (LGCP 8764) con últimas enmiendas "
            "(2023). Toda institución pública debe aplicar la clasificación de "
            "procedimiento según el monto y naturaleza de la contratación.",
        )

        # ──────────────────────────────────────────────────────────────────────────
        # SECTION 1: LGCP PROCEDURE THRESHOLDS
        # ──────────────────────────────────────────────────────────────────────────

        st.subheader("1️⃣ Montos de Ley - Clasificación de Procedimientos")
        st.markdown("""
    Cada procedimiento debe clasificarse según el monto. La tabla muestra los 
    rangos de montos que definen qué tipo de procedimiento corresponde aplicar:
    """)

        thresholds_df = get_lgcp_thresholds_dataframe()
        render_dataframe(thresholds_df, hide_index=True, use_container_width=True)

        st.caption(
            "**Plazo típico:** tiempo esperado de Pliego → Orden de Pedido. "
            "**Plazo máximo:** límite legal. Procedimientos retrasados merecen investigación."
        )

        # ──────────────────────────────────────────────────────────────────────────
        # SECTION 2: PEER BENCHMARKING CONTEXT
        # ──────────────────────────────────────────────────────────────────────────

        st.subheader("2️⃣ Contexto de Pares - Comparación Municipal")
        st.markdown("""
    ¿Cómo se compara esta institución con otras municipalidades costarricenses?
    Los datos de referencia están basados en patrones históricos de SICOP.
    """)

        col_peer1, col_peer2 = st.columns(2)

        with col_peer1:
            st.markdown("**Concentración de Proveedores (Top 10)**")

            # Calculate current concentration using order-level provider data
            if len(enriched_complete) > 0 and len(op_con) > 0:
                # Join complete procedures with order data to get individual providers
                complete_procs = enriched_complete["número de procedimiento"].unique()
                op_complete = op_con[op_con["número procedimiento"].isin(complete_procs)].copy()

                if len(op_complete) > 0 and "nombre proveedor" in op_complete.columns:
                    # Group by provider and sum amounts
                    top_providers = op_complete.groupby("nombre proveedor")["monto_crc"].sum(min_count=1).nlargest(10)
                    total_op_amount = op_complete["monto_crc"].sum(min_count=1)
                    current_concentration = (top_providers.sum() / total_op_amount * 100) if total_op_amount > 0 else 0

                    risk = get_concentration_risk_level(current_concentration)

                    st.metric(
                        "Concentración Actual",
                        f"{current_concentration:.1f}%",
                        delta=risk["level"],
                    )
                    if tab_marco.open:
                        _assistant_catalog.metric(
                            "marco_concentracion", "Concentracion actual", current_concentration, "%",
                            ("concentracion actual", "concentracion", "concentration"),
                            "SICOP / Marco Legal / Concentracion Actual",
                            "Institucion completa: NO aplica los filtros principales de ano, tipo ni categoria.",
                            "Top 10 proveedores por monto de ordenes / monto total de ordenes de procesos completos. "
                            "Indicador descriptivo existente; no demuestra incumplimiento.",
                        )

                    st.markdown(f"""
                    **Interpretación:** {risk['description']}

                    - 🟢 Bajo (≤40%): Mercado competitivo, proveedores diversos
                    - 🟡 Moderado (40-60%): Especialización legítima, investigar contexto
                    - 🔴 Alto (>60%): Dependencia extrema, análisis detallado recomendado
                    """)
                else:
                    st.info("No hay datos de proveedores disponibles para este análisis.")
            else:
                st.info("No hay datos completos para analizar concentración.")

        with col_peer2:
            st.markdown("**Tasa de Anomalías Estadísticas**")
            
            # Calculate current anomaly rate
            if len(enriched_complete) > 0:
                n_complete = len(enriched_complete)
                n_anomalies = len(enriched_complete[enriched_complete["es_anomalia"] == 1])
                anomaly_rate = (n_anomalies / n_complete * 100) if n_complete > 0 else 0
                
                risk = get_anomaly_rate_risk_level(anomaly_rate)
                
                st.metric(
                    "Tasa de Anomalías",
                    f"{anomaly_rate:.1f}%",
                    delta=risk["level"],
                )
                if tab_marco.open:
                    _assistant_catalog.metric(
                        "marco_anomalias", "Tasa de anomalias", anomaly_rate, "%",
                        ("tasa de anomalias", "anomalias", "anomaly rate"),
                        "SICOP / Marco Legal / Tasa de Anomalias",
                        "Institucion completa: NO aplica los filtros principales de ano, tipo ni categoria.",
                        "Porcentaje existente de es_anomalia == 1 sobre enriched_complete; "
                        "reglas distintas a Resumen Ejecutivo. No demuestra incumplimiento.",
                    )
                
                st.markdown(f"""
                **Interpretación:** {risk['description']}
                
                - 🟢 Bajo (≤3%): Variación normal, esperada
                - 🟡 Moderado (3-8%): Investigar contexto
                - 🔴 Alto (>8%): Múltiples outliers, análisis recomendado
                """)
            else:
                st.info("No hay datos para analizar tasa de anomalías.")

        # ──────────────────────────────────────────────────────────────────────────
        # SECTION 3: LEGAL RISK INDICATORS
        # ──────────────────────────────────────────────────────────────────────────

        st.subheader("3️⃣ Indicadores de Riesgo Legal")
        st.markdown("""
    Patrones que pueden indicar desviaciones de la LGCP o ineficiencia administrativa.
    La presencia de indicadores NO es conclusión de ilegalidad; requiere investigación.
    """)

        risk_df = get_legal_risk_indicators_dataframe()
    
        # ── Helper: find procedures that trigger each risk indicator ──────────────
        def _get_triggered_procedures(indicator_name, enriched_df):
            """Return dataframe of procedures that trigger a specific risk indicator."""
            df = enriched_df.copy()
            if df.empty:
                return pd.DataFrame()

            SICOP_PORTAL = "https://www.sicop.go.cr/app/module/bid/public/tenders"

            # ── 1. Excepción sin justificación visible ──
            if "Excepción" in indicator_name:
                excepcion_tipos = ["Contratación Directa", "Directa", "Urgencia", "Exclusividad"]
                mask = df["tipo procedimiento"].str.contains(
                    "|".join(excepcion_tipos), case=False, na=False
                )
                triggered = df[mask].drop_duplicates("número de procedimiento")

            # ── 2. Ciclo acelerado (<25% del tiempo típico) ──
            elif "acelerado" in indicator_name.lower():
                # Typical minimums per type (days)
                tipo_min = {
                    "Directa": 3, "Reducida": 14, "Menor": 21, "Mayor": 30,
                    "Abreviada": 14, "Pública": 30,
                }
                def _acelerado(row):
                    plazo = row.get("plazo_proceso_dias", None)
                    tipo = str(row.get("tipo procedimiento", ""))
                    for k, min_days in tipo_min.items():
                        if k.lower() in tipo.lower():
                            return pd.notna(plazo) and 0 < plazo < (min_days * 0.25)
                    return False
                mask = df.apply(_acelerado, axis=1)
                triggered = df[mask].drop_duplicates("número de procedimiento")

            # ── 3. Concentración extrema — top 3 proveedores >70% ──
            elif "Concentración" in indicator_name:
                if len(df) == 0:
                    return pd.DataFrame()
                top3_monto = (
                    df.groupby("proveedores")["monto_total_crc"]
                    .sum(min_count=1)
                    .nlargest(3)
                    .sum()
                )
                total_monto = df["monto_total_crc"].sum(min_count=1)
                concentracion = (top3_monto / total_monto * 100) if total_monto > 0 else 0
                if concentracion > 70:
                    # Return top procs from top 3 providers
                    top3_provs = (
                        df.groupby("proveedores")["monto_total_crc"]
                        .sum(min_count=1)
                        .nlargest(3)
                        .index.tolist()
                    )
                    triggered = df[df["proveedores"].isin(top3_provs)].drop_duplicates("número de procedimiento")
                else:
                    triggered = pd.DataFrame()

            # ── 4. Ciclo retrasado (>2x del máximo típico) ──
            elif "retrasado" in indicator_name.lower():
                tipo_max = {
                    "Directa": 14, "Reducida": 30, "Menor": 45, "Mayor": 90,
                    "Abreviada": 30, "Pública": 90,
                }
                def _retrasado(row):
                    plazo = row.get("plazo_proceso_dias", None)
                    tipo = str(row.get("tipo procedimiento", ""))
                    for k, max_days in tipo_max.items():
                        if k.lower() in tipo.lower():
                            return pd.notna(plazo) and plazo > (max_days * 2)
                    return False
                mask = df.apply(_retrasado, axis=1)
                triggered = df[mask].drop_duplicates("número de procedimiento")

            # ── 5. Alternancia frecuente Directa/Abreviada ──
            elif "Alternancia" in indicator_name:
                excepcion_tipos = ["Directa", "Abreviada"]
                mask = df["tipo procedimiento"].str.contains(
                    "|".join(excepcion_tipos), case=False, na=False
                )
                triggered = df[mask].drop_duplicates("número de procedimiento")
                # Only flag if >30% of all procedures are exceptions
                pct = len(triggered) / max(len(df), 1) * 100
                if pct < 30:
                    triggered = pd.DataFrame()

            else:
                return pd.DataFrame()

            if triggered.empty:
                return pd.DataFrame()

            # Build display table
            cols_avail = [c for c in [
                "número de procedimiento", "descripción", "tipo procedimiento",
                "proveedores", "monto_total_crc", "fecha_adj",
            ] if c in triggered.columns]
            result = triggered[cols_avail].copy()
            rename_map = {
                "número de procedimiento": "Procedimiento",
                "descripción": "Descripción",
                "tipo procedimiento": "Tipo",
                "proveedores": "Proveedor(es)",
                "monto_total_crc": "Monto (₡)",
                "fecha_adj": "Fecha Adj.",
            }
            result = result.rename(columns={k: v for k, v in rename_map.items() if k in result.columns})
            if "Monto (₡)" in result.columns:
                result["Monto (₡)"] = result["Monto (₡)"].apply(fmt_crc_millions)
            if "Fecha Adj." in result.columns:
                result["Fecha Adj."] = pd.to_datetime(result["Fecha Adj."], errors="coerce").dt.strftime("%Y-%m-%d")
            result["🔗 SICOP"] = SICOP_PORTAL
            return result.head(30)

        # ── Render each indicator with triggered procedures ───────────────────────
        for idx, row in risk_df.iterrows():
            risk_level = row["Riesgo"]
            # Only show triggered procedures for Alto and Moderado
            show_procs = "Alto" in risk_level or "Moderado" in risk_level

            with st.expander(f"{risk_level} {row['Indicador']}", expanded=False):
                col_risk1, col_risk2 = st.columns([2, 1])

                with col_risk1:
                    st.write(f"**Descripción:** {row['Descripción']}")
                    st.write(f"**Referencia LGCP:** {row['Referencia Legal']}")
                    st.write(f"**Acción Recomendada:** {row['Acción Recomendada']}")

                with col_risk2:
                    if "Alto" in risk_level:
                        st.error("Alto riesgo", icon="🔴")
                    else:
                        st.warning("Riesgo moderado", icon="🟡")

                if show_procs:
                    st.markdown("---")
                    triggered = _get_triggered_procedures(row["Indicador"], enriched_all)
                    if not triggered.empty:
                        st.markdown(f"**📋 Procedimientos que activan este indicador ({len(triggered)})**")
                        render_dataframe(
                            triggered, use_container_width=True, hide_index=True,
                            column_config={
                                "Descripción": st.column_config.TextColumn(width="large"),
                                "🔗 SICOP": st.column_config.LinkColumn("🔗 SICOP", display_text="Ver en SICOP"),
                            },
                        )
                    else:
                        st.success("✅ Sin procedimientos que activen este indicador con los filtros actuales.")

        # ──────────────────────────────────────────────────────────────────────────
        # SECTION 4: GUIDANCE ON INVESTIGATION
        # ──────────────────────────────────────────────────────────────────────────

        st.subheader("4️⃣ ¿Cuándo Escalar a Autoridades?")
        st.markdown("""
    Los indicadores del dashboard son **descriptivos, no concluyentes**. 
    Considera escalación cuando:
    """)

        escalation_criteria = {
            "🔴 Investigación recomendada": [
                "Múltiples indicadores de riesgo alto simultáneamente",
                "Ciclos acelerados (>3x más rápidos que típico) sin justificación documentada",
                "Concentración extrema (>80%) combinada con excepciones frecuentes",
                "Patrones sistemáticos (e.g., todos los procedimientos con un mismo proveedor)",
            ],
            "🟡 Revisar internamente": [
                "Indicadores de riesgo moderado aislados",
                "Ciclos lentos; investigar ineficiencia administrativa",
                "Concentración moderada; analizar si refleja especialización legítima",
                "Anomalías estadísticas; revisar especificaciones de procedimientos",
            ],
            "🟢 Sin acción inmediata": [
                "Variación estadística normal (<3% anomalías)",
                "Concentración saludable (<40%)",
                "Ciclos dentro de rangos típicos para tipo de procedimiento",
            ],
        }

        for severity, criteria in escalation_criteria.items():
            with st.expander(severity):
                for criterion in criteria:
                    st.write(f"• {criterion}")

        st.markdown("---")
        st.markdown("""
    **Contactos para escalación:**
    - 📧 **CGR (Contraloría General de la República):** denuncias@cgr.go.cr
    - 📧 **SINALEVI (Servicio de Información Jurídica):** consultas@sinalevi.go.cr
    - 📧 **OIJ (Organismo de Investigación Judicial):** denuncia.online@oij.go.cr
    """)


# ══════════════════════════════════════════════════════════════════════════════
# TAB: DURACIÓN DE PROCESOS (TIMELINE & SLA METRICS)
# ══════════════════════════════════════════════════════════════════════════════

with tab_tiempo:
    if tab_tiempo.open:
        help_ui.term_row(["duracion_proceso", "ciclo_contratacion", "plazo_atipico", "duracion_referencia"])

        from timeline_analysis import (
            calculate_cycle_times,
            calculate_sla_status,
            get_cycle_time_statistics,
            get_bottleneck_analysis,
            get_delayed_procedures,
            get_control_chart_data,
            get_backlog_procedures,
            SLA_DEFINITIONS,
        )

        render_section_intro(
            "⏱️",
            "Duración de Procesos - Análisis de Ciclo de Contratación",
            "Resumen filtrado de plazos y análisis institucional del ciclo observado "
            "desde publicación del pliego hasta notificación del contrato. "
            "La fecha de orden de pedido no está disponible para este ciclo.",
            "📊",
            "Referencia de Tiempo",
            "Las duraciones configuradas son referencias de comparación; no se ha "
            "validado aquí su carácter de límite legal. Las alertas no demuestran incumplimiento.",
        )
        st.caption("Resumen de plazos y ciclos acelerados: " + _filtered_scope_label)
        data_provenance.render("duracion", scope_text=_filtered_scope_label)

        drilldown.render_banner(
            nav_pages.PAGE_DURATION, _drill_counts, _drill_scope_texts, _reset_shared_filters,
            _main_filters_active,
        )
        duration_review.render_section(proc_summary, _duration_review, _open_procedure)
        st.markdown("---")
    
        render_timing_overview(
            proc_summary, assistant_catalog=_assistant_catalog if tab_tiempo.open else None
        )
        st.markdown("---")
    
        render_accelerated_cycles(proc_summary)
        st.markdown("---")
        st.caption(
            "Detalle de ciclos observado hasta contrato: " + _institution_scope_label
            + " Se incluyen solo registros con fechas válidas de pliego, adjudicación y contrato; "
            "la etapa contrato → orden no se puede evaluar."
        )

        # Calculate cycle times for enriched_complete (complete procedures only)
        analytical_context.activate(_scope_institution)
        if len(enriched_complete) > 0 and 'número de procedimiento' in enriched_complete.columns:
            
            try:
                cycles = load_observed_cycles(
                    cedula, institution_data_version,
                    Path(calculate_cycle_times.__code__.co_filename).stat().st_mtime_ns,
                    tables,
                )

                # ──────────────────────────────────────────────────────────────────────────
                # SECTION 1: TIMELINE ANALYSIS BY STAGE (Box Plots)
                # ──────────────────────────────────────────────────────────────────────────

                st.subheader("1️⃣ Distribución de Tiempos por Tipo de Procedimiento")
                st.markdown("""
            Gráficos de distribución (box plots) mostrando mediana, percentiles y outliers
            para cada tipo de procedimiento. Línea roja = duración de referencia configurada,
            no un límite legal verificado.
            """)
                
                stats = get_cycle_time_statistics(cycles, group_by_col="tipo procedimiento")
                
                if len(stats) > 0:
                    # Prepare data for box plot
                    box_data = []
                    for _, row in stats.iterrows():
                        for dias in row["Días"]:
                            box_data.append({
                                "Tipo de Procedimiento": row["Tipo de Procedimiento"],
                                "Días Totales": dias,
                            })

                    box_df = pd.DataFrame(box_data)

                    import plotly.express as px
                    fig_box = px.box(
                        box_df,
                        x="Tipo de Procedimiento",
                        y="Días Totales",
                        title="Distribución de Ciclo de Procesos por Tipo de Procedimiento",
                        labels={"Días Totales": "Días (Pliego → Notificación de Contrato)"},
                        color="Tipo de Procedimiento",
                    )

                    # Add SLA maximum lines
                    for proc_type, sla in SLA_DEFINITIONS.items():
                        fig_box.add_hline(
                            y=sla["max_days"],
                            line_dash="dash",
                            line_color="red",
                        )

                    fig_box.update_layout(height=500, showlegend=False)
                    st.plotly_chart(fig_box, use_container_width=True)
                    st.caption(
                        "Referencias configuradas (líneas rojas): "
                        + "; ".join(f"{proc_type}: {sla['max_days']} días"
                                    for proc_type, sla in SLA_DEFINITIONS.items())
                    )

                    # Statistics table
                    st.markdown("**Estadísticas de Ciclo:**")
                    stats_display = stats[[
                        "Tipo de Procedimiento",
                        "Count",
                        "Median",
                        "Mean",
                        "Min",
                        "Max",
                        "Q1",
                        "Q3",
                    ]].copy()
                    stats_display.columns = [
                        "Procedimiento",
                        "Procedimientos",
                        "Mediana (días)",
                        "Promedio (días)",
                        "Mínimo (días)",
                        "Máximo (días)",
                        "Q1 (días)",
                        "Q3 (días)",
                    ]
                    render_dataframe(stats_display, hide_index=True, use_container_width=True)
                else:
                    st.info("No hay suficientes procedimientos completos para análisis de ciclos.")

                # ──────────────────────────────────────────────────────────────────────────
                # SECTION 2: SLA PERFORMANCE
                # ──────────────────────────────────────────────────────────────────────────

                st.subheader("2️⃣ Comparación con Duraciones de Referencia")
                st.markdown("""
            Comparación del ciclo observado hasta contrato con las duraciones configuradas.
            No evalúa la fecha de orden de pedido ni acredita cumplimiento legal.
            """)

                col_sla1, col_sla2, col_sla3 = st.columns(3)

                sla_counts = cycles["sla_status"].value_counts()
                total_procedures = len(cycles)

                on_time = sla_counts.get("✅ On-time", 0)
                at_risk = sla_counts.get("⚠️ At-risk", 0)
                delayed = sla_counts.get("❌ Delayed", 0)

                with col_sla1:
                    st.metric(
                        "✅ Dentro de referencia",
                        f"{on_time} ({on_time/total_procedures*100:.1f}%)",
                        delta="Referencia configurada"
                    )

                with col_sla2:
                    st.metric(
                        "⚠️ Próximo a referencia",
                        f"{at_risk} ({at_risk/total_procedures*100:.1f}%)",
                        delta="🟡 Atención"
                    )

                with col_sla3:
                    st.metric(
                        "❌ Sobre referencia",
                        f"{delayed} ({delayed/total_procedures*100:.1f}%)",
                        delta="🔴 Acción"
                    )

                # SLA distribution pie chart
                sla_data = pd.DataFrame({
                    "Estado": ["✅ Dentro de referencia", "⚠️ Próximo a referencia", "❌ Sobre referencia"],
                    "Count": [on_time, at_risk, delayed],
                })

                import plotly.graph_objects as go
                fig_pie = go.Figure(data=[go.Pie(
                    labels=sla_data["Estado"],
                    values=sla_data["Count"],
                    marker=dict(colors=["#22c55e", "#eab308", "#ef4444"]),
                )])
                fig_pie.update_layout(title="Comparación con Referencias Configuradas", height=400)
                st.plotly_chart(fig_pie, use_container_width=True)

                # ──────────────────────────────────────────────────────────────────────────
                # SECTION 3: CONTROL CHARTS (Trend Over Time)
                # ──────────────────────────────────────────────────────────────────────────

                st.subheader("3️⃣ Tendencia Temporal - Gráfico de Control")
                st.markdown("""
            Evolución del ciclo promedio de procesos mes a mes. Las líneas punteadas
            indican límites de control (±2σ). Puntos fuera son anomalías temporales.
            """)
                
                control_data = get_control_chart_data(cycles, proc_type_col="tipo procedimiento")
                
                if len(control_data) > 0:
                    fig_control = px.line(
                        control_data,
                        x="year_month_str",
                        y="mean_dias",
                        title="Ciclo Promedio de Procesos por Mes",
                        labels={"year_month_str": "Mes", "mean_dias": "Días Promedio"},
                    )

                    # Add control limits
                    fig_control.add_scatter(
                        x=control_data["year_month_str"],
                        y=control_data["ucl"],
                        mode="lines",
                        name="Límite Superior Control",
                        line=dict(dash="dash", color="red"),
                    )

                    fig_control.add_scatter(
                        x=control_data["year_month_str"],
                        y=control_data["lcl"],
                        mode="lines",
                        name="Límite Inferior Control",
                        line=dict(dash="dash", color="red"),
                    )

                    fig_control.add_scatter(
                        x=control_data["year_month_str"],
                        y=control_data["center_line"],
                        mode="lines",
                        name="Línea Central",
                        line=dict(dash="dot", color="gray"),
                    )

                    fig_control.update_layout(height=500, hovermode="x unified")
                    st.plotly_chart(fig_control, use_container_width=True)
                
                # ──────────────────────────────────────────────────────────────────────────
                # SECTION 4: BOTTLENECK ANALYSIS
                # ──────────────────────────────────────────────────────────────────────────
                
                st.subheader("4️⃣ Análisis de Cuellos de Botella")
                st.markdown("""
            Etapa que consume más tiempo en el ciclo. Identificar dónde se estancan
            los procedimientos permite optimizar procesos administrativos.
            """)
                
                bottlenecks = get_bottleneck_analysis(cycles, proc_type_col="tipo procedimiento")
                
                if bottlenecks:
                    for proc_type, bn in bottlenecks.items():
                        with st.expander(f"📍 {proc_type} (promedio: {bn['total_days']:.0f} días)"):
                            col_bn1, col_bn2 = st.columns(2)

                            with col_bn1:
                                st.write(f"**Cuello de Botella:** {bn['bottleneck_stage']}")
                                st.write(f"**Etapa dominante:** {bn['bottleneck_stage']}")
                                st.write(f"**Tiempo promedio:** {bn['bottleneck_stage']}")
                                if "Pliego" in bn['bottleneck_stage']:
                                    st.write(f"  - {bn['stage_1_days']:.0f} días ({bn['stage_1_pct']:.1f}% del total)")
                                    st.info(
                                        "💡 **Acción:** Revisar tiempo de evaluación. "
                                        "¿Se necesitan simplificar criterios de evaluación? "
                                        "¿Hay suficientes evaluadores?"
                                    )
                                else:
                                    st.write(f"  - {bn['stage_2_days']:.0f} días ({bn['stage_2_pct']:.1f}% del total)")
                                    st.info(
                                        "💡 **Acción:** Revisar proceso de formalización de contratos. "
                                        "¿Hay demoras en áreas legal o administrativa?"
                                    )

                            with col_bn2:
                                # Mini breakdown chart
                                breakdown_data = pd.DataFrame({
                                    "Etapa": ["Pliego → Adjudicación", "Adjudicación → Contrato"],
                                    "Días": [bn["stage_1_days"], bn["stage_2_days"]],
                                })

                                fig_breakdown = px.bar(
                                    breakdown_data,
                                    x="Etapa",
                                    y="Días",
                                    title=f"Desglose: {proc_type}",
                                    color="Días",
                                    color_continuous_scale="Reds",
                                )
                                fig_breakdown.update_layout(height=300, showlegend=False)
                                st.plotly_chart(fig_breakdown, use_container_width=True)
                
                # ──────────────────────────────────────────────────────────────────────────
                # SECTION 5: BACKLOG/AT-RISK PROCEDURES
                # ──────────────────────────────────────────────────────────────────────────
                
                st.subheader("5️⃣ Procedimientos en Riesgo - Cartera por Etapa")
                st.markdown("""
            Procedimientos estancados en una etapa específica. Los más antiguos requieren
            atención inmediata para evitar cancelación o complicaciones legales.
            """)
                
                backlog = get_backlog_procedures(cycles, tables["detalle_pliego"])
                
                if len(backlog) > 0:
                    # KPIs for backlog
                    col_bg1, col_bg2, col_bg3 = st.columns(3)

                    total_backlog = len(backlog)
                    critical_backlog = len(backlog[backlog["riesgo"].str.contains("Crítico")])
                    oldest_backlog = backlog.iloc[0] if len(backlog) > 0 else None

                    with col_bg1:
                        st.metric("Procedimientos en Backlog", total_backlog, "A revisar")

                    with col_bg2:
                        st.metric("Estado Crítico", critical_backlog, "Acción urgente")

                    with col_bg3:
                        if oldest_backlog is not None:
                            st.metric(
                                "Más Antiguo",
                                f"{oldest_backlog['dias_estancado']:.0f} días",
                                "En etapa: " + oldest_backlog["etapa"]
                            )

                    # Backlog table by stage
                    backlog_display = backlog[[
                        "nro_proc",
                        "tipo procedimiento",
                        "etapa",
                        "dias_estancado",
                        "riesgo"
                    ]].copy()
                    backlog_display.columns = [
                        "Número de Procedimiento",
                        "Tipo de Procedimiento",
                        "Etapa Estancado",
                        "Días en Backlog",
                        "Riesgo"
                    ]
                    backlog_display = backlog_display.head(20)  # Show top 20

                    render_dataframe(backlog_display, hide_index=True, use_container_width=True)

                    st.caption(f"Mostrando top 20 de {total_backlog} procedimientos en backlog. Ordenado por antigüedad (más antiguos primero).")
                else:
                    st.success("✅ No hay procedimientos en backlog. Todos los procedimientos están avanzando normalmente.")
                
            except Exception as e:
                st.error(f"Error al calcular ciclos de procesos: {str(e)}")
                st.info("Asegúrate de que los archivos parquet de la institución contienen las columnas de fecha necesarias.")
        else:
            st.info("No hay procedimientos completos en los filtros actuales. Selecciona una institución y ajusta los filtros.")


# ══════════════════════════════════════════════════════════════════════════════
# TAB: ADJUDICACIONES ABIERTAS POR ETAPA
# ══════════════════════════════════════════════════════════════════════════════

with tab_ofertas:
    if tab_ofertas.open:

        st.header("📢 Adjudicaciones abiertas por etapa")
        drilldown.render_banner(
            "📢 Adjudicaciones abiertas por etapa", _drill_counts, _drill_scope_texts,
            _reset_shared_filters, _main_filters_active,
        )
        stage_explorer.render_stage_panel(
            _drill_counts, inst_label,
            "Las cantidades por estado cubren toda la municipalidad; «Contrato sin Orden de "
            "Pedido» respeta los filtros principales.",
            _reset_shared_filters, _main_filters_active,
        )
        help_ui.term_row(["etapa", "estado_expediente", "sin_adjudicar"])
        data_provenance.render("etapas", scope_text=_institution_scope_label)
        st.markdown("""
    Seguimiento de procedimientos según su avance en el ciclo de contratación pública:
    **Publicación → Adjudicación → Contrato → Orden de Pedido**.
    """)

        # ── Ofertas data for enrichment ──
        ofertas_df = tables.get("ofertas", pd.DataFrame())
        if not ofertas_df.empty:
            _of_col = "número de procedimiento" if "número de procedimiento" in ofertas_df.columns else None
            if _of_col:
                ofertas_count = ofertas_df.groupby(_of_col).size().reset_index(name="n_ofertas")
            else:
                ofertas_count = pd.DataFrame(columns=["número de procedimiento", "n_ofertas"])
        else:
            ofertas_count = pd.DataFrame(columns=["número de procedimiento", "n_ofertas"])

        subtab_sin_adj, subtab_con_sin_op = st.tabs([
            "📢 Sin Adjudicar",
            "📝 Contrato sin Orden de Pedido",
        ], key="dashboard_etapas_page", on_change="rerun")

        # ══════════════════════════════════════════════════════════════════════
        # SUBTAB: Sin Adjudicar
        # ══════════════════════════════════════════════════════════════════════
        with subtab_sin_adj:
            if subtab_sin_adj.open:
                st.caption(
                    "Base sin adjudicar: " + _institution_scope_label
                    + " Los filtros locales de estado, tipo y categoría solo afectan el detalle; "
                    "los indicadores superiores conservan el total institucional."
                )

                st.subheader("📢 Procedimientos sin Adjudicar")
                st.caption(
                    "Procedimientos publicados en SICOP que aún no cuentan con adjudicación. "
                    "El estado oficial del concurso proviene de SICOP. La fecha de cierre solo "
                    "se usa para identificar recepción de ofertas cuando SICOP no publica estado."
                )

                dp_full = tables["detalle_pliego"].copy()
                if dp_full.empty:
                    dp_full = pd.DataFrame(columns=[
                        "número procedimiento", "tipo procedimiento", "modalidad procedimiento",
                        "nombre unidad compra", "descripción", "fecha publicación",
                        "fecha cierre recepción", "fecha apertura",
                    ])
                dp_full["fecha_publicacion"] = parse_sicop_dates(dp_full["fecha publicación"])
                dp_full["fecha_cierre"] = parse_sicop_dates(dp_full["fecha cierre recepción"])
                dp_full["fecha_apertura"] = parse_sicop_dates(dp_full["fecha apertura"])
                dp_full["descripción"] = dp_full["descripción"].fillna("").str.replace("\xa0", " ")
                dp_full["categoría_oferta"] = dp_full["descripción"].apply(categorize_description)

                adj_procs = set(enriched_all["número de procedimiento"].dropna().unique())
                open_offers = dp_full[
                    ~dp_full["número procedimiento"].isin(adj_procs)
                    & valid_procedure_numbers(dp_full["número procedimiento"])
                ].copy()
                open_offers = open_offers.drop_duplicates(subset="número procedimiento")
                open_offers = open_offers.sort_values("fecha_cierre", ascending=False)

                contest_status = tables["estados_concurso"]
                if not contest_status.empty:
                    status_lookup = (
                        contest_status[["número procedimiento", "estado concurso"]]
                        .dropna(subset=["número procedimiento"])
                        .drop_duplicates(subset="número procedimiento", keep="last")
                    )
                    open_offers = open_offers.merge(
                        status_lookup,
                        on="número procedimiento",
                        how="left",
                    )
                else:
                    open_offers["estado concurso"] = pd.NA

                # Enrich with # ofertas
                if not ofertas_count.empty and "número de procedimiento" in ofertas_count.columns:
                    open_offers = open_offers.merge(
                        ofertas_count, left_on="número procedimiento",
                        right_on="número de procedimiento", how="left",
                    ).drop(columns=["número de procedimiento"], errors="ignore")
                    open_offers["n_ofertas"] = open_offers["n_ofertas"].fillna(0).astype(int)
                else:
                    open_offers["n_ofertas"] = 0

                open_offers = add_cgr_subaccount(open_offers, category_column="categoría_oferta")
                open_offers = reassign_other_categories(open_offers, category_column="categoría_oferta")
                open_offers["estado_sin_adjudicar"] = classify_unawarded_status(
                    open_offers["fecha_cierre"],
                    open_offers["estado concurso"],
                )
                still_receiving = open_offers[
                    open_offers["estado_sin_adjudicar"]
                    .str.lower()
                    .str.contains("recepci", na=False)
                ]
                deserted = open_offers[
                    open_offers["estado_sin_adjudicar"]
                    .str.lower()
                    .str.contains("desiert", na=False)
                ]
                unavailable = open_offers[open_offers["estado_sin_adjudicar"].eq(STATUS_UNAVAILABLE)]
                other_status = (
                    len(open_offers) - len(still_receiving) - len(deserted) - len(unavailable)
                )

                k1, k2, k3, k4, k5 = st.columns(5)
                k1.metric("Total sin adjudicar", f"{len(open_offers):,}")
                k2.metric("Recepción de ofertas", f"{len(still_receiving):,}")
                k3.metric("Desiertas", f"{len(deserted):,}")
                k4.metric("Otros estados oficiales", f"{other_status:,}")
                k5.metric("Sin estado oficial", f"{len(unavailable):,}")

                st.markdown("---")

                of_col1, of_col2, of_col3 = st.columns(3)
                with of_col1:
                    _of_status_options = ["Todos", *sorted(open_offers["estado_sin_adjudicar"].dropna().unique())]
                    if st.session_state.get("of_status", "Todos") not in _of_status_options:
                        # A stale shortcut or saved state must not break the radio.
                        _stale_status = st.session_state["of_status"]
                        st.session_state["of_status"] = "Todos"
                        st.session_state.pop(drilldown.STATE_KEY, None)
                        st.warning(
                            f"El estado «{_stale_status}» ya no está disponible; "
                            "se muestran todos los procedimientos sin adjudicar."
                        )
                    of_status = st.radio(
                        "Estado:",
                        _of_status_options,
                        key="of_status",
                    )
                with of_col2:
                    of_tipos = sorted(open_offers["tipo procedimiento"].dropna().unique())
                    of_sel_tipos = st.multiselect("Tipo de procedimiento:", of_tipos,
                                                   placeholder="Todos", key="of_tipos")
                with of_col3:
                    of_cats = sorted(open_offers["categoría_oferta"].dropna().unique())
                    of_sel_cats = st.multiselect("Categoría:", of_cats,
                                                  placeholder="Todas", key="of_cats")

                of_filtered = open_offers.copy()
                if of_status != "Todos":
                    of_filtered = of_filtered[
                        of_filtered["estado_sin_adjudicar"].eq(of_status)
                    ]
                if of_sel_tipos:
                    of_filtered = of_filtered[of_filtered["tipo procedimiento"].isin(of_sel_tipos)]
                if of_sel_cats:
                    of_filtered = of_filtered[of_filtered["categoría_oferta"].isin(of_sel_cats)]

                st.caption(f"Mostrando **{len(of_filtered):,}** procedimientos")
                analytical_context.activate(replace(
                    _scope_institution,
                    filters=(("Estado", of_status), ("Tipos locales", ", ".join(of_sel_tipos) or "Todos"),
                             ("Categorías locales", ", ".join(of_sel_cats) or "Todas")),
                    note="Indicadores superiores institucionales; listado con filtros locales. No aplican años globales.",
                ), bar=True)
                if tab_ofertas.open and subtab_sin_adj.open:
                    _assistant_catalog.metric(
                        "sin_adjudicar_visibles", "Procedimientos sin adjudicar mostrados",
                        len(of_filtered), "registros",
                        ("registros", "records", "procedimientos", "sin adjudicar"),
                        "SICOP / Sin Adjudicar / Mostrando",
                        "Universo institucional sin adjudicacion; NO aplica anos, tipos ni categorias "
                        f"principales. Estado: {of_status}; tipos locales: {of_sel_tipos or 'Todos'}; "
                        f"categorias locales: {of_sel_cats or 'Todas'}.",
                        "Filas de of_filtered tras estado, tipo y categoria locales.",
                    )

                of_display = of_filtered[[
                    "número procedimiento", "tipo procedimiento", "modalidad procedimiento",
                    "nombre unidad compra", "descripción", "categoría_oferta",
                    "subcuenta_cgr", "subcuenta_cgr_descripcion", "subcuenta_cgr_confianza",
                    "fecha publicación", "fecha cierre recepción", "n_ofertas",
                ]].copy()
                of_display.columns = [
                    "Procedimiento", "Tipo", "Modalidad", "Unidad de Compra",
                    "Descripción", "Categoría",
                    "Subcuenta CGR", "Descripción subcuenta CGR", "Confianza subcuenta CGR",
                    "Fecha Publicación", "Fecha Cierre", "# Ofertas",
                ]

                def _format_contest_status(status):
                    normalized = str(status).lower()
                    if "recepci" in normalized:
                        return f"🟢 {status}"
                    if "desiert" in normalized:
                        return f"🔴 {status}"
                    if status == STATUS_UNAVAILABLE:
                        return f"⚪ {status}"
                    return f"🔵 {status}"

                of_display["Estado"] = of_filtered["estado_sin_adjudicar"].apply(
                    _format_contest_status
                )

                of_display["🔗 SICOP"] = of_display["Procedimiento"].apply(
                    lambda p: "https://www.sicop.go.cr/app/module/bid/public/tenders" if pd.notna(p) else None
                )

                det_all, det_recent = st.tabs(["📋 Detalle", "🆕 Procedimientos Recientes"])

                with det_all:
                    procedure_detail.dataframe_with_open(
                        of_display, "sin_adjudicar", "Procedimiento", _open_procedure,
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            **help_ui.column_help({
                                "Estado": "estado_expediente", "Tipo": "tipo_procedimiento",
                                "Categoría": "categoria_producto", "Subcuenta CGR": "subcuenta_cgr",
                            }),
                            "Descripción": st.column_config.TextColumn(width="large"),
                            "🔗 SICOP": st.column_config.LinkColumn("🔗 SICOP", display_text="Buscar en SICOP"),
                        },
                    )

                    csv_of = of_display.to_csv(index=False).encode("utf-8")
                    st.download_button("📥 Descargar (CSV)", csv_of,
                                       "procedimientos_sin_adjudicar.csv", "text/csv", key="dl_ofertas")

                with det_recent:
                    st.subheader("Procedimientos Recientes")

                    _data_dir = Path(__file__).parent / "data"
                    _parquet_files = list(_data_dir.glob(f"{cedula}_*.parquet"))
                    _refresh_dt = (
                        pd.Timestamp.fromtimestamp(max(p.stat().st_mtime for p in _parquet_files))
                        if _parquet_files else pd.NaT
                    )

                    if pd.notna(_refresh_dt):
                        st.caption(f"Mostrando procedimientos publicados desde la última actualización: **{_refresh_dt.strftime('%Y-%m-%d %H:%M')}**")
                        recent_mask = pd.to_datetime(of_filtered["fecha_publicacion"], errors="coerce").dt.date >= _refresh_dt.date()
                        recent_open = of_filtered[recent_mask].copy()
                    else:
                        st.caption("No se encontró fecha de actualización; se muestran todos los procedimientos filtrados.")
                        recent_open = of_filtered.copy()

                    recent_display = recent_open[[
                        "número procedimiento", "tipo procedimiento", "modalidad procedimiento",
                        "nombre unidad compra", "descripción", "categoría_oferta",
                        "fecha_publicacion", "fecha_apertura", "fecha_cierre", "n_ofertas",
                    ]].copy()
                    recent_display.columns = [
                        "Procedimiento", "Tipo", "Modalidad", "Unidad de Compra",
                        "Descripción", "Categoría", "Fecha Publicación", "Fecha Apertura",
                        "Fecha Cierre", "# Ofertas",
                    ]
                    recent_display["🔗 SICOP"] = recent_display["Procedimiento"].apply(
                        lambda p: "https://www.sicop.go.cr/app/module/bid/public/tenders" if pd.notna(p) else None
                    )

                    st.caption(f"Mostrando **{len(recent_display):,}** procedimientos recientes")

                    if len(recent_display) > 0:
                        render_dataframe(
                            recent_display,
                            use_container_width=True,
                            hide_index=True,
                            column_config={
                                "Descripción": st.column_config.TextColumn(width="large"),
                                "🔗 SICOP": st.column_config.LinkColumn("🔗 SICOP", display_text="Buscar en SICOP"),
                            },
                        )

                        csv_recent = recent_display.to_csv(index=False).encode("utf-8")
                        st.download_button(
                            "📥 Descargar recientes (CSV)",
                            csv_recent,
                            "procedimientos_recientes_sin_adjudicar.csv",
                            "text/csv",
                            key="dl_ofertas_recientes",
                        )
                    else:
                        st.info("No hay procedimientos recientes desde la última actualización con los filtros actuales.")

        # ══════════════════════════════════════════════════════════════════════
        # SUBTAB: Adjudicado sin Contrato
        # ══════════════════════════════════════════════════════════════════════
        # ══════════════════════════════════════════════════════════════════════
        # SUBTAB: Contrato sin Orden de Pedido
        # ══════════════════════════════════════════════════════════════════════
        with subtab_con_sin_op:
            if subtab_con_sin_op.open:
                st.caption("Contrato sin orden de pedido: " + _filtered_scope_label)

                con_no_op = df_in_process[df_in_process["etapa"] == "Contrato sin Orden de Pedido"].copy()
                con_no_op = con_no_op.drop_duplicates(subset="número de procedimiento")

                st.subheader("📝 Contrato sin Orden de Pedido")
                st.caption(
                    f"**{len(con_no_op):,}** procedimientos con contrato registrado pero sin "
                    "orden de pedido. El monto del contrato aún no se ha ejecutado."
                )

                if len(con_no_op) > 0:
                    if not ofertas_count.empty and "número de procedimiento" in ofertas_count.columns:
                        con_no_op = con_no_op.merge(ofertas_count, on="número de procedimiento", how="left")
                        con_no_op["n_ofertas"] = con_no_op["n_ofertas"].fillna(0).astype(int)
                    else:
                        con_no_op["n_ofertas"] = 0

                    co1, co2, co3, co4 = st.columns(4)
                    co1.metric("Procedimientos", f"{len(con_no_op):,}")
                    co2.metric("Con proveedor", f"{con_no_op['proveedores'].notna().sum():,}")
                    co3.metric("Contratos", f"{con_no_op['n_contratos'].sum():,.0f}")
                    co4.metric("Ofertas recibidas", f"{con_no_op['n_ofertas'].sum():,}")

                    st.markdown("---")

                    co_display = con_no_op[[
                        "número de procedimiento", "descripción", "categoría", "proveedores",
                        "cedulas_prov", "tipo procedimiento", "fecha_adj", "n_contratos", "n_ofertas",
                    ]].copy()
                    co_display.columns = [
                        "Procedimiento", "Descripción", "Categoría", "Proveedor(es)",
                        "Cédula Jurídica", "Tipo", "Fecha Adj. Firme", "Contratos", "# Ofertas",
                    ]
                    co_display["Fecha Adj. Firme"] = pd.to_datetime(
                        co_display["Fecha Adj. Firme"], errors="coerce"
                    ).dt.strftime("%Y-%m-%d")
                    co_display = co_display.sort_values("Fecha Adj. Firme", ascending=False)

                    co_display["🔗 SICOP"] = co_display["Procedimiento"].apply(
                        lambda p: "https://www.sicop.go.cr/app/module/bid/public/tenders" if pd.notna(p) else None
                    )

                    procedure_detail.dataframe_with_open(
                        co_display, "con_sin_op", "Procedimiento", _open_procedure,
                        use_container_width=True, hide_index=True, height=600,
                        column_config={
                            "Descripción": st.column_config.TextColumn(width="large"),
                            "🔗 SICOP": st.column_config.LinkColumn("🔗 SICOP", display_text="Buscar"),
                        },
                    )

                    csv_co = co_display.to_csv(index=False).encode("utf-8")
                    st.download_button("📥 Descargar (CSV)", csv_co,
                                       "contrato_sin_op.csv", "text/csv", key="dl_con_no_op")

                    ch1, ch2 = st.columns(2)
                    with ch1:
                        st.subheader("Por Tipo de Procedimiento")
                        tipo_co = con_no_op.groupby("tipo procedimiento").size().reset_index(name="Cantidad")
                        tipo_co = tipo_co.sort_values("Cantidad", ascending=False)
                        fig_co_tipo = px.bar(tipo_co, x="Cantidad", y="tipo procedimiento", orientation="h",
                                             labels={"tipo procedimiento": ""},
                                             color="Cantidad", color_continuous_scale="Blues")
                        fig_co_tipo.update_layout(yaxis={"categoryorder": "total ascending"},
                                                  coloraxis_showscale=False,
                                                  height=max(300, len(tipo_co) * 35))
                        st.plotly_chart(fig_co_tipo, use_container_width=True)

                    with ch2:
                        st.subheader("Por Categoría")
                        cat_co = con_no_op.groupby("categoría").size().reset_index(name="Cantidad")
                        cat_co = cat_co.sort_values("Cantidad", ascending=False).head(15)
                        fig_co_cat = px.bar(cat_co, x="Cantidad", y="categoría", orientation="h",
                                            labels={"categoría": ""},
                                            color="Cantidad", color_continuous_scale="Greens")
                        fig_co_cat.update_layout(yaxis={"categoryorder": "total ascending"},
                                                 coloraxis_showscale=False,
                                                 height=max(300, len(cat_co) * 35))
                        st.plotly_chart(fig_co_cat, use_container_width=True)
                else:
                    st.info("No hay procedimientos en esta etapa con los filtros actuales.")


# ══════════════════════════════════════════════════════════════════════════════
# TAB: CORRELACIONES LEGALES
# ══════════════════════════════════════════════════════════════════════════════

with tab_legal:
    if tab_legal.open:
        help_ui.term_row(["correlacion_legal", "fuente"])
        data_provenance.render("legal", scope_text=_institution_scope_label)
        st.caption(
            "Indicadores superiores: leyes del catálogo nacional y casos, informes y "
            f"correlaciones de {inst_label}. No aplican los filtros principales de año, "
            "tipo ni categoría. Mostrar nueve municipalidades y Jurisdicción solo afectan "
            "la tabla de casos, no los indicadores superiores. El tipo de correlación "
            "solo filtra su tabla y mapa."
        )
        if legal_source_error:
            st.error(legal_source_error + " Los conteos de esta vista no están disponibles.")

        render_section_intro(
            "⚖️",
            "Informes y Correlaciones Legales",
            "Análisis cruzado de leyes, casos judiciales e informes de fiscalización "
            "publicados por la Contraloría General de la República. Los informes "
            "corresponden a la municipalidad seleccionada y las correlaciones usan "
            "coincidencias institucionales.",
        )

        # ── Load CSV data ──
        @st.cache_data(ttl=3600)
        def _compute_correlations(_laws, _cases, _audit, institution_id, data_version):
            correlations = []
            corr_id = 0

            # 1. Audit → Law (laws cited in audit findings)
            for _, finding in _audit.iterrows():
                cited = str(finding.get("leyes_citadas", ""))
                if not cited or cited == "nan":
                    continue
                for _, law in _laws.iterrows():
                    law_num = str(law.get("numero_ley", ""))
                    if law_num and law_num in cited:
                        corr_id += 1
                        correlations.append({
                            "id": corr_id,
                            "Fuente A": "Informe CGR",
                            "ID A": finding.get("numero_informe", ""),
                            "Título A": str(finding.get("titulo_informe", ""))[:60],
                            "Fuente B": "Ley",
                            "ID B": law_num,
                            "Título B": str(law.get("titulo", ""))[:60],
                            "Tipo": "Cita Legal en Informe",
                            "Confianza": 0.95,
                            "Método": "rule_based",
                            "Evidencia": f"Informe cita {law_num}",
                        })

            # 2. Case → Law (laws cited in judicial cases)
            for _, case in _cases.iterrows():
                cited = str(case.get("leyes_citadas", ""))
                if not cited or cited == "nan":
                    continue
                for _, law in _laws.iterrows():
                    law_num = str(law.get("numero_ley", ""))
                    if law_num and law_num in cited:
                        corr_id += 1
                        correlations.append({
                            "id": corr_id,
                            "Fuente A": "Caso Judicial",
                            "ID A": case.get("numero_expediente", ""),
                            "URL A": case.get("url_nexus", ""),
                            "Título A": str(case.get("materia", "") or case.get("tribunal", ""))[:60],
                            "Fuente B": "Ley",
                            "ID B": law_num,
                            "Título B": str(law.get("titulo", ""))[:60],
                            "Tipo": "Cita Legal en Caso",
                            "Confianza": 0.95,
                            "Método": "rule_based",
                            "Evidencia": f"Caso cita {law_num}",
                        })

            # 3. Audit ↔ Case. A bare "same institution" link would pair every report with
            # every case, so require a shared SICOP procedure (strong) or a shared law (weak,
            # limited to the most recent cases per report).
            def _split_refs(value):
                text = str(value or "")
                return {part.strip() for part in text.replace(";", ",").split(",") if part.strip() and part.strip() != "nan"}

            recent_cases = (
                _cases.sort_values("fecha_resolucion", ascending=False)
                if "fecha_resolucion" in _cases.columns else _cases
            )
            for _, finding in _audit.iterrows():
                inst_a = str(finding.get("cedula_institucion", ""))
                if not inst_a or inst_a == "nan":
                    continue
                finding_procedures = _split_refs(finding.get("procedimientos_relacionados"))
                finding_laws = _split_refs(finding.get("leyes_citadas"))
                shared_law_links = 0
                for _, case in recent_cases.iterrows():
                    if inst_a != str(case.get("cedula_institucion", "")):
                        continue
                    shared_procedures = finding_procedures & _split_refs(case.get("procedimiento_sicop"))
                    shared_laws = finding_laws & _split_refs(case.get("leyes_citadas"))
                    if shared_procedures:
                        link_type, confidence = "Mismo Procedimiento SICOP", 0.90
                        evidence = "Procedimiento compartido: " + ", ".join(sorted(shared_procedures))
                    elif shared_laws and shared_law_links < 3:
                        shared_law_links += 1
                        link_type, confidence = "Misma Institución y Ley", 0.70
                        evidence = (
                            f"Institución: {finding.get('nombre_institucion', '')} · "
                            f"Ley compartida: {', '.join(sorted(shared_laws))}"
                        )
                    else:
                        continue
                    corr_id += 1
                    correlations.append({
                        "id": corr_id,
                        "Fuente A": "Informe CGR",
                        "ID A": finding.get("numero_informe", ""),
                        "Título A": str(finding.get("titulo_informe", ""))[:60],
                        "Fuente B": "Caso Judicial",
                        "ID B": case.get("numero_expediente", ""),
                        "URL B": case.get("url_nexus", ""),
                        "Título B": str(case.get("materia", "") or case.get("tribunal", ""))[:60],
                        "Tipo": link_type,
                        "Confianza": confidence,
                        "Método": "rule_based",
                        "Evidencia": evidence,
                    })

            return pd.DataFrame(correlations) if correlations else pd.DataFrame()

        cases_df = all_cases_df[all_cases_df["cedula_institucion"] == str(cedula)].copy()
        corr_df = _compute_correlations(
            laws_df, cases_df, audit_df, cedula,
            data_files_version("nexus_cases.csv") + data_files_version("contraloria_informes.csv"),
        )
        cgr_urls = dict(zip(audit_df["numero_informe"], audit_df["url_oficial"]))

        # ── KPIs ──
        kl1, kl2, kl3, kl4 = st.columns(4)
        kl1.metric("📜 Leyes", len(laws_df) if not legal_source_error else "N/D")
        kl2.metric("⚖️ Casos Judiciales", len(cases_df) if not legal_source_error else "N/D")
        kl3.metric("🔍 Informes CGR", len(audit_df) if not legal_source_error else "N/D")
        kl4.metric("🔗 Correlaciones", len(corr_df) if not legal_source_error else "N/D")

        st.markdown("---")

        sub_laws, sub_cases, sub_audit, sub_corr = st.tabs([
            "📜 Leyes (SINALEVI)", "⚖️ Casos (Nexus)",
            "🔍 Informes (Contraloría)", "🔗 Correlaciones"
        ], key="dashboard_legal_page", on_change="rerun")

        # ── Sub-tab: Leyes ──
        with sub_laws:
            if sub_laws.open:
                st.subheader("📜 Marco Legal — SINALEVI")
                laws_disp = laws_df[["numero_ley", "titulo", "tipo", "organo_emisor",
                                      "fecha_publicacion", "estado", "materia"]].copy()
                laws_disp.columns = ["Número", "Título", "Tipo", "Órgano Emisor",
                                      "Fecha Publicación", "Estado", "Materia"]
                render_dataframe(laws_disp, use_container_width=True, hide_index=True)

                sel_law = st.selectbox(
                    "Ver detalle de ley:",
                    list(laws_df.index),
                    format_func=lambda index: (
                        f"{display_text(laws_df.loc[index, 'numero_ley'])} — "
                        f"{display_text(laws_df.loc[index, 'titulo'])}"
                    ),
                    key="legal_law_sel",
                )
                if sel_law is not None:
                    d = laws_df.loc[sel_law]
                    col1, col2 = st.columns(2)
                    col1.markdown(f"**Número:** {display_text(d.get('numero_ley'), field='numero_ley')}")
                    col1.markdown(f"**Tipo:** {display_text(d.get('tipo'), field='tipo')}")
                    col1.markdown(f"**Estado:** {display_text(d.get('estado'), field='estado')}")
                    col2.markdown(f"**Órgano emisor:** {display_text(d.get('organo_emisor'), field='organo_emisor')}")
                    col2.markdown(f"**Fecha publicación:** {display_text(d.get('fecha_publicacion'), field='fecha_publicacion')}")
                    col2.markdown(f"**Materia:** {display_text(d.get('materia'), field='materia')}")
                    if pd.notna(d.get("resumen")):
                        st.markdown(f"**Resumen:** {display_text(d['resumen'])}")
                    if pd.notna(d.get("etiquetas")):
                        st.markdown(f"**Etiquetas:** {display_text(d['etiquetas'])}")

        # ── Sub-tab: Casos ──
        with sub_cases:
            if sub_cases.open:
                st.subheader("⚖️ Casos Judiciales — Nexus")
                st.caption(
                    "Resoluciones judiciales del Poder Judicial (Nexus PJ) que mencionan a la municipalidad "
                    "en asuntos de contratación pública. Se muestran solo metadatos y el enlace oficial; "
                    "las resoluciones pueden contener datos personales y deben consultarse en la fuente."
                )
                show_all_cases = st.toggle(
                    "Mostrar las nueve municipalidades", value=False, key="legal_cases_all"
                )
                view_cases = (all_cases_df if show_all_cases else cases_df).copy()
                view_cases["fecha_resolucion"] = pd.to_datetime(
                    view_cases["fecha_resolucion"], errors="coerce"
                )
                view_cases = view_cases.sort_values("fecha_resolucion", ascending=False)

                jurisdictions = sorted(view_cases["jurisdiccion"].dropna().unique())
                sel_jurisdictions = st.multiselect(
                    "Jurisdicción", jurisdictions, placeholder="Todas", key="legal_cases_jur"
                )
                if sel_jurisdictions:
                    view_cases = view_cases[view_cases["jurisdiccion"].isin(sel_jurisdictions)]

                analytical_context.activate(replace(
                    _scope_legal,
                    institution="Nueve municipalidades" if show_all_cases else inst_label,
                    filters=(("Jurisdicción", ", ".join(sel_jurisdictions) or "Todas"),),
                    updated=("No disponible como fecha unificada de las nueve municipalidades"
                             if show_all_cases else _scope_legal.updated),
                ), bar=True)
                if view_cases.empty:
                    st.info("Resoluciones no disponibles por error de carga." if legal_source_error
                            else "No hay resoluciones de Nexus para la selección actual.")
                else:
                    cases_disp = view_cases[[
                        "numero_expediente", "numero_resolucion", "tipo_caso", "tribunal", "jurisdiccion",
                        "nombre_institucion", "fecha_resolucion", "leyes_citadas",
                        "procedimiento_sicop", "materia",
                    ]].copy()
                    cases_disp.columns = ["Expediente", "Resolución", "Tipo", "Tribunal", "Jurisdicción",
                                          "Institución", "Fecha", "Leyes citadas",
                                          "Procedimientos SICOP", "Tema"]
                    cases_disp["Fecha"] = cases_disp["Fecha"].dt.strftime("%Y-%m-%d")
                    cases_disp["🔗 Nexus"] = [_nexus_url(url) for url in view_cases["url_nexus"]]
                    st.caption(f"Mostrando **{len(cases_disp):,}** resoluciones")
                    render_dataframe(cases_disp, use_container_width=True, hide_index=True,
                                 column_config={
                                     "🔗 Nexus": st.column_config.LinkColumn(
                                         "🔗 Nexus", display_text="Ver en Nexus"
                                     ),
                                 })
                    st.download_button(
                        "📥 Descargar casos (CSV)",
                        cases_disp.to_csv(index=False).encode("utf-8"),
                        "casos_nexus.csv", "text/csv", key="dl_nexus_cases",
                    )

                    case_labels = {
                        row["id"]: (
                            f"{display_text(row['numero_expediente'])} · {display_text(row['tribunal'])} · "
                            f"{format_date(row['fecha_resolucion'])}"
                            + (f" · {display_text(row['nombre_institucion'])}" if show_all_cases else "")
                        )
                        for _, row in view_cases.iterrows()
                    }
                    sel_case = st.selectbox(
                        "Ver detalle de caso:",
                        list(case_labels),
                        format_func=lambda case_id: case_labels[case_id],
                        key="legal_case_sel",
                    )
                    if sel_case:
                        d = view_cases[view_cases["id"] == sel_case].iloc[0]

                        def _value(field):
                            return display_text(d.get(field), field=field)

                        col1, col2 = st.columns(2)
                        col1.markdown(f"**Expediente:** {_value('numero_expediente')}")
                        col1.markdown(f"**Resolución N°:** {_value('numero_resolucion')}")
                        col1.markdown(f"**Tribunal:** {_value('tribunal')}")
                        col1.markdown(f"**Jurisdicción:** {_value('jurisdiccion')}")
                        col2.markdown(f"**Tipo:** {_value('tipo_caso')}")
                        col2.markdown(f"**Fecha de resolución:** {format_date(d['fecha_resolucion'])}")
                        col2.markdown(f"**Institución:** {_value('nombre_institucion')}")
                        col2.markdown(f"**Términos de contratación:** {_value('etiquetas')}")
                        if _value("materia") != MissingReason.SOURCE.value:
                            st.markdown(f"**Tema:** {_value('materia')}")
                        if _value("leyes_citadas") != MissingReason.SOURCE.value:
                            st.markdown(f"**Leyes citadas:** {_value('leyes_citadas')}")
                        if _value("procedimiento_sicop") != MissingReason.SOURCE.value:
                            st.markdown(f"**Procedimientos SICOP mencionados:** {_value('procedimiento_sicop')}")
                        nexus_link = _nexus_url(d.get("url_nexus"))
                        if nexus_link:
                            st.markdown(f"**Enlace oficial:** [Poder Judicial]({nexus_link})")

        # ── Sub-tab: Informes CGR ──
        with sub_audit:
            if sub_audit.open:
                st.subheader("🔍 Informes de Fiscalización — Contraloría")
                st.caption(f"Fuente oficial de la CGR · Entidad activa: {inst_label}")
                audit_disp = audit_df[["numero_informe", "titulo_informe", "tipo_auditoria",
                                       "area_auditoria", "fecha_informe", "periodo_fiscal",
                                       "proceso", "url_oficial"]].copy()
                audit_disp.columns = ["Informe", "Asunto", "Tipo documental", "Área emisora",
                                      "Fecha", "Año", "Proceso", "🔗 CGR"]
                render_dataframe(audit_disp, use_container_width=True, hide_index=True,
                             column_config={
                                 "🔗 CGR": st.column_config.LinkColumn(
                                     "🔗 CGR", display_text="Ver informe oficial"
                                 ),
                             })

                if audit_df.empty:
                    st.info("Informes no disponibles por error de carga." if legal_source_error
                            else "La búsqueda oficial de la CGR no registra informes de fiscalización para esta entidad.")
                sel_report = st.selectbox(
                    "Ver detalle del informe:",
                    list(audit_df.index),
                    format_func=lambda index: (
                        f"{display_text(audit_df.loc[index, 'numero_informe'])} — "
                        f"{display_text(audit_df.loc[index, 'titulo_informe'])}"
                    ),
                    key="legal_audit_sel",
                ) if not audit_df.empty else None
                if sel_report is not None:
                    match = audit_df.loc[[sel_report]]
                    if len(match) > 0:
                        d = match.iloc[0]
                        col1, col2 = st.columns(2)
                        col1.markdown(f"**Informe:** {display_text(d.get('numero_informe'), field='numero_informe')}")
                        col1.markdown(f"**Fecha de emisión:** {display_text(d.get('fecha_informe'), field='fecha_informe')}")
                        col1.markdown(f"**Tipo documental:** {display_text(d.get('tipo_auditoria'), field='tipo_auditoria')}")
                        col2.markdown(f"**Institución:** {display_text(d.get('nombre_institucion'), field='nombre_institucion')}")
                        col2.markdown(f"**Área emisora:** {display_text(d.get('area_auditoria'), field='area_auditoria')}")
                        col2.markdown(f"**Proceso:** {display_text(d.get('proceso'), field='proceso')}")
                        st.markdown(f"**Asunto:** {display_text(d.get('titulo_informe'), field='titulo_informe')}")
                        cgr_link = _cgr_url(d.get("url_oficial"))
                        if cgr_link:
                            st.markdown(f"**Enlace oficial:** [Contraloría General de la República]({cgr_link})")

        # ── Sub-tab: Correlaciones ──
        with sub_corr:
            if sub_corr.open:
                st.subheader("🔗 Red de Correlaciones")

                if len(corr_df) > 0:
                    # Summary metrics
                    type_counts = corr_df["Tipo"].value_counts()
                    cols_metric = st.columns(len(type_counts))
                    for i, (t, cnt) in enumerate(type_counts.items()):
                        cols_metric[i].metric(t, cnt)

                    # Filter by type
                    sel_corr_type = st.multiselect(
                        "Filtrar por tipo:", type_counts.index.tolist(),
                        default=type_counts.index.tolist(), key="legal_corr_type",
                    )
                    filtered_corr = corr_df[corr_df["Tipo"].isin(sel_corr_type)]
                    analytical_context.activate(replace(
                        _scope_legal, filters=(("Tipos de correlación", ", ".join(sel_corr_type) or "Ninguno"),),
                    ), bar=True)

                    # Build link columns for sources
                    def _corr_url(row, source_col, id_col, url_col):
                        src = row[source_col]
                        ref = row[id_col]
                        if src == "Caso Judicial":
                            url = row.get(url_col)
                            return url if isinstance(url, str) and url.startswith("http") else None
                        elif src == "Informe CGR":
                            return _cgr_url(cgr_urls.get(ref))
                        return None

                    disp_corr = filtered_corr[["Fuente A", "ID A", "Título A",
                                                "Fuente B", "ID B", "Título B",
                                                "Tipo", "Confianza", "Evidencia"]].copy()
                    disp_corr["🔗 Fuente A"] = filtered_corr.apply(
                        lambda r: _corr_url(r, "Fuente A", "ID A", "URL A"), axis=1
                    )
                    disp_corr["🔗 Fuente B"] = filtered_corr.apply(
                        lambda r: _corr_url(r, "Fuente B", "ID B", "URL B"), axis=1
                    )
                    render_dataframe(
                        disp_corr,
                        use_container_width=True, hide_index=True,
                        column_config={
                            "🔗 Fuente A": st.column_config.LinkColumn(
                                "🔗 Fuente A", display_text="Ver detalle"
                            ),
                            "🔗 Fuente B": st.column_config.LinkColumn(
                                "🔗 Fuente B", display_text="Ver detalle"
                            ),
                        },
                    )

                    # Visual network
                    st.subheader("Mapa de Correlaciones")

                    def _source_link_label(source_name):
                        if source_name == "Caso Judicial":
                            return "Poder Judicial"
                        if source_name == "Informe CGR":
                            return "Contraloría"
                        return source_name

                    for _, row in filtered_corr.iterrows():
                        conf = row["Confianza"]
                        emoji = "🟢" if conf >= 0.9 else "🟡" if conf >= 0.6 else "🔴"
                        link_a = _corr_url(row, "Fuente A", "ID A", "URL A")
                        link_b = _corr_url(row, "Fuente B", "ID B", "URL B")
                        label_a = _source_link_label(row["Fuente A"])
                        label_b = _source_link_label(row["Fuente B"])
                        source_a = f"[{label_a}]({link_a})" if link_a else f"**{label_a}**"
                        source_b = f"[{label_b}]({link_b})" if link_b else f"**{label_b}**"
                        st.markdown(
                            f"{emoji} {source_a} `{row['Título A']}` "
                            f"↔ {source_b} `{row['Título B']}` "
                            f"— _{row['Tipo']}_ ({conf:.0%})"
                        )

                    # Law citation frequency
                    st.markdown("---")
                    st.subheader("📊 Leyes más citadas")
                    law_cites = corr_df[corr_df["Fuente B"] == "Ley"]["ID B"].value_counts()
                    if len(law_cites) > 0:
                        cite_df = law_cites.reset_index()
                        cite_df.columns = ["Ley", "Citas"]
                        fig_cite = px.bar(
                            cite_df, x="Ley", y="Citas",
                            title="Frecuencia de Citas por Ley",
                            color="Citas", color_continuous_scale="Reds",
                        )
                        fig_cite.update_layout(height=400, coloraxis_showscale=False)
                        st.plotly_chart(fig_cite, use_container_width=True)
                else:
                    st.info("Correlaciones no disponibles por error de carga." if legal_source_error
                            else "No se encontraron correlaciones.")

# ══════════════════════════════════════════════════════════════════════════════
# TAB: GLOSARIO
# ══════════════════════════════════════════════════════════════════════════════

with tab_glosario:
    if tab_glosario.open:

        render_section_intro(
            "📖",
            "Glosario de Tipos de Procedimiento",
            "Referencia rápida de los tipos de procedimiento de contratación pública "
            "que aparecen en los datos de SICOP. Se incluyen tanto figuras de la "
            "legislación anterior como las establecidas por la Ley General de "
            "Contratación Pública (LGCP).",
        )

        st.subheader("📚 Fuentes de Datos")
        data_provenance.render("todas", expanded=True, scope_text=_institution_scope_label)

        st.markdown("---")

        st.subheader("ℹ️ Ayuda contextual: términos usados en el tablero")
        st.caption(
            "Estas son las definiciones que aparecen en los botones «ℹ» y en los textos de ayuda. "
            "Las que dicen «Requiere validación» no están respaldadas todavía por la documentación "
            "del proyecto y se muestran como pendientes, sin inventar un significado."
        )
        with st.expander("Ver los términos y el estado de cada definición", expanded=False):
            render_dataframe(
                help_ui.glossary_dataframe(), hide_index=True, use_container_width=True,
                column_config={
                    "Término": st.column_config.TextColumn(width="medium"),
                    "Qué significa": st.column_config.TextColumn(width="large"),
                    "Estado de la definición": st.column_config.TextColumn(width="medium"),
                    "Pendiente de validar": st.column_config.TextColumn(width="large"),
                    "Respaldo": st.column_config.TextColumn(width="large"),
                },
            )

        st.markdown("---")

        st.subheader("🔍 Glosario Interactivo - Buscar Términos")

        search_input = st.text_input(
            "Busca un término específico:",
            placeholder="e.g., 'adjudicación', 'concentración', 'SLA'",
            key="main_glossary_search"
        )

        if search_input:
            results = search_glossary(search_input)
            if results:
                st.success(f"✅ Se encontraron {len(results)} término(s)")
                search_results_df = pd.DataFrame([
                    {
                        "Término": f"{entry['icon']} {entry['term']}",
                        "Definición": entry['definition'],
                        "Sección": entry['section'],
                    }
                    for entry in results
                ])
                render_dataframe(search_results_df, hide_index=True, use_container_width=True,
                            column_config={
                                "Término": st.column_config.TextColumn(width="small"),
                                "Definición": st.column_config.TextColumn(width="large"),
                                "Sección": st.column_config.TextColumn(width="medium"),
                            })
            else:
                st.info(f"❌ No se encontraron términos con '{search_input}'. Intenta con otra búsqueda.")

        with st.expander("📋 Ver todos los términos", expanded=True):
            glossary_df = build_glossary_dataframe()
            render_dataframe(glossary_df, hide_index=True, use_container_width=True,
                         column_config={
                             "Término": st.column_config.TextColumn(width="medium"),
                             "Definición": st.column_config.TextColumn(width="large"),
                             "Sección": st.column_config.TextColumn(width="medium"),
                         })

        st.markdown("---")

        st.header("💰 Umbrales de Montos por Tipo de Procedimiento")
        st.markdown("""
    Montos máximos (en colones) que definen el tipo de procedimiento ordinario
    aplicable según el año, régimen y tipo de objeto contractual.
    """)

        umbrales_data = pd.DataFrame([
            (2025, "Ordinario", "Bienes y Servicios", 64_804_338, 233_449_258, 233_449_258),
            (2025, "Ordinario", "Obras", 174_473_216, 697_892_648, 697_892_648),
            (2026, "Ordinario", "Bienes y Servicios", 64_559_795, 258_239_178, 258_239_178),
        ], columns=["Año", "Régimen", "Tipo Objeto", "Licitación Reducida Hasta (₡)",
                    "Licitación Menor Hasta (₡)", "Licitación Mayor Desde (₡)"])

        render_dataframe(umbrales_data, hide_index=True, use_container_width=True,
                     column_config={
                         "Año": st.column_config.NumberColumn(format="%d"),
                         "Licitación Reducida Hasta (₡)": st.column_config.NumberColumn(format="₡%,.0f"),
                         "Licitación Menor Hasta (₡)": st.column_config.NumberColumn(format="₡%,.0f"),
                         "Licitación Mayor Desde (₡)": st.column_config.NumberColumn(format="₡%,.0f"),
                     })


if _logo_path.exists():
    st.markdown(
        f'<footer class="observador-footer"><img id="fa-footer-logo" '
        f'src="data:image/svg+xml;base64,{_logo_b64}" alt="FA logo"/></footer>',
        unsafe_allow_html=True,
    )

# Publish only results authorized for the current page; never pass source tables.
if tab_exec.open or (tab_gasto.open and subtab_adj.open):
    _assistant_catalog.metric(
        "gasto_total", "Gasto adjudicado firme", total_monto if with_monto else None, "CRC",
        ("gasto", "monto total", "spending", "expense", "total"),
        "SICOP / Resumen Ejecutivo / Gasto", _assistant_scope,
        "Suma existente de monto_total_crc por procedimiento unico. Se prefieren ordenes "
        "de pedido positivas; en su ausencia se usa el monto de adjudicacion API.",
    )
    _assistant_catalog.metric(
        "procedimientos_visibles", "Procedimientos adjudicados mostrados", n_procs_all, "registros",
        ("registros", "records", "procedimientos", "adjudicaciones"),
        "SICOP / Barra de estado / Procedimientos adjudicados", _assistant_scope,
        "Procedimientos unicos del universo adjudicado filtrado, no filas de ofertas.",
    )

if tab_exec.open:
    _assistant_catalog.metric(
        "anomalias_resumen", "Anomalias del resumen",
        summary_anomaly_count if len(summary_with_amounts) >= 10 else None, "registros",
        ("anomalias", "anomalies"), "SICOP / Resumen Ejecutivo / Anomalias", _assistant_scope,
        "Reglas globales y por tipo sobre montos positivos; se requieren al menos 10 "
        "procedimientos. Con menos de 10 se muestra no evaluado, no ausencia de anomalias.",
    )
    _assistant_catalog.metric(
        "tasa_anomalias_resumen", "Tasa de anomalias del resumen",
        summary_anomaly_pct if len(summary_with_amounts) >= 10 else None, "%",
        ("tasa de anomalias", "porcentaje de anomalias", "porcentaje anomalias",
         "percentage anomalies", "percentage of anomalies", "anomaly rate"),
        "SICOP / Resumen Ejecutivo / Tasa de Anomalias", _assistant_scope,
        "Porcentaje ya calculado sobre procedimientos con monto positivo; al menos 10 requeridos.",
    )
    _assistant_catalog.metric(
        "cartera_resumen", "Cartera de procedimientos",
        summary_backlog_pct if not tables["detalle_pliego"].empty else None, "%",
        ("cartera", "backlog percentage"), "SICOP / Resumen Ejecutivo / Cartera",
        "Alcance mixto del indicador existente: sin adjudicar de toda la institucion "
        "frente a adjudicaciones con filtros principales.",
        "Porcentaje existente de recepcion de ofertas institucional / "
        "(adjudicados filtrados + sin adjudicar institucionales). No es una comparacion "
        "homogenea bajo los filtros; no demuestra incumplimiento.",
    )
    _assistant_catalog.chart(
        "etapas_resumen", "Procedimientos por etapa abierta", stage_df, "Etapa", "Procedimientos",
        ("procedimientos", "records", "count"), ("etapa", "etapas", "stage", "stages"),
        "registros", "SICOP / Resumen Ejecutivo / Etapas abiertas",
        "Estado sin adjudicar institucional, sin filtros principales; contrato sin orden "
        "con filtros principales. No sumar como universo homogeneo.",
    )
    _assistant_catalog.metric(
        "proveedores_resumen", "Proveedores adjudicados unicos", n_prov, "registros",
        ("proveedores", "suppliers"), "SICOP / Resumen Ejecutivo / Proveedores",
        _assistant_scope, "Identidades distintas ya calculadas del registro adjudicado.",
    )
    if concentration_available:
        _assistant_catalog.metric(
            "concentracion_resumen", "Concentracion Top 10", summary_top10_share, "%",
            ("concentracion", "concentration", "top 10 concentration"),
            "SICOP / Resumen Ejecutivo / Concentracion Top 10", _assistant_scope,
            "Participacion ya calculada de los 10 mayores proveedores sobre montos positivos reconciliados.",
        )
    _assistant_catalog.metric(
        "recepcion_resumen", "En recepcion de ofertas",
        summary_receiving_offers if not tables["detalle_pliego"].empty else None, "registros",
        ("recepcion de ofertas", "receiving offers"), "SICOP / Resumen Ejecutivo / Recepcion",
        "Universo institucional sin adjudicar: NO aplica anos, tipos ni categorias principales.",
        "Clasificacion existente que prioriza estado oficial; cierre de recepcion solo como respaldo.",
    )

if tab_gasto.open and subtab_oferentes.open:
    for key, label, value, unit, aliases in (
        ("proveedores_cantidad", "Proveedores", total_ofer, "registros", ("proveedores", "suppliers")),
        ("proveedores_gasto", "Gasto total de proveedores", total_gasto, "CRC",
         ("gasto total", "gasto", "spending", "total")),
        ("proveedores_promedio", "Gasto promedio por proveedor", avg_gasto, "CRC",
         ("gasto promedio", "average supplier spending")),
        ("proveedores_categorias", "Categorias activas", cats_activas, "registros",
         ("categorias activas", "active categories")),
    ):
        _assistant_catalog.metric(
            key, label, value, unit, aliases, "SICOP / Proveedores / Mercado institucional",
            _assistant_scope + " La búsqueda, naturaleza jurídica y selección de proveedor no se aplican al mercado.",
            "Resultado existente de market_agg/market_ofer; los montos no reconciliados no se imputan.",
        )
    _assistant_catalog.chart(
        "proveedores_ranking", "Proveedores de la búsqueda por gasto", prov_agg,
        "nombre proveedor", "monto_total", ("monto", "gasto", "spending", "amount"),
        ("proveedor", "proveedores", "supplier", "suppliers"), "CRC",
        "SICOP / Proveedores / Resultados de búsqueda",
        f"{_assistant_scope} Búsqueda: {prov_text or 'sin restricción'}. "
        f"Naturaleza jurídica: {', '.join(sel_kinds) or 'todas'}. No es el mercado institucional completo.",
    )

if tab_gasto.open and subtab_bidders.open:
    for key, label, value, aliases in (
        ("oferentes_cantidad", "Oferentes unicos", unique_bidders, ("oferentes", "bidders")),
        ("oferentes_procedimientos", "Procedimientos con ofertas", procedures_with_bids,
         ("procedimientos con ofertas", "procedures with bids")),
        ("oferentes_presentaciones", "Presentaciones", len(bid_submissions),
         ("presentaciones", "submissions")),
        ("oferentes_lineas", "Lineas ofertadas", len(bids), ("lineas ofertadas", "bid lines", "records", "registros")),
    ):
        _assistant_catalog.metric(
            key, label, value, "registros", aliases, "Hacienda-SICOP / Oferentes",
            _assistant_scope + " Ofertas asociadas a los procedimientos adjudicados seleccionados.",
            "Indicador existente de bids o bid_submissions. Cobertura historica de ofertas limitada.",
        )

if tab_gasto.open and subtab_adj_sin_con.open:
    _assistant_catalog.metric(
        "adjudicado_sin_contrato", "Adjudicado sin contrato", len(adj_no_con), "registros",
        ("adjudicado sin contrato", "procedimientos", "registros", "records"),
        "SICOP / Adjudicado sin Contrato", _assistant_scope,
        "Procedimientos unicos sin contrato en los archivos cargados; no prueba ausencia real de contrato.",
    )

if tab_ofertas.open and subtab_con_sin_op.open:
    _assistant_catalog.metric(
        "contrato_sin_orden", "Contrato sin orden de pedido", len(con_no_op), "registros",
        ("contrato sin orden", "procedimientos", "registros", "records"),
        "SICOP / Contrato sin Orden de Pedido", _assistant_scope,
        "Procedimientos unicos con contrato y sin orden en archivos cargados; no prueba ausencia real de orden.",
    )

if tab_legal.open and legal_source_error is None:
    _assistant_catalog.freshness = "No disponible como fecha unificada de actualizacion legal"
    for key, label, value, aliases in (
        ("legal_leyes", "Leyes del catalogo", len(laws_df), ("leyes", "laws")),
        ("legal_casos_institucion", "Casos judiciales de la institucion", len(cases_df),
         ("casos judiciales de la institucion", "institution cases")),
        ("legal_informes", "Informes CGR", len(audit_df), ("informes", "reports")),
        ("legal_correlaciones", "Correlaciones institucionales", len(corr_df),
         ("correlaciones institucionales", "institution correlations")),
    ):
        _assistant_catalog.metric(
            key, label, value, "registros", aliases, "Correlaciones Legales / Indicadores",
            "Leyes: catalogo comun; casos e informes: institucion. NO aplican anos, tipos "
            "ni categorias principales; los indicadores superiores no cambian con filtros locales.",
            "Conteo de metadatos cargados; no equivale a incumplimientos ni conclusiones legales.",
            freshness="No disponible como fecha unificada de actualizacion legal",
        )
    if sub_cases.open:
        _assistant_catalog.metric(
            "legal_casos_visibles", "Resoluciones mostradas", len(view_cases), "registros",
            ("casos", "resoluciones", "records", "registros", "cases"),
            "Nexus PJ / Tabla de resoluciones",
            f"Nueve municipalidades: {show_all_cases}; jurisdicciones: {sel_jurisdictions or 'Todas'}. "
            "NO aplican anos, tipos ni categorias principales.",
            "Filas de view_cases despues de los filtros locales; solo metadatos.",
            freshness="No disponible como fecha unificada de actualizacion legal",
        )
    if sub_corr.open:
        _assistant_catalog.metric(
            "legal_correlaciones_visibles", "Correlaciones mostradas",
            len(filtered_corr) if not corr_df.empty else 0, "registros",
            ("correlaciones", "records", "registros", "correlations"),
            "Correlaciones Legales / Red de Correlaciones",
            f"Institucion; tipos de correlacion: {st.session_state.get('legal_corr_type', [])}. "
            "NO aplican filtros principales de ano, tipo ni categoria.",
            "Filas tras filtro local. Enlaces por reglas, no causalidad; pesos no son probabilidades.",
            freshness="No disponible como fecha unificada de actualizacion legal",
        )

_assistant_page = st.session_state["dashboard_active_page"]
_assistant_filter_items = [
    ("Institucion", inst_label),
    ("Anos principales", ", ".join(str(year) for year in sorted(sel_years)) or "Todos los disponibles en SICOP y CGR"),
    ("Sin fecha o dimension", "Incluidos" if include_unknown else "Excluidos"),
    ("Tipos principales", ", ".join(sorted(sel_tipos)) or "Todos"),
    ("Categorias principales", ", ".join(sorted(sel_categorias)) or "Todas"),
]
_assistant_local_keys = []
if tab_gasto.open:
    _assistant_page += " / " + st.session_state["dashboard_gasto_page"]
    if subtab_adj.open:
        _assistant_local_keys = ["anual_temporal", "anual_cat", "anual_tipo", "anual_top50",
                                 "anual_detail", "prov_slider", "cgr_sub_conf"]
    elif subtab_anomalias.open:
        _assistant_local_keys = ["anual_anom"]
    elif subtab_oferentes.open:
        _assistant_local_keys = ["dashboard_selected_provider"]
elif tab_cgr.open:
    _assistant_page += " / " + st.session_state.get(f"dashboard_cgr_page_{cedula}", "Sin datos")
    if st.session_state.get(f"dashboard_cgr_page_{cedula}") == "📋 Detalle por cuenta":
        _assistant_local_keys = [
            f"cgr_detail_year_{cedula}", f"cgr_flow_{cedula}",
            f"cgr_account_search_{cedula}", f"cgr_account_level_{cedula}",
        ]
elif tab_ofertas.open:
    _assistant_page += " / " + st.session_state["dashboard_etapas_page"]
    _assistant_local_keys = ["of_status", "of_tipos", "of_cats"] if subtab_sin_adj.open else []
elif tab_legal.open:
    _assistant_page += " / " + st.session_state["dashboard_legal_page"]
    if sub_laws.open:
        _assistant_local_keys = ["legal_law_sel"]
    elif sub_cases.open:
        _assistant_local_keys = ["legal_cases_all", "legal_cases_jur", "legal_case_sel"]
    elif sub_audit.open:
        _assistant_local_keys = ["legal_audit_sel"]
    elif sub_corr.open:
        _assistant_local_keys = ["legal_corr_type"]
for _assistant_key in _assistant_local_keys:
    if _assistant_key in st.session_state:
        _filter_labels = {
            "anual_temporal": "Montos anualizados — evolución",
            "anual_cat": "Montos anualizados — categorías",
            "anual_tipo": "Montos anualizados — tipos",
            "anual_top50": "Montos anualizados — Top 50",
            "anual_detail": "Montos anualizados — detalle",
            "anual_anom": "Montos anualizados — anomalías",
            "prov_slider": "Cantidad de proveedores",
            "cgr_sub_conf": "Confianza de subcuenta CGR",
            "dashboard_selected_provider": "Proveedor seleccionado",
            "of_status": "Estado", "of_tipos": "Tipos locales", "of_cats": "Categorías locales",
            "legal_law_sel": "Ley seleccionada", "legal_cases_all": "Nueve municipalidades",
            "legal_cases_jur": "Jurisdicción", "legal_case_sel": "Caso seleccionado",
            "legal_audit_sel": "Informe seleccionado", "legal_corr_type": "Tipo de correlación",
        }
        for _prefix, _label in (
            ("cgr_detail_year_", "Año del detalle CGR"), ("cgr_flow_", "Flujo CGR"),
            ("cgr_account_search_", "Búsqueda de cuenta CGR"),
            ("cgr_account_level_", "Nivel de cuenta CGR"),
        ):
            if _assistant_key.startswith(_prefix):
                _filter_labels[_assistant_key] = _label
        _assistant_filter_items.append(
            (_filter_labels[_assistant_key], str(st.session_state[_assistant_key]))
        )
if proc_lookup and proc_lookup.strip():
    _assistant_filter_items.append(
        ("Consulta de procedimiento", proc_lookup + " (panel separado; no filtra indicadores)")
    )
_assistant_context = _assistant_catalog.context(
    _assistant_page, tuple(_assistant_filter_items),
    datetime.now(ZoneInfo("America/Costa_Rica")).strftime("%Y-%m"),
)
with _assistant_launcher:
    render_assistant_launcher(_assistant_context)

_visible_scope = st.session_state.get(analytical_context.BAR_KEY, _page_scope)
_local_context_fields = []
if tab_gasto.open:
    if subtab_adj.open:
        _local_context_fields = [
            ("anual_temporal", "Anualización: evolución"), ("anual_cat", "Anualización: categorías"),
            ("anual_tipo", "Anualización: tipos"), ("anual_top50", "Anualización: Top 50"),
            ("anual_detail", "Anualización: detalle"), ("prov_slider", "Proveedores a mostrar"),
            ("cgr_sub_conf", "Confianza de subcuenta"),
        ]
    elif subtab_anomalias.open:
        _local_context_fields = [("anual_anom", "Anualización")]
    elif subtab_oferentes.open:
        _local_context_fields = [
            ("dashboard_selected_provider", "Proveedor seleccionado"),
        ]
        if st.session_state.get("provider_history_open") and st.session_state.get("dashboard_selected_provider"):
            _local_context_fields.extend([
                ("provider_history_query", "Buscar en adjudicaciones"),
                ("provider_history_sort", "Orden del historial"), ("provider_history_direction", "Dirección"),
                ("provider_history_page", "Página del historial"), ("provider_history_size", "Filas por página"),
            ])
elif tab_tiempo.open:
    _local_context_fields = [
        ("dur_only_atypical", "Solo plazos atípicos"), ("dur_classes", "Clases de plazo"),
        ("dur_sort", "Orden de plazos"), ("anual_rapidas", "Anualización de ciclos acelerados"),
    ]
_local_context_values = []
for _field, _label in _local_context_fields:
    if _field in st.session_state:
        _value = st.session_state[_field]
        if isinstance(_value, bool):
            _text = "Sí" if _value else "No"
        elif isinstance(_value, list):
            _text = ", ".join(map(str, _value)) or "Sin selección adicional"
        else:
            _text = str(_value) if _value is not None and str(_value) else "Sin selección adicional"
        _local_context_values.append((_label, _text))
_visible_scope = replace(
    _visible_scope, filters=(*_visible_scope.filters, *_local_context_values),
)
st.session_state[analytical_context.BAR_KEY] = _visible_scope
_analysis_bar_content.html(analytical_context.bar_html(_visible_scope, _saved_scope_filters))
