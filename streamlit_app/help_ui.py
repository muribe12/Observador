"""Reusable contextual help built on the central glossary (glossary_terms.py).

- ``tooltip(key)``: text for the ``help=`` argument of Streamlit widgets and metrics.
- ``term_popover(key)`` / ``term_row(keys)``: "ℹ" buttons that open a popover; they are real
  buttons, so they work with keyboard and touch, and pending definitions say so in words.
- ``popover_text(key)``: markdown for places that already have their own popover.
- ``column_help(...)``: ``help`` for dataframe column headers.
- ``glossary_dataframe()``: every term with its validation status, for the Glosario view.
"""

import pandas as pd
import streamlit as st

import glossary_terms as gt

STATUS_LABELS = {
    gt.CONFIRMED: "Confirmada en el repositorio",
    gt.TODO_FUNCTIONAL: "Requiere validación funcional",
    gt.TODO_LEGAL: "Requiere validación legal",
}


def tooltip(key: str) -> str:
    term = gt.get(key)
    text = gt.short(key)
    if term.definition and term.status != gt.CONFIRMED:
        text += " (Parte de esta definición requiere validación.)"
    return text


def popover_text(key: str) -> str:
    term = gt.get(key)
    parts = [gt.full(key)]
    if term.status != gt.CONFIRMED:
        parts.append(f"⚠ **Pendiente de validación:** {term.todo}")
    return "\n\n".join(parts)


def term_popover(key: str, label: str | None = None) -> None:
    term = gt.get(key)
    with st.popover(f"ℹ {label or term.label}", use_container_width=True):
        st.markdown(f"**{term.label}**")
        st.markdown(popover_text(key))


def term_row(keys: list[str]) -> None:
    """One 'ℹ term' popover per key, side by side (stacked on small screens)."""
    for column, key in zip(st.columns(len(keys)), keys):
        with column:
            term_popover(key)


def column_help(mapping: dict[str, str]) -> dict:
    """column_config entries that add a help tooltip to table headers."""
    return {
        column: st.column_config.Column(help=tooltip(key)) for column, key in mapping.items()
    }


def glossary_dataframe() -> pd.DataFrame:
    rows = []
    for term in gt.TERMS.values():
        rows.append({
            "Término": term.label,
            "Qué significa": gt.full(term.key) if term.definition else "Pendiente de validación.",
            "Estado de la definición": STATUS_LABELS[term.status],
            "Pendiente de validar": term.todo or "—",
            "Respaldo": term.evidence,
        })
    return pd.DataFrame(rows)
