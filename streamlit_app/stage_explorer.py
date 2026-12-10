"""Stage selector for "Adjudicaciones abiertas por etapa".

Shows every stage with its name and record count, lets the user switch stage without going
back to the summary, and lists the active filters. It only sets state the dashboard already
owns (``dashboard_etapas_page``, ``of_status``, ``of_tipos``, ``of_cats``); the counts are
the summary's own figures, so no query or stage definition is repeated or changed.
"""

from dataclasses import dataclass
from html import escape

import streamlit as st

import executive_drilldown as drilldown
import glossary_terms as gt
from dashboard_navigation import PAGE_SUMMARY

ALL_KEY = "__all__"
NO_ORDER_KEY = "__no_order__"
GENERIC_HELP = gt.get("estado_expediente").definition
ALL_HELP = gt.get("sin_adjudicar").definition


@dataclass(frozen=True)
class StageOption:
    key: str
    label: str
    count: int
    description: str
    kind: str
    param: str | None = None


def build_stage_options(counts: dict) -> list[StageOption]:
    """Stages from the summary's own counts, plus the stages every user expects to see."""
    stages = {str(status): int(total) for status, total in counts.get("stage", {}).items()}
    for status in ("Recepción de ofertas", "Desierto"):
        stages.setdefault(status, 0)
    ordered = sorted(stages.items(), key=lambda item: (-item[1], item[0]))
    options = [
        StageOption(ALL_KEY, "Todos los estados", sum(stages.values()), ALL_HELP, "all"),
        *(
            StageOption(
                f"status:{status}", status, total, gt.status_description(status),
                drilldown.STAGE, status,
            )
            for status, total in ordered
        ),
        StageOption(
            NO_ORDER_KEY, drilldown.NO_ORDER_STAGE, int(counts.get(drilldown.NO_ORDER, 0)),
            gt.status_description(drilldown.NO_ORDER_STAGE), drilldown.NO_ORDER,
        ),
    ]
    return options


def active_stage_key(state) -> str | None:
    """Key of the stage currently shown, or None outside the stage view."""
    if state.get("dashboard_etapas_page") == drilldown.ETAPAS_NO_ORDER:
        return NO_ORDER_KEY
    status = state.get("of_status", drilldown.ALL_STATUSES)
    return ALL_KEY if status == drilldown.ALL_STATUSES else f"status:{status}"


def select_stage(kind: str, param: str | None = None) -> None:
    """Button callback: switch stage keeping municipality, main filters and local filters."""
    state = st.session_state
    state["dashboard_active_page"] = drilldown.PAGE_OPEN_STAGES
    if kind == drilldown.NO_ORDER:
        state["dashboard_etapas_page"] = drilldown.ETAPAS_NO_ORDER
    else:
        state["dashboard_etapas_page"] = drilldown.ETAPAS_UNAWARDED
        state["of_status"] = param if kind == drilldown.STAGE else drilldown.ALL_STATUSES
    state.pop(drilldown.STATE_KEY, None)


def active_filters(state, institution: str) -> list[str]:
    """Plain-language chips for what is filtering the records on screen."""
    chips = [f"Institución: {institution}"]
    if state.get("dashboard_etapas_page") == drilldown.ETAPAS_NO_ORDER:
        chips.append(f"Etapa: {drilldown.NO_ORDER_STAGE}")
    else:
        status = state.get("of_status", drilldown.ALL_STATUSES)
        chips.append("Etapa: todos los estados" if status == drilldown.ALL_STATUSES else f"Etapa: {status}")
        for label, key in (("Tipo", "of_tipos"), ("Categoría", "of_cats")):
            if state.get(key):
                chips.append(f"{label}: {', '.join(map(str, state[key]))}")
    return chips


def filters_are_active(state, main_filters_active: bool) -> bool:
    if state.get("dashboard_etapas_page") == drilldown.ETAPAS_NO_ORDER:
        return main_filters_active
    return bool(
        state.get("of_status", drilldown.ALL_STATUSES) != drilldown.ALL_STATUSES
        or state.get("of_tipos") or state.get("of_cats")
    )


def clear_filters(reset_main_filters) -> None:
    """Button callback: remove the filters that apply to the stage on screen."""
    state = st.session_state
    if state.get("dashboard_etapas_page") == drilldown.ETAPAS_NO_ORDER:
        reset_main_filters()
    else:
        state["of_status"] = drilldown.ALL_STATUSES
        state["of_tipos"] = []
        state["of_cats"] = []
    state.pop(drilldown.STATE_KEY, None)


def render_stage_panel(
    counts: dict, institution: str, scope_note: str, reset_main_filters, main_filters_active: bool,
) -> None:
    state = st.session_state
    options = build_stage_options(counts)
    active_key = active_stage_key(state)
    active = next((option for option in options if option.key == active_key), None)
    with st.container(key="obs_stage_nav"):
        st.markdown(
            '<p class="obs-nav-title">Elija una etapa</p>'
            f'<p class="obs-stage-note">Institución seleccionada: <strong>{escape(institution)}</strong>. '
            f"{escape(scope_note)}</p>",
            unsafe_allow_html=True,
        )
        for column, option in zip(st.columns(len(options)), options):
            with column:
                is_active = option.key == active_key
                st.button(
                    f"{'✔ ' if is_active else ''}{option.label}: {option.count:,}",
                    key=f"stage_pick_{option.key}", type="primary" if is_active else "secondary",
                    use_container_width=True, disabled=option.count == 0 and not is_active,
                    on_click=select_stage, args=(option.kind, option.param),
                )
                st.markdown(
                    f'<p class="obs-nav-desc">{escape(option.description)}</p>'
                    + ('<p class="obs-stage-empty">Sin registros con la selección actual.</p>'
                       if option.count == 0 else ""),
                    unsafe_allow_html=True,
                )
        if active is not None:
            st.markdown(
                '<div class="obs-nav-status" role="status"><strong>Etapa seleccionada:</strong> '
                f"{escape(active.label)} · {active.count:,} "
                f'{"registro" if active.count == 1 else "registros"}. {escape(active.description)}</div>',
                unsafe_allow_html=True,
            )
            if active.count == 0:
                st.info("No hay procedimientos en esta etapa. Elija otra etapa o limpie los filtros.")
        st.markdown(
            '<div class="obs-filter-summary" role="status" aria-label="Filtros activos">'
            + "".join(
                f'<span class="obs-filter-chip">{escape(chip)}</span>'
                for chip in active_filters(state, institution)
            )
            + "</div>",
            unsafe_allow_html=True,
        )
        # The summary banner already offers these actions while its filter is applied.
        if not drilldown.current_drill(state):
            back_column, clear_column, _ = st.columns([1, 1, 2])
            back_column.button(
                "← Volver al Resumen Ejecutivo", key="stage_back", on_click=_back_to_summary,
                help="Conserva la municipalidad y los filtros principales.",
            )
            clear_column.button(
                "Limpiar filtros", key="stage_clear", on_click=clear_filters,
                args=(reset_main_filters,),
                disabled=not filters_are_active(state, main_filters_active),
            )


def _back_to_summary() -> None:
    st.session_state.pop(drilldown.STATE_KEY, None)
    st.session_state["dashboard_active_page"] = PAGE_SUMMARY
