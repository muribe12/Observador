"""'¿Por qué se marcó?' panel for the anomaly tables.

Shows, in plain language and only from the values the rules produced, what was observed,
what it was compared with and which rule applied. It always states that a flag is a
statistical alert, never a confirmation of irregularity. Fields the data does not provide
(normative basis, per-record attention level) are shown as unavailable, not simulated.
"""

from html import escape
from dataclasses import replace

import pandas as pd
import streamlit as st

import anomaly_rules as rules
import analytical_context
import data_provenance
import data_reporting
from dashboard_presentation import fmt_crc
from display_values import MissingReason, display_text, normalize_scalar
from supplier_relationships import supplier_value

KIND_LABELS = {"monto": "Monto", "plazo": "Duración"}
SEQ_KEY = "anomaly_explain_seq"
INVALID_REFERENCE = "Referencia monetaria no válida: unidades incompatibles."

FOCUS_SCRIPT = """
(function () {
  if (window.__obsExplainFocus) return;
  window.__obsExplainFocus = true;
  var seen = null, openedAt = 0, moved = false;
  function focusPanel() {
    var box = document.querySelector('[class*="st-key-obs_explain_"] .obs-explain');
    if (!box) return;
    var seq = box.getAttribute('data-seq');
    if (seq !== seen) { seen = seq; openedAt = Date.now(); moved = false; }
    if (Date.now() - openedAt > 4000) return;
    var active = document.activeElement;
    if (active === box) { moved = true; return; }
    // First time: move focus to the panel. Afterwards only recover lost focus.
    if (moved && active && active !== document.body && active.offsetParent !== null) return;
    moved = true;
    box.setAttribute('tabindex', '-1');
    box.scrollIntoView({block: 'start'});
    box.focus({preventScroll: true});
  }
  new MutationObserver(focusPanel).observe(document.body, {
    childList: true, subtree: true, attributes: true,
    attributeFilter: ['style', 'class', 'hidden', 'aria-hidden'],
  });
  focusPanel();
})();
"""


def primary_signal_columns(signals: list[rules.Signal]) -> tuple[str, str, str]:
    """(headline, observed, reference) of the first triggered rule, for the table columns."""
    if not signals:
        return "", "", ""
    first = signals[0]
    headline = rules.headline(signals)
    if any(signal.validation_note for signal in signals):
        headline += " · Referencia de monto pendiente de validación"
    return headline, first.observed, INVALID_REFERENCE if first.validation_note else first.reference


def record_fields(row: pd.Series, amount_col: str) -> list[tuple[str, str]]:
    date = pd.to_datetime(row.get("fecha_adj"), errors="coerce")
    fields = [
        ("Procedimiento", display_text(row.get("número de procedimiento"), field="procedimiento")),
        ("Descripción", display_text(row.get("descripción"), field="descripción")),
        ("Tipo de procedimiento", display_text(row.get("tipo procedimiento"), field="tipo procedimiento")),
        ("Proveedor(es)", display_text(supplier_value(
            row.get("proveedores"), row.get("cedulas_prov"),
        ))),
        ("Identificación proveedor(es)", display_text(row.get("cedulas_prov"), field="cédulas proveedores")),
        ("Origen de la relación", display_text(row.get("fuente relación"), field="fuente relación")),
        ("Fecha de adjudicación en firme", display_text(
            date.strftime("%Y-%m-%d") if pd.notna(date) else None, field="fecha adjudicación",
        )),
        ("Monto adjudicado", fmt_crc(row.get(amount_col))),
    ]
    return fields


def simple_explanation(signal: rules.Signal, procedure_type: str) -> str:
    if signal.code == "adjudicacion_rapida":
        return (
            f"Se observó {signal.observed}. La duración cumple el criterio de 3 días o menos. "
            "La parte de «monto alto» no es una comparación monetaria válida: la regla heredada "
            "compara unidades distintas (colones y días). Esta señal está pendiente de validación "
            "funcional; no permite concluir que el monto sea alto."
        )
    if signal.code == "ventana_casi_total":
        return (
            f"Entre publicación y cierre transcurrieron {signal.observed}. "
            "Ese intervalo ocupa más del 90 % del plazo total del mismo procedimiento; "
            "queda menos del 10 % entre el cierre y la adjudicación. Por eso se generó la alerta."
        )
    labels = {
        "monto_global_alto": ("El monto adjudicado", "supera", "todas las adjudicaciones con monto positivo"),
        "monto_tipo_alto": ("El monto adjudicado", "supera", f"adjudicaciones del mismo tipo: {procedure_type}"),
        "monto_tipo_bajo": ("El monto adjudicado", "queda por debajo de", f"adjudicaciones del mismo tipo: {procedure_type}"),
        "plazo_global_largo": ("La duración del proceso", "supera", "todos los procesos con duración positiva"),
        "plazo_tipo_largo": ("La duración del proceso", "supera", f"procesos del mismo tipo: {procedure_type}"),
        "plazo_tipo_corto": ("La duración del proceso", "queda por debajo de", f"procesos del mismo tipo: {procedure_type}"),
    }
    label, comparison, group = labels[signal.code]
    # Reuse the formatted limit emitted by the rule, without recomputing statistics.
    limit = signal.reference.partition(" (")[0].removeprefix("mayor que ").removeprefix("menor que ")
    return (
        f"{label} fue {signal.observed} y {comparison} el límite de referencia de {limit}. "
        f"Grupo de comparación: {group}, dentro del alcance indicado. "
        "Se generó la alerta por estar fuera de ese límite, no por incumplir una norma."
    )


