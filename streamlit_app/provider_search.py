"""Supplier search results, explicit selection and accessible result feedback."""

import hashlib
from html import escape
import logging

import pandas as pd
import streamlit as st

from display_values import display_text
from provider_history import paginate
from supplier_relationships import ID, NAME, supplier_key

logger = logging.getLogger(__name__)

RESULTS_RUNTIME = """
<style>
#provider-search-heading, #provider-search-detail-heading, #provider-history-heading { scroll-margin-top: 72px; }
#provider-search-heading:focus-visible, #provider-search-detail-heading:focus-visible, #provider-history-heading:focus-visible {
  outline: 3px solid #25243A; outline-offset: 3px;
}
@keyframes obs-provider-new { from { box-shadow: 0 0 0 3px #B9ACDF; } to { box-shadow: none; } }
.obs-provider-new { outline: 2px solid #B9ACDF; outline-offset: 3px; animation: obs-provider-new 1.8s ease-out; }
@media (prefers-reduced-motion: reduce) { .obs-provider-new { animation: none; } }
</style>
<script>
(() => {
  if (window.__obsProviderSearch) return;
  window.__obsProviderSearch = true;
  let lastResults = null, lastSelection = null, queued = false;
  function reveal(target, box, alignStart) {
    if (!target || !target.getClientRects().length) return;
    const r = target.getBoundingClientRect();
    const height = window.visualViewport ? window.visualViewport.height : window.innerHeight;
    const offset = parseFloat(getComputedStyle(document.documentElement)
      .getPropertyValue('--obs-analysis-offset')) || 64;
    target.style.scrollMarginTop = offset + 'px';
    if (alignStart) target.scrollIntoView({block: 'start', behavior: 'instant'});
    else if (r.top < offset || r.bottom > height) target.scrollIntoView({block: 'nearest', behavior: 'instant'});
    if (box) {
      box.classList.remove('obs-provider-new');
      requestAnimationFrame(() => box.classList.add('obs-provider-new'));
      setTimeout(() => box.classList.remove('obs-provider-new'), 1900);
    }
  }
  function announce(text) {
    let live = document.getElementById('provider-search-live');
    if (!live) {
      live = document.createElement('div');
      live.id = 'provider-search-live';
      live.className = 'obs-sr-only';
      live.setAttribute('role', 'status');
      live.setAttribute('aria-live', 'polite');
      live.setAttribute('aria-atomic', 'true');
      document.body.appendChild(live);
    }
    live.textContent = '';
    requestAnimationFrame(() => { live.textContent = text; });
  }
  function update() {
    queued = false;
    const status = document.getElementById('provider-search-status');
    if (!status || !status.getClientRects().length || document.querySelector('[role="dialog"]')) return;
    const heading = document.getElementById('provider-search-heading');
    if (!heading || !heading.getClientRects().length) return;
    if (status.dataset.token !== lastResults) {
      const box = status.closest('.st-key-provider_search_results');
      const firstCard = box && box.querySelector('[class*="st-key-provider_result_"]:not([class*="provider_result_open_"])');
      if (Number(status.dataset.total) > 0 && !firstCard) return;
      lastResults = status.dataset.token;
      announce(status.textContent);
      if (status.dataset.attention === 'true' && Number(status.dataset.total) > 0) {
        reveal(firstCard, box);
      }
    }
    const selection = document.getElementById('provider-search-selection');
    if (!selection || selection.dataset.token === lastSelection) return;
    const selected = selection.dataset.selected;
    const target = document.getElementById(selected ? 'provider-history-heading' : 'provider-search-heading');
    const ready = document.getElementById('provider-search-detail-ready');
    if (!target || (selected && (
      target.dataset.provider !== selected || target.dataset.token !== selection.dataset.token ||
      !ready || ready.dataset.provider !== selected || ready.dataset.token !== selection.dataset.token
    ))) return;
    lastSelection = selection.dataset.token;
    if (Number(selection.dataset.revision) > 0) {
      target.focus({preventScroll: true});
      reveal(target, target.closest(selected ? '.st-key-provider_search_detail' : '.st-key-provider_search_results'), Boolean(selected));
    }
  }
  function schedule() {
    if (!queued) { queued = true; requestAnimationFrame(update); }
  }
  new MutationObserver(schedule).observe(document.body, {childList: true, subtree: true});
  schedule();
})();
</script>
"""


