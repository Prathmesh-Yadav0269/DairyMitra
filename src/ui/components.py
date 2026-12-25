"""Reusable UI components for DairyMitra AI 2.0 SaaS interface."""

from decimal import Decimal, InvalidOperation
from html import escape
from typing import Any, Literal

import streamlit as st

from src.ui.theme import CHART_PALETTE

_INTERNAL_ID_KEYS = {
    "id",
    "_id",
    "created_by",
    "updated_by",
    "recorded_by",
    "approved_by",
    "actor_id",
    "session_id",
    "user_id",
}
_FONT_STACK = "Inter, Segoe UI, Nirmala UI, Noto Sans Devanagari, Kohinoor Devanagari, Mangal, sans-serif"


def format_inr(value: Any, *, decimals: int = 0) -> str:
    """Format INR currency with minus sign before symbol (e.g. -₹6,877)."""
    if value is None or value == "":
        return "—"
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return "—"
    if dec.is_nan() or dec.is_infinite():
        return "—"
    sign = "-" if dec < 0 else ""
    abs_val = abs(dec)
    return f"{sign}₹{abs_val:,.{decimals}f}"


def humanize_rows(
    rows: list[dict[str, Any]],
    *,
    drop_keys: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Strip internal MongoDB/actor ID keys and convert snake_case headers to Title Case."""
    excluded = set(_INTERNAL_ID_KEYS)
    if drop_keys:
        excluded.update(drop_keys)
    cleaned_rows: list[dict[str, Any]] = []
    for row in rows:
        out: dict[str, Any] = {}
        for k, v in row.items():
            kl = str(k).lower()
            if k in excluded or kl in excluded or kl.endswith("_id"):
                continue
            label = str(k).replace("_", " ").strip().title()
            label = label.replace("Snf", "SNF").replace("Fat", "FAT").replace("Url", "URL").replace("Ref", "Ref")
            out[label] = v
        cleaned_rows.append(out)
    return cleaned_rows


def render_page_header(
    title: str,
    *,
    subtitle: str | None = None,
    badge: str | None = None,
    badge_tone: Literal["neutral", "success", "warning", "danger"] = "neutral",
    icon: str = "",
) -> None:
    """Render a consistent SaaS page header card with semantic H1 heading."""
    safe_title = escape(f"{icon} {title}".strip())
    badge_html = (
        f'<span class="dm-badge dm-badge-{badge_tone}">{escape(badge)}</span>'
        if badge
        else ""
    )
    sub_html = f'<p class="dm-page-subtitle">{escape(subtitle)}</p>' if subtitle else ""
    html = (
        f'<div class="dm-page-header">'
        f'<div class="dm-page-header-row">'
        f'<h1 class="dm-page-title">{safe_title}</h1>'
        f"{badge_html}"
        f"</div>"
        f"{sub_html}"
        f"</div>"
    )
    st.markdown(html, unsafe_allow_html=True)


def render_kpi_row(items: list[dict[str, Any]]) -> None:
    """Render a responsive auto-fit CSS grid of equal-height white KPI cards."""
    if not items:
        return
    cards_html: list[str] = []
    for item in items:
        label = escape(str(item.get("label", "")))
        value = escape(str(item.get("value", "—")))
        note = item.get("note")
        note_html = f'<div class="dm-kpi-note">{escape(str(note))}</div>' if note else ""
        cards_html.append(
            f'<div class="dm-kpi-card">'
            f'<div class="dm-kpi-label">{label}</div>'
            f'<div class="dm-kpi-value">{value}</div>'
            f"{note_html}"
            f"</div>"
        )
    st.markdown(f'<div class="dm-kpi-grid">{"".join(cards_html)}</div>', unsafe_allow_html=True)


def render_status_cards(
    cards: list[dict[str, Any]],
    *,
    columns: int = 2,
) -> None:
    """Render a responsive CSS grid of status cards with semantic badges."""
    if not cards:
        return
    _ = columns  # Responsive CSS grid handles breakpoints cleanly.
    cards_html: list[str] = []
    for card in cards:
        title = escape(str(card.get("title", "")))
        status = escape(str(card.get("status", "")))
        tone = str(card.get("tone", "neutral"))
        if tone not in {"neutral", "success", "warning", "danger"}:
            tone = "neutral"
        details = [escape(str(d)) for d in card.get("details", []) if d]
        detail_html = "".join(
            f'<div class="dm-kpi-note" style="margin-top:0.2rem;">{d}</div>'
            for d in details
        )
        cards_html.append(
            f'<div class="dm-kpi-card">'
            f'<div class="dm-page-header-row" style="margin-bottom:0.35rem;">'
            f'<span class="dm-kpi-label" style="margin-bottom:0;">{title}</span>'
            f'<span class="dm-badge dm-badge-{tone}">{status}</span>'
            f"</div>"
            f"{detail_html}"
            f"</div>"
        )
    st.markdown(f'<div class="dm-status-grid">{"".join(cards_html)}</div>', unsafe_allow_html=True)


def render_empty_state(title: str, description: str, *, icon: str = "📭") -> None:
    """Render a clean empty-state card instead of raw info banners or invented stats."""
    html = (
        f'<div class="dm-empty-state">'
        f'<div class="dm-empty-icon">{escape(icon)}</div>'
        f'<div class="dm-empty-title">{escape(title)}</div>'
        f'<p class="dm-empty-desc">{escape(description)}</p>'
        f"</div>"
    )
    st.markdown(html, unsafe_allow_html=True)


def render_demo_banner(lang: str, db_name: str) -> None:
    """Render unmistakable Demo Data indicator when isolated demo DB mode is active."""
    from src.core.i18n import t

    msg = escape(t("demo_mode_banner", lang, db=db_name))
    st.markdown(
        f'<div class="dm-demo-banner" role="status" aria-live="polite">🧪 <span>{msg}</span></div>',
        unsafe_allow_html=True,
    )


def style_plotly_figure(fig: Any, *, title: str | None = None, height: int = 380) -> Any:
    """Apply consistent DairyMitra brand styling and spacing to a Plotly figure."""
    layout_kwargs: dict[str, Any] = {
        "template": "plotly_white",
        "colorway": CHART_PALETTE,
        "paper_bgcolor": "#FFFFFF",
        "plot_bgcolor": "#FFFFFF",
        "font": {"family": _FONT_STACK, "color": "#1F2933", "size": 12},
        "height": height,
        "margin": {"l": 45, "r": 25, "t": 50, "b": 40},
        "legend": {"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        "hovermode": "x unified",
    }
    if title:
        layout_kwargs["title"] = {"text": title, "font": {"size": 15, "color": "#022A55"}}
    fig.update_layout(**layout_kwargs)
    fig.update_xaxes(showgrid=False, linecolor="#DCE5E1")
    fig.update_yaxes(gridcolor="#EEF2F0", zerolinecolor="#DCE5E1")
    return fig