def explanation_html(
    fields: list[tuple[str, str]], signals: list[rules.Signal], seq: int = 0,
    metadata: tuple[data_provenance.Metadata, ...] = (),
) -> str:
    count = len(signals)
    procedure_type = dict(fields).get("Tipo de procedimiento", "No disponible en este registro")
    plain = "".join(f"<li>{escape(simple_explanation(s, procedure_type))}</li>" for s in signals)
    scope = analytical_context.get_scope()
    scope_text = (
        scope.caption + " · " + " · ".join(f"{key}: {value}" for key, value in scope.filters)
        if scope else "Período y filtros de comparación no disponibles en este contexto."
    )
    rows = "".join(
        "<tr>"
        f"<td>{escape(KIND_LABELS[s.kind])}: {escape(s.title)}</td>"
        f"<td>{escape(s.factor)}</td><td>{escape(s.observed)}</td>"
        f"<td>{escape(INVALID_REFERENCE if s.validation_note else s.reference)}</td>"
        f"<td>{escape(s.rule)}"
        + (f"<br><em>{escape(s.validation_note)}</em>" if s.validation_note else "")
        + "</td></tr>"
        for s in signals
    )
    record = "".join(f"<dt>{escape(k)}</dt><dd>{escape(display_text(v, field=k))}</dd>" for k, v in fields)
    kind = escape(KIND_LABELS[signals[0].kind].lower()) if signals else ""
    return (
        f'<div class="obs-explain" role="region" data-seq="{int(seq)}" '
        f'aria-label="Explicación de la señal de anomalía de {kind}">'
        '<p class="obs-explain-badge"><span aria-hidden="true">⚠</span> Alerta estadística · '
        "no es una confirmación de irregularidad</p>"
        '<p class="obs-explain-note">Clasificación: métrica calculada por la plataforma, no dato original.</p>'
        f'<p class="obs-explain-title">Este registro fue señalado porque cumple {count} '
        f'condición{"" if count == 1 else "es"} de la plataforma.</p>'
        f'<p class="obs-explain-note">{escape(rules.ALERT_NOTE)}</p>'
        f'<ol class="obs-explain-simple">{plain}</ol>'
        f'<p class="obs-explain-note"><strong>Alcance de comparación:</strong> {escape(scope_text)}</p>'
        '<p class="obs-explain-note">Los valores visibles están redondeados; '
        'la evaluación usa los valores de cálculo originales.</p>'
        "<details><summary>Detalles metodológicos avanzados</summary>"
        '<div class="obs-explain-scroll" role="region" tabindex="0" '
        f'aria-label="Tabla de condiciones detectadas de {kind} (desplazable)">'
        '<table class="obs-explain-table"><caption>Condiciones detectadas</caption><thead><tr>'
        '<th scope="col">Tipo de anomalía</th><th scope="col">Factor</th>'
        '<th scope="col">Valor observado</th><th scope="col">Referencia</th>'
        f'<th scope="col">Regla aplicada</th></tr></thead><tbody>{rows}</tbody></table></div></details>'
        f'<dl class="obs-explain-dl"><dt>Datos del registro</dt><dd><dl>{record}</dl></dd>'
        f"<dt>Nivel de atención</dt><dd>{escape(rules.ATTENTION_LEVEL)}</dd>"
        f"<dt>Fundamento normativo</dt><dd>{escape(rules.NORMATIVE_BASIS)}</dd>"
        f"<dt>Fuente de los datos</dt><dd>{escape(rules.DATA_SOURCE)}</dd></dl>"
        '<p class="obs-explain-note"><strong>Qué hacer:</strong> revise el expediente y su contexto '
        "(por ejemplo, emergencia, especialización o complejidad) antes de sacar conclusiones.</p>"
        + ("<details><summary>Fuente y actualización de esta alerta</summary>"
           + data_provenance.metadata_html(metadata) + "</details>" if metadata else "")
        + "</div>"
    )