def request_search() -> None:
    st.session_state["_provider_search_revision"] = st.session_state.get("_provider_search_revision", 0) + 1


def _selection_changed() -> None:
    st.session_state["_provider_selection_revision"] = st.session_state.get("_provider_selection_revision", 0) + 1
    if st.session_state.get("dashboard_selected_provider") is None:
        st.session_state["_provider_closed_scope"] = st.session_state.get("_provider_search_scope")
    else:
        st.session_state.pop("_provider_closed_scope", None)
        st.session_state["provider_history_open"] = True


def select_provider(identifier) -> None:
    st.session_state["dashboard_selected_provider"] = identifier
    _selection_changed()


def selection_token() -> str:
    return hashlib.sha256(repr((
        st.session_state.get("_provider_search_scope"),
        st.session_state.get("_provider_selection_revision", 0),
        st.session_state.get("dashboard_selected_provider"),
    )).encode()).hexdigest()[:20]


def history_heading(identifier: str, name: str) -> None:
    st.html(
        f'<h3 id="provider-history-heading" tabindex="-1" data-provider="{escape(identifier, quote=True)}" '
        f'data-token="{selection_token()}">Adjudicaciones de {escape(display_text(name))} '
        f'· {escape(identifier)}</h3>',
    )


def detail_ready(identifier: str) -> None:
    st.html(
        f'<span id="provider-search-detail-ready" data-provider="{escape(identifier, quote=True)}" '
        f'data-token="{selection_token()}" hidden></span>',
    )


def result_options(candidates: pd.DataFrame, aggregates: pd.DataFrame) -> pd.DataFrame:
    required = {ID, NAME}
    if required - set(candidates) or {ID, "n_adjudicaciones", "monto_total"} - set(aggregates):
        logger.error("Supplier search: incompatible candidate or aggregate schema")
        raise ValueError("No está disponible el esquema de resultados de proveedores.")
    if aggregates[ID].duplicated().any():
        logger.error("Supplier search: repeated supplier aggregate key")
        raise ValueError("No se pudo verificar un resultado único por proveedor.")
    options = candidates.copy()
    options[ID] = options[ID].map(supplier_key)
    options = options.dropna(subset=[ID]).drop_duplicates(ID)
    lookup = aggregates.set_index(ID)
    options["n_adjudicaciones"] = options[ID].map(lookup["n_adjudicaciones"]).fillna(0).astype(int)
    options["_monto_filtro"] = options[ID].map(lookup["monto_total"])
    return options.sort_values(
        ["_monto_filtro", NAME, ID], ascending=[False, True, True], na_position="last",
    ).set_index(ID, drop=False)


def heading() -> None:
    st.html(
        '<h3 id="provider-search-heading" tabindex="-1">Resultados de la búsqueda</h3>',
    )
    st.html(RESULTS_RUNTIME, unsafe_allow_javascript=True)


