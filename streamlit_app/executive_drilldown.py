"""Drill-through from Resumen Ejecutivo indicators to the records behind them.

Each shortcut only sets state the dashboard already owns: the main tab
(``dashboard_active_page``), the Gasto / etapas sub-tab keys and the existing local
widget keys (``of_status``, ``of_tipos``, ``of_cats``, ``anual_anom``). The institution
and the shared filters are never touched, so the destination keeps the current
municipality. Counts are supplied by the caller from the figures the summary already
computed; nothing here recalculates an indicator.
"""

from dataclasses import dataclass, field
from html import escape

import streamlit as st

from dashboard_navigation import (
    PAGE_DURATION, PAGE_OPEN_STAGES, PAGE_SPENDING, PAGE_SUMMARY, SPENDING_ANOMALIES, SPENDING_AWARDS,
)

STATE_KEY = "dashboard_drill"
SEQ_KEY = "dashboard_drill_seq"
ETAPAS_UNAWARDED = "📢 Sin Adjudicar"
ETAPAS_NO_ORDER = "📝 Contrato sin Orden de Pedido"
NO_ORDER_STAGE = "Contrato sin Orden de Pedido"
ALL_STATUSES = "Todos"
# Widget keys owned by duration_review (the destination of the DURATION drill).
DURATION_ONLY_KEY, DURATION_CLASSES_KEY = "dur_only_atypical", "dur_classes"

AWARDS, ANOMALIES, STAGE, NO_ORDER, DURATION = "awards", "anomalies", "stage", "no_order", "duration"


@dataclass(frozen=True)
class DrillTarget:
    kind: str
    param: str | None
    label: str
    page: str
    clear_hint: str
    scope: str = "filtered"
    gasto_view: str | None = None
    etapas_view: str | None = None
    presets: dict = field(default_factory=dict)
    # State that must still hold for the filter to count as applied.
    markers: dict = field(default_factory=dict)


def build_target(kind: str, param: str | None = None) -> DrillTarget:
    if kind == AWARDS:
        return DrillTarget(
            kind, None, "Adjudicaciones firmes con los filtros principales", PAGE_SPENDING,
            "Restablece año, tipo y categoría; conserva la municipalidad.",
            gasto_view=SPENDING_AWARDS,
        )
    if kind == ANOMALIES:
        return DrillTarget(
            kind, None, "Solo anomalías de monto", PAGE_SPENDING,
            "Muestra todas las adjudicaciones firmes.",
            gasto_view=SPENDING_ANOMALIES, presets={"anual_anom": False},
        )
    if kind == STAGE and param:
        state = {"of_status": param, "of_tipos": [], "of_cats": []}
        return DrillTarget(
            kind, param, f"Estado: {param}", PAGE_OPEN_STAGES,
            "Muestra los procedimientos sin adjudicar de todos los estados.",
            scope="institution", etapas_view=ETAPAS_UNAWARDED, presets=state, markers=state,
        )
    if kind == NO_ORDER:
        return DrillTarget(
            kind, None, "Etapa: Contrato sin orden de pedido", PAGE_OPEN_STAGES,
            "Muestra todas las adjudicaciones firmes.",
            etapas_view=ETAPAS_NO_ORDER,
        )
    if kind == DURATION:
        state = {DURATION_ONLY_KEY: True}
        return DrillTarget(
            kind, None, "Solo procesos con plazo atípico", PAGE_DURATION,
            "Muestra todos los procesos con duración conocida.",
            presets={**state, DURATION_CLASSES_KEY: []}, markers=state,
        )
    raise ValueError(f"Unknown drill target: {kind}")


def count_for(target: DrillTarget, counts: dict) -> int:
    if target.kind == STAGE:
        return int(counts.get("stage", {}).get(target.param, 0))
    return int(counts.get(target.kind, 0))


def open_drill(kind: str, param: str | None = None) -> None:
    """Button callback: go to the destination view with its filter applied."""
    target = build_target(kind, param)
    state = st.session_state
    state["dashboard_active_page"] = target.page
    if target.gasto_view:
        state["dashboard_gasto_page"] = target.gasto_view
    if target.etapas_view:
        state["dashboard_etapas_page"] = target.etapas_view
    for key, value in target.presets.items():
        state[key] = value
    seq = int(state.get(SEQ_KEY, 0)) + 1
    state[SEQ_KEY] = seq
    state[STATE_KEY] = {"kind": kind, "param": param, "seq": seq}