def _metadata() -> tuple[data_provenance.Metadata, ...]:
    context = data_provenance.get_context()
    scope = analytical_context.get_scope()
    originals = tuple(
        replace(entry, period=scope.period if scope else None)
        for key in ("adjudicaciones", "ordenes_pedido", "detalle_pliego")
        if key in context.infos for entry in context.infos[key].metadata
    )
    return (*originals, *data_provenance.methods_for("gasto_anomalias", scope.period if scope else None))


def _explain(state_key: str, number: str) -> None:
    st.session_state[state_key] = number
    st.session_state[SEQ_KEY] = int(st.session_state.get(SEQ_KEY, 0)) + 1


def _close(state_key: str) -> None:
    st.session_state.pop(state_key, None)


def _report(row: pd.Series, amount_col: str, key: str) -> None:
    data_reporting.render(
        data_reporting.capture_context(
            "anomalia", {"procedure": row.get("número de procedimiento")},
            source=rules.DATA_SOURCE, filters=(("Tipo de alerta", key),),
        ),
        tuple(data_reporting.Field(label, value, rules.DATA_SOURCE)
              for label, value in record_fields(row, amount_col)),
        key=f"anomalia_{key}",
    )


def render_explainer(
    key: str, frame: pd.DataFrame, amount_col: str, open_procedure, preselected: str | None = None,
) -> None:
    """Selector + '¿Por qué se marcó?' button + explanation panel for a flagged table."""
    flagged = frame[frame["_senales"].map(bool)].drop_duplicates("número de procedimiento")
    if flagged.empty:
        return
    numbers = flagged["número de procedimiento"].astype(str).tolist()
    by_number = flagged.assign(_n=numbers).set_index("_n")
    state_key = f"anomaly_explain_{key}"
    with st.container(key=f"obs_explain_{key}"):
        st.markdown(
            '<p class="obs-nav-title">¿Por qué se marcó un registro?</p>'
            '<p class="obs-stage-note">Elija un procedimiento de la tabla de arriba y pulse '
            "«¿Por qué se marcó?» para ver qué se observó y con qué se comparó. También puede "
            "seleccionar una fila de la tabla.</p>",
            unsafe_allow_html=True,
        )
        labels = {
            number: f"{number} · {display_text(by_number.loc[number].get('descripción'))[:70]}"
            for number in numbers
        }
        by_label = {label: number for number, label in labels.items()}
        chosen_label = st.selectbox(
            "Procedimiento señalado", list(labels.values()),
            index=numbers.index(preselected) if preselected in numbers else 0,
            key=f"{state_key}_select_{preselected or 'none'}",
        )
        chosen = by_label[chosen_label]
        st.button(
            "¿Por qué se marcó?", key=f"{state_key}_button", type="primary",
            on_click=_explain, args=(state_key, chosen),
        )
        target = st.session_state.get(state_key)
        if target in by_number.index:
            row = by_number.loc[target]
            st.markdown(
                explanation_html(
                    record_fields(row, amount_col), list(row["_senales"]),
                    st.session_state.get(SEQ_KEY, 0),
                    metadata=_metadata(),
                ),
                unsafe_allow_html=True,
            )
            _report(row, amount_col, key)
            open_column, close_column, _ = st.columns([1, 1, 2])
            open_column.button(
                "Abrir expediente", key=f"{state_key}_open", on_click=open_procedure, args=(target,),
                help="Abre el detalle completo del procedimiento.",
            )
            close_column.button(
                "Cerrar explicación", key=f"{state_key}_close", on_click=_close, args=(state_key,),
            )
    st.html(f"<script>{FOCUS_SCRIPT}</script>", unsafe_allow_javascript=True)


def procedure_section(proc_summary: pd.DataFrame, number: str) -> None:
    """Explanation block for the procedure detail view (same rules and contexts as the tables)."""
    result = rules.signals_for_procedure(proc_summary, number)
    st.markdown("#### Señales de anomalía estadística")
    st.caption(rules.ALERT_NOTE)
    if not result["in_scope"]:
        st.info(
            "Este procedimiento no está dentro de los filtros principales actuales, por lo que no "
            "se evalúa aquí. Cambie los filtros para revisarlo."
        )
        return
    shown = False
    for kind in ("monto", "plazo"):
        entry = result[kind]
        if entry is None:
            st.caption(
                f"{KIND_LABELS[kind]}: no evaluado (requiere al menos 10 procedimientos con "
                "dato válido, o este no tiene dato)."
            )
        elif entry["signals"]:
            shown = True
            row = entry["context"].frame[
                entry["context"].frame["número de procedimiento"].astype(str) == str(number)
            ].iloc[0]
            st.markdown(
                explanation_html(
                    record_fields(row, "monto_total_crc"), entry["signals"],
                    metadata=_metadata(),
                ),
                unsafe_allow_html=True,
            )
            _report(row, "monto_total_crc", f"expediente_{kind}")
    if not shown:
        st.success("Con las reglas actuales no se detectaron señales de anomalía en este registro.")