def render_results(candidates: pd.DataFrame, aggregates: pd.DataFrame, scope: tuple):
    from data_availability import DataAvailability, log_status, render_status

    try:
        options = result_options(candidates, aggregates)
    except (ValueError, KeyError, TypeError) as exc:
        logger.error("Supplier search results unavailable (%s)", type(exc).__name__)
        log_status(DataAvailability.QUERY_ERROR, source="adjudicatarios/proveedores", field="search",
                   error_type=type(exc).__name__, logger=logger)
        render_status(DataAvailability.QUERY_ERROR, detail="Sus filtros se conservan.")
        st.button("Reintentar búsqueda de proveedores", key="provider_search_retry")
        st.stop()
    changed = st.session_state.get("_provider_search_scope") != scope
    if changed:
        st.session_state["_provider_search_scope"] = scope
        st.session_state["dashboard_selected_provider"] = None
        st.session_state.pop("_provider_closed_scope", None)
        st.session_state["provider_results_page"] = 1
    if st.session_state.get("dashboard_selected_provider") not in options.index:
        st.session_state["dashboard_selected_provider"] = None
    if (len(options) == 1 and st.session_state.get("dashboard_selected_provider") is None
            and st.session_state.get("_provider_closed_scope") != scope):
        select_provider(options.index[0])
    selected = st.session_state.get("dashboard_selected_provider")
    total = len(options)
    if total == 0:
        message = "0 proveedores encontrados. Ningún proveedor coincide con la búsqueda y los filtros."
    elif total == 1:
        message = "1 proveedor encontrado. " + (
            "Su ficha e historial se muestran debajo de los resultados." if selected is not None
            else "Pulse Ver adjudicaciones para consultar su ficha e historial."
        )
    else:
        message = f"{total:,} proveedores encontrados. Elija Ver adjudicaciones en la empresa correcta."
    revision = st.session_state.get("_provider_search_revision", 0)
    token = hashlib.sha256(repr((scope, revision, tuple(options.index))).encode()).hexdigest()[:20]
    selection_revision = st.session_state.get("_provider_selection_revision", 0)
    st.markdown(
        f'<p id="provider-search-status" '
        f'data-token="{token}" data-total="{total}" data-attention="{str(revision > 0).lower()}">'
        f'<strong>{escape(message)}</strong></p>'
        f'<span id="provider-search-selection" data-token="{selection_token()}" '
        f'data-revision="{selection_revision}" data-selected="{escape(selected or "", quote=True)}"></span>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Proveedores conocidos en esta institución que coinciden con nombre, cédula y naturaleza jurídica. "
        "Las adjudicaciones de cada resultado corresponden al período y filtros actuales."
    )
    if not total:
        st.info("Ningún proveedor coincide con la búsqueda. Revise el nombre, la cédula o los filtros.")
        return None, options
    initial = paginate(options, int(st.session_state.get("provider_results_page", 1)), 5)
    st.session_state["provider_results_page"] = initial.number
    number = st.number_input(
        "Página de resultados de proveedores", min_value=1, max_value=initial.pages, step=1,
        disabled=initial.pages == 1, key="provider_results_page",
    )
    page = paginate(options, number, 5)
    st.caption(f"Mostrando {page.first}–{page.last} de {total:,} proveedores.")
    for identifier, row in page.rows.iterrows():
        with st.container(border=True, key=f"provider_result_{identifier}"):
            text_col, action_col = st.columns([4, 2], vertical_alignment="center")
            text_col.markdown(
                f"**{escape(display_text(row[NAME]))}**"
                + (" · **Seleccionado**" if identifier == selected else ""),
            )
            text_col.caption(
                f"Identificación jurídica: {identifier} · Adjudicaciones: {row['n_adjudicaciones']:,}"
            )
            action_col.button(
                f"Ver adjudicaciones · {identifier}", key=f"provider_result_open_{identifier}",
                on_click=select_provider, args=(identifier,), width="stretch",
            )
    selected = st.selectbox(
        "Seleccione un proveedor", options.index.tolist(), index=None,
        placeholder="Elija un resultado; no se selecciona una empresa automáticamente",
        format_func=lambda value: f"{display_text(options.at[value, NAME])} · {value}",
        key="dashboard_selected_provider", on_change=_selection_changed,
        help="Alternativa de teclado para seleccionar cualquier resultado, incluso en otras páginas.",
    )
    if selected is None:
        st.info("Seleccione «Ver adjudicaciones» en un resultado para abrir la ficha y su historial.")
    return selected, options


def detail_heading(identifier: str, name: str) -> None:
    st.html(
        f'<h3 id="provider-search-detail-heading" tabindex="-1" data-provider="{escape(identifier, quote=True)}">'
        f'Ficha seleccionada: {escape(display_text(name))}</h3>',
    )
    st.caption(f"Proveedor seleccionado · Identificación jurídica: {identifier}")
    st.button("Cerrar detalle del proveedor", key="provider_search_close", on_click=select_provider, args=(None,))
