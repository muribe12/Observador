"""Plazo (duration) review: classify each process with the platform's existing duration rules.

Duration = ``plazo_proceso_dias`` = days from the publication of the procedure (``fecha_publicacion``,
pliego) to the firm award (``fecha_adj``, "fecha adj firme"). It is calculated in ``streamlit_app.py``
and is not changed here.

Classes are only a reading of ``anomaly_rules.duration_signals`` (the rules the dashboard already
used for "Anomalías de plazos"); no threshold is defined in this module:

* Plazo prolongado -> ``plazo_global_largo`` or ``plazo_tipo_largo``
* Plazo breve -> ``plazo_tipo_corto``
* Otra señal de plazo -> ``adjudicacion_rapida`` or ``ventana_casi_total`` (without a long/short signal)
* Dentro del rango -> evaluated and no rule triggered
* Sin referencia suficiente -> evaluated, no rule triggered, and the procedure type has no spread of
  its own (only the general average could be used)
* No evaluado -> duration missing, 0 days (rules only evaluate positive durations) or fewer than 10
  processes with a positive duration

A long or short duration is a signal to review the context, never proof of an irregularity.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

import anomaly_rules
import help_ui
from dashboard_presentation import fmt_crc
from data_availability import DataAvailability, MESSAGES

UNAVAILABLE = MESSAGES[DataAvailability.UNKNOWN]
PROLONGED, SHORT, OTHER, WITHIN, NO_REFERENCE, NOT_EVALUATED = (
    "prolongado", "breve", "otra_senal", "dentro_del_rango", "sin_referencia", "no_evaluado",
)
CLASSES = {
    PROLONGED: ("▲", "Plazo prolongado",
                "La duración superó el límite que fijan las reglas de la plataforma."),
    SHORT: ("▼", "Plazo breve",
            "La duración quedó por debajo del límite que fijan las reglas de la plataforma."),
    OTHER: ("◆", "Otra señal de plazo",
            "Se activó otra regla de plazo: adjudicación en 3 días o menos con monto alto, o ventana "
            "de ofertas casi igual al plazo total."),
    WITHIN: ("●", "Dentro del rango", "Ninguna regla de plazo se activó."),
    NO_REFERENCE: ("○", "Sin referencia suficiente",
                   "Su tipo de procedimiento no tiene suficientes procesos para calcular un rango "
                   "propio; solo se comparó con el promedio general."),
    NOT_EVALUATED: ("–", "No evaluado", "No se pudo aplicar las reglas de plazo."),
}
ATYPICAL = (PROLONGED, SHORT, OTHER)
CODE_CLASS = {
    "plazo_global_largo": PROLONGED, "plazo_tipo_largo": PROLONGED, "plazo_tipo_corto": SHORT,
    "adjudicacion_rapida": OTHER, "ventana_casi_total": OTHER,
}
NEEDED = [
    "número de procedimiento", "tipo procedimiento", "plazo_proceso_dias", "monto_total_crc",
    "ventana_ofertas_dias", "fecha_publicacion", "fecha_adj",
]
DEFINITION_NOTE = (
    "La duración sola no indica una irregularidad: es una señal para revisar el contexto del "
    "procedimiento (por ejemplo, su urgencia o su tipo)."
)
ONLY_KEY, CLASSES_KEY, SORT_KEY = "dur_only_atypical", "dur_classes", "dur_sort"
SORTS = {
    "Mayor duración primero": False,
    "Menor duración primero": True,
}


def label(key: str) -> str:
    icon, text, _ = CLASSES[key]
    return f"{icon} {text}"


def _date(value) -> str | None:
    stamp = pd.to_datetime(value, errors="coerce")
    return None if pd.isna(stamp) else stamp.strftime("%Y-%m-%d")


def _row(number, key, days, start, end, reference, criterion) -> dict:
    return {
        "número de procedimiento": str(number), "plazo_clase": key, "plazo_etiqueta": label(key),
        "plazo_atipico": key in ATYPICAL, "plazo_dias": days, "plazo_inicio": _date(start),
        "plazo_fin": _date(end), "plazo_referencia": reference, "plazo_criterio": criterion,
    }


def _evaluated(row, signals, context, n_type) -> dict:
    classes = {CODE_CLASS[s.code] for s in signals}
    if PROLONGED in classes:
        key = PROLONGED
    elif SHORT in classes:
        key = SHORT
    elif classes:
        key = OTHER
    elif row["plazo_std"] > 0:
        key = WITHIN
    else:
        key = NO_REFERENCE

    upper = context.threshold
    if row["plazo_std"] > 0:
        upper = min(upper, row["plazo_mean"] + 2 * row["plazo_std"])
        lower = max(row["plazo_mean"] - 1.5 * row["plazo_std"], 0)
        reference = (
            f"Promedio de su tipo: {row['plazo_mean']:.0f} días ({n_type:.0f} procesos). "
            + (f"Rango sin alerta de duración: de {lower:.1f} a {upper:.1f} días."
               if lower > 0 else f"Sin alerta de duración hasta {upper:.1f} días.")
        )
    else:
        reference = (
            f"Promedio general: {context.mean:.0f} días. Sin alerta de duración hasta {upper:.1f} días."
        )
    criterion = " ".join(s.rule for s in signals) if signals else CLASSES[key][2]
    return _row(
        row["número de procedimiento"], key, float(row["plazo_proceso_dias"]),
        row.get("fecha_publicacion"), row.get("fecha_adj"), reference, criterion,
    )


def classify(summary: pd.DataFrame) -> pd.DataFrame:
    """One line per procedure with its plazo class, dates, reference and criterion."""
    frame = summary.reindex(columns=NEEDED).copy()
    context = anomaly_rules.duration_context(frame)
    rows: dict[str, dict] = {}
    if context is not None:
        flags = anomaly_rules.flag_durations(context)
        type_n = context.frame.groupby("tipo procedimiento")["plazo_proceso_dias"].transform("count")
        for (_, row), signals, n_type in zip(context.frame.iterrows(), flags, type_n):
            rows[str(row["número de procedimiento"])] = _evaluated(row, signals, context, n_type)
    out = []
    for _, row in frame.iterrows():
        number = str(row["número de procedimiento"])
        if number in rows:
            out.append(rows[number])
            continue
        days = pd.to_numeric(row["plazo_proceso_dias"], errors="coerce")
        if context is None:
            reason = ("Hay menos de 10 procesos con duración positiva: no hay base suficiente para "
                      "compararlos.")
        elif pd.isna(days):
            reason = ("La duración no está disponible: falta la fecha de publicación o la de "
                      "adjudicación en firme.")
        else:
            reason = (f"La duración es de {days:.0f} días. Las reglas solo evalúan duraciones "
                      "positivas.")
        out.append(_row(
            number, NOT_EVALUATED, None if pd.isna(days) else float(days),
            row["fecha_publicacion"], row["fecha_adj"], reason, reason,
        ))
    columns = ["número de procedimiento", "plazo_clase", "plazo_etiqueta", "plazo_atipico", "plazo_dias",
               "plazo_inicio", "plazo_fin", "plazo_referencia", "plazo_criterio"]
    return pd.DataFrame(out, columns=columns)


@st.cache_data(show_spinner=False)
def _classify_cached(slim: pd.DataFrame) -> pd.DataFrame:
    return classify(slim)


def reviewed(summary: pd.DataFrame) -> pd.DataFrame:
    """Cached ``classify``: only the columns the rules need are hashed."""
    return _classify_cached(summary.reindex(columns=NEEDED))


def counts(review: pd.DataFrame) -> dict:
    by_class = review["plazo_clase"].value_counts().to_dict() if len(review) else {}
    result = {key: int(by_class.get(key, 0)) for key in CLASSES}
    result["atipicos"] = sum(result[key] for key in ATYPICAL)
    result["evaluados"] = sum(result[key] for key in ATYPICAL + (WITHIN, NO_REFERENCE))
    return result


def global_average(summary: pd.DataFrame) -> float | None:
    days = pd.to_numeric(summary["plazo_proceso_dias"], errors="coerce")
    days = days[days > 0]
    return float(days.mean()) if len(days) else None


def review_for(review: pd.DataFrame, number) -> dict | None:
    match = review[review["número de procedimiento"] == str(number)]
    return None if match.empty else match.iloc[0].to_dict()


def filter_review(table: pd.DataFrame, only_atypical: bool, classes: list[str] | None) -> pd.DataFrame:
    out = table
    if only_atypical:
        out = out[out["plazo_atipico"].fillna(False).astype(bool)]
    if classes:
        out = out[out["plazo_etiqueta"].isin(classes)]
    return out


def sort_review(table: pd.DataFrame, order: str) -> pd.DataFrame:
    return table.sort_values("plazo_dias", ascending=SORTS.get(order, False), na_position="last", kind="stable")


def detail_items(review: pd.DataFrame, number, awarded: bool):
    """Items for the procedure detail; unexplained absence retains UNKNOWN."""
    from procedure_detail import Item

    source = "Plataforma (reglas de plazo)"
    if not awarded:
        return [Item("Clasificación del plazo", "No aplica: aún sin adjudicación", source,
                     "La duración se mide hasta la adjudicación en firme.")]
    found = review_for(review, number)
    if found is None:
        return [Item(
            "Clasificación del plazo", "No evaluado con los filtros actuales", source,
            "Las reglas comparan contra los procesos de la selección actual; este procedimiento "
            "está fuera de ella.",
        )]
    return [
        Item("Clasificación del plazo", label(found["plazo_clase"]), source, CLASSES[found["plazo_clase"]][2]),
        Item("Comparación con la referencia", found["plazo_referencia"], source),
        Item("Criterio aplicado", found["plazo_criterio"], source, DEFINITION_NOTE),
    ]


# ── view ──────────────────────────────────────────────────────────────────────

def display_frame(summary: pd.DataFrame, review: pd.DataFrame) -> pd.DataFrame:
    """Rows of the existing duration table (any known duration) with the plazo reading attached."""
    has = [
        pd.to_numeric(summary[col], errors="coerce").gt(0)
        for col in ("plazo_proceso_dias", "ventana_ofertas_dias", "vigencia_dias") if col in summary.columns
    ]
    mask = has[0]
    for other in has[1:]:
        mask = mask | other
    base = summary[mask].copy()
    base["número de procedimiento"] = base["número de procedimiento"].astype(str)
    return base.merge(review.drop(columns=["plazo_dias"]), on="número de procedimiento", how="left").assign(
        plazo_dias=lambda d: pd.to_numeric(d["plazo_proceso_dias"], errors="coerce")
    )


def _shown(table: pd.DataFrame) -> pd.DataFrame:
    shown = pd.DataFrame({
        "Procedimiento": table["número de procedimiento"],
        "Clasificación del plazo": table["plazo_etiqueta"],
        "Duración (días)": table["plazo_dias"],
        "Fecha inicial (publicación)": table["plazo_inicio"].fillna(UNAVAILABLE),
        "Fecha final (adjudicación en firme)": table["plazo_fin"].fillna(UNAVAILABLE),
        "Plazo publicación–cierre (días)": pd.to_numeric(table["ventana_ofertas_dias"], errors="coerce"),
        "Vigencia del contrato (días)": pd.to_numeric(table["vigencia_dias"], errors="coerce"),
        "Comparación con la referencia": table["plazo_referencia"],
        "Criterio aplicado": table["plazo_criterio"],
        "Tipo": table["tipo procedimiento"],
        "Descripción": table["descripción"],
        "Monto (₡)": table["monto_total_crc"].apply(fmt_crc),
    })
    return shown.reset_index(drop=True)


def clear_filters() -> None:
    st.session_state[ONLY_KEY] = False
    st.session_state[CLASSES_KEY] = []
    st.session_state[SORT_KEY] = next(iter(SORTS))


def render_rules_help() -> None:
    with st.expander("¿Cómo se clasifica el plazo?"):
        st.markdown(
            "La **duración** son los días entre la **publicación** del procedimiento y su "
            "**adjudicación en firme**. Las etiquetas resumen las reglas de plazo que la plataforma "
            "ya usaba en «Anomalías de plazos»:\n\n"
            f"- **{label(PROLONGED)}**: la duración supera el promedio de todos los procesos, o el de "
            "su tipo de procedimiento, por más de dos veces la desviación típica (una medida de cuánto "
            "suelen variar las duraciones).\n"
            f"- **{label(SHORT)}**: la duración es menor que el promedio de su tipo menos una vez y media "
            "la desviación típica.\n"
            f"- **{label(OTHER)}**: se adjudicó en 3 días o menos con un monto alto, o la ventana de "
            "ofertas ocupa más del 90 % del plazo total.\n"
            f"- **{label(WITHIN)}**: ninguna de esas reglas se activó.\n"
            f"- **{label(NO_REFERENCE)}**: ninguna regla se activó, pero su tipo no tiene suficientes "
            "procesos para calcular un rango propio.\n"
            f"- **{label(NOT_EVALUATED)}**: falta la duración, es de 0 días o hay menos de 10 procesos "
            "con duración positiva.\n\n"
            f"{DEFINITION_NOTE} Los límites son reglas estadísticas de la plataforma; el repositorio no "
            "documenta una norma que los respalde. Pendiente de validación funcional: la regla de "
            "adjudicación en 3 días o menos compara el monto con el promedio de duración en días."
        )


def render_section(summary: pd.DataFrame, review: pd.DataFrame, open_procedure) -> None:
    """Counts, filters, ordering and the table of processes with their plazo reading."""
    import procedure_detail

    table = display_frame(summary, review)
    summary_counts = counts(review)
    st.markdown(
        '<div class="observador-subsection-heading">'
        "<strong>🔎 Procesos que requieren atención por su plazo</strong>"
        "<span>Duración, fechas usadas y comparación con la referencia</span></div>",
        unsafe_allow_html=True,
    )
    render_rules_help()
    if table.empty:
        st.info("No hay procesos con duración conocida con los filtros principales actuales.")
        return

    keys = list(CLASSES)
    for row_keys in (keys[:3], keys[3:]):
        for column, key in zip(st.columns(3), row_keys):
            column.metric(label(key), f"{summary_counts[key]:,}", help=CLASSES[key][2])
    st.caption(
        f"Con plazo atípico: **{summary_counts['atipicos']:,}** (prolongado + breve + otra señal) de "
        f"{summary_counts['evaluados']:,} procesos evaluados. {DEFINITION_NOTE}"
    )

    options = [label(key) for key in keys if (table["plazo_clase"] == key).any()]
    st.session_state[CLASSES_KEY] = [c for c in st.session_state.get(CLASSES_KEY, []) if c in options]
    st.session_state.setdefault(ONLY_KEY, False)
    st.session_state.setdefault(SORT_KEY, next(iter(SORTS)))
    with st.container(key="dur_filters"):
        only_column, class_column, sort_column = st.columns([2, 3, 2])
        only = only_column.toggle(
            "Mostrar solo procesos con plazo atípico", key=ONLY_KEY,
            help="Oculta los procesos dentro del rango, sin referencia y no evaluados.",
        )
        chosen = class_column.multiselect(
            "Clasificación del plazo", options, key=CLASSES_KEY, placeholder="Todas",
        )
        order = sort_column.selectbox("Ordenar por", list(SORTS), key=SORT_KEY)

    shown = sort_review(filter_review(table, only, chosen), order)
    chips = (["Solo plazo atípico"] if only else []) + ([", ".join(chosen)] if chosen else [])
    if chips:
        from html import escape
        st.markdown(
            '<p class="obs-filter-summary" role="status">Filtros activos: '
            + "".join(f'<span class="obs-filter-chip">{escape(chip)}</span>' for chip in chips)
            + f' · Mostrando {len(shown):,} de {len(table):,} procesos listados</p>',
            unsafe_allow_html=True,
        )
        st.button("Limpiar filtros de plazo", key="dur_filters_clear", on_click=clear_filters)
    if shown.empty:
        st.info(
            "Ningún proceso coincide con los filtros activos. Cambie la clasificación o limpie los filtros."
        )
        return

    display = _shown(shown)
    procedure_detail.dataframe_with_open(
        display, "duration", "Procedimiento", open_procedure, width="stretch", height=450,
        hide_index=True,
        column_config={
            "Clasificación del plazo": st.column_config.TextColumn(
                help=help_ui.tooltip("clasificacion_plazo")),
            "Duración (días)": st.column_config.NumberColumn(
                format="%d", help=help_ui.tooltip("duracion_proceso")),
            "Plazo publicación–cierre (días)": st.column_config.NumberColumn(
                format="%d", help=help_ui.tooltip("ventana_ofertas")),
            "Vigencia del contrato (días)": st.column_config.NumberColumn(
                format="%d", help=help_ui.tooltip("vigencia_contrato")),
            "Comparación con la referencia": st.column_config.TextColumn(
                help="Promedio y rango con los que se comparó la duración."),
            "Criterio aplicado": st.column_config.TextColumn(
                help="Regla de la plataforma que se activó, en lenguaje sencillo."),
        },
    )
    st.download_button(
        "📥 Descargar plazos (CSV)", display.to_csv(index=False).encode("utf-8"),
        "plazos_adjudicaciones.csv", "text/csv",
    )