def current_drill(state) -> tuple[DrillTarget, dict] | None:
    """The drill that is still applied, or None once the user moved elsewhere."""
    drill = state.get(STATE_KEY)
    if not drill:
        return None
    try:
        target = build_target(drill["kind"], drill.get("param"))
    except (KeyError, ValueError):
        return None
    if state.get("dashboard_active_page") != target.page:
        return None
    if target.gasto_view and state.get("dashboard_gasto_page") != target.gasto_view:
        return None
    if target.etapas_view and state.get("dashboard_etapas_page") != target.etapas_view:
        return None
    if any(state.get(key) != value for key, value in target.markers.items()):
        return None
    return target, drill


def return_to_summary() -> None:
    """Button callback: back to the summary, keeping institution and shared filters."""
    state = st.session_state
    current = current_drill(state)
    if current and current[0].kind == STAGE:
        state["of_status"] = ALL_STATUSES
    state.pop(STATE_KEY, None)
    state["dashboard_active_page"] = PAGE_SUMMARY


def clear_drill(reset_main_filters) -> None:
    """Button callback: remove the indicator filter and show the wider universe."""
    state = st.session_state
    current = current_drill(state)
    if not current:
        return
    target = current[0]
    if target.kind == AWARDS:
        reset_main_filters()
        return
    if target.kind == STAGE:
        state["of_status"] = ALL_STATUSES
    elif target.kind == DURATION:
        state[DURATION_ONLY_KEY] = False
        state[DURATION_CLASSES_KEY] = []
    else:
        state["dashboard_active_page"] = PAGE_SPENDING
        state["dashboard_gasto_page"] = SPENDING_AWARDS
    state.pop(STATE_KEY, None)


def render_access(kind: str, label: str, key: str, param: str | None = None, help_text: str | None = None) -> None:
    """A semantic button that opens the records behind an indicator."""
    st.button(
        label, key=f"drill_open_{key}", type="tertiary", on_click=open_drill,
        args=(kind, param), help=help_text,
    )


FOCUS_SCRIPT = """
(function () {
  if (window.__obsDrillFocus) return;
  window.__obsDrillFocus = true;
  var focusedSeq = null, openedAt = 0;
  function focusBanner() {
    var box = document.querySelector('.st-key-obs_drill_banner .obs-drill-banner');
    if (!box) return;
    var seq = box.getAttribute('data-seq');
    if (seq !== focusedSeq) { focusedSeq = seq; openedAt = Date.now(); }
    // Only right after opening, and only while focus is lost; never steal it from the user.
    if (Date.now() - openedAt > 4000) return;
    var active = document.activeElement;
    if (active === box || (active && active !== document.body && active.offsetParent !== null)) return;
    box.setAttribute('tabindex', '-1');
    box.scrollIntoView({block: 'start'});
    box.focus({preventScroll: true});
  }
  new MutationObserver(focusBanner).observe(document.body, {
    childList: true, subtree: true, attributes: true,
    attributeFilter: ['style', 'class', 'hidden', 'aria-hidden'],
  });
  focusBanner();
})();
"""


def render_banner(
    page: str, counts: dict, scope_texts: dict, reset_main_filters, main_filters_active: bool,
) -> None:
    """Show the applied filter, its count, and the back / clear actions."""
    current = current_drill(st.session_state)
    if not current or current[0].page != page:
        return
    target, drill = current
    count = count_for(target, counts)
    scope_text = scope_texts[target.scope]
    with st.container(key="obs_drill_banner"):
        st.markdown(
            f'<div class="obs-drill-banner" role="region" data-seq="{int(drill.get("seq", 0))}" '
            'aria-label="Filtro aplicado desde el Resumen Ejecutivo">'
            '<div class="obs-drill-kicker">Acceso desde el Resumen Ejecutivo</div>'
            f'<div class="obs-drill-filter"><strong>Filtro aplicado:</strong> {escape(target.label)} '
            f'· <strong>{count:,}</strong> {"registro" if count == 1 else "registros"}</div>'
            f'<div class="obs-drill-scope">{escape(scope_text)}</div></div>',
            unsafe_allow_html=True,
        )
        back_column, clear_column, _ = st.columns([1, 1, 2])
        back_column.button(
            "← Volver al Resumen Ejecutivo", key="drill_back", on_click=return_to_summary,
            help="Conserva la municipalidad y los filtros principales.",
        )
        clear_column.button(
            "Limpiar filtro", key="drill_clear", on_click=clear_drill, args=(reset_main_filters,),
            disabled=target.kind == AWARDS and not main_filters_active, help=target.clear_hint,
        )
        if count == 0:
            st.info(
                "No hay registros para este filtro con la selección actual. "
                "Use «Limpiar filtro» o vuelva al resumen."
            )
    st.html(f"<script>{FOCUS_SCRIPT}</script>", unsafe_allow_javascript=True)
