"""Plain-language reading cards that stand in front of dense statistical charts.

A card never calculates anything: callers pass the values the dashboard already computed.
Level of attention is always written out and prefixed with a shape, so it never relies on
color alone.
"""

from html import escape

import streamlit as st
from display_values import display_text, normalize_scalar

LEVELS = {
    "ALTO": ("▲", "Atención alta", "high"),
    "MEDIO": ("◆", "Atención media", "medium"),
    "BAJO": ("●", "Atención baja", "low"),
}


def level_badge(level: str | None) -> tuple[str, str, str] | None:
    """(symbol, text, css modifier) for a risk label, or None when no level is defined."""
    cleaned = normalize_scalar(level)
    return LEVELS.get(str(cleaned).upper()) if cleaned is not None else None


def card_html(
    title: str, value: str, description: str, level: str | None = None,
    comparison: str | None = None, detail: str | None = None,
) -> str:
    badge = level_badge(level)
    modifier = badge[2] if badge else "none"
    parts = [
        f'<div class="obs-card obs-card--{modifier}" role="group" aria-label="{escape(title)}">',
        f'<p class="obs-card-title">{escape(title)}</p>',
        f'<p class="obs-card-value">{escape(display_text(value))}</p>',
    ]
    if detail:
        parts.append(f'<p class="obs-card-detail">{escape(detail)}</p>')
    parts.append(f'<p class="obs-card-text">{escape(description)}</p>')
    if comparison:
        parts.append(f'<p class="obs-card-text"><strong>Referencia:</strong> {escape(comparison)}</p>')
    if badge:
        parts.append(
            f'<p class="obs-card-level"><span aria-hidden="true">{badge[0]}</span> {escape(badge[1])}</p>'
        )
    parts.append("</div>")
    return "".join(parts)


def render_reading_card(
    key: str, title: str, value: str, description: str, definition: str,
    level: str | None = None, comparison: str | None = None, detail: str | None = None,
    render_action=None,
) -> None:
    """Card with title, value, one-sentence meaning, attention level, action and definition."""
    with st.container(key=f"obs_card_{key}"):
        st.markdown(
            card_html(title, value, description, level, comparison, detail), unsafe_allow_html=True,
        )
        if render_action is not None:
            render_action()
        with st.popover("¿Qué significa y cómo se calcula?", use_container_width=True):
            st.markdown(definition)
