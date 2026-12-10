"""Visible context for the actual query, separate from saved, unapplied filters."""

from collections.abc import Iterable
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime
from html import escape
import json
import re
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


SCOPE_KEY = "_obs_analysis_scope"
BAR_KEY = "_obs_analysis_bar"


def current_year() -> int:
    return datetime.now(ZoneInfo("America/Costa_Rica")).year


def effective_years(available: Iterable[int], selected: Iterable[int]) -> tuple[int, ...]:
    available = set(int(year) for year in available)
    selected = set(int(year) for year in selected)
    return tuple(sorted(available.intersection(selected) if selected else available))


def years_text(years: tuple[int, ...] | None) -> str:
    if years is None:
        return "Sin filtro temporal"
    if not years:
        return "Sin datos para el período seleccionado"
    if len(years) > 2 and years == tuple(range(years[0], years[-1] + 1)):
        return f"{years[0]}–{years[-1]}"
    return ", ".join(map(str, years))


@dataclass(frozen=True)
class Scope:
    institution: str
    years: tuple[int, ...] | None
    updated: str
    source: str
    filters: tuple[tuple[str, str], ...] = ()
    note: str = ""
    statuses: tuple[tuple[int, str], ...] = ()
    calendar_year: int = 0
    period_label: str = ""

    @property
    def partial_years(self) -> tuple[int, ...]:
        year_now = self.calendar_year or current_year()
        statuses = dict(self.statuses)
        return tuple(year for year in self.years or ()
                     if year == year_now or statuses.get(year) == "current_year_to_date")

    @property
    def closed_years(self) -> tuple[int, ...]:
        return tuple(sorted({year for year, status in self.statuses
                             if status == "completed_year" and year in (self.years or ())
                             and year < (self.calendar_year or current_year())
                             and year not in self.partial_years}))

    @property
    def period(self) -> str:
        text = self.period_label or years_text(self.years)
        if self.partial_years:
            text += " · Datos parciales: " + ", ".join(map(str, self.partial_years))
        return text

    @property
    def comparison_warning(self) -> str:
        if self.partial_years and set(self.years or ()).difference(self.partial_years):
            return ("Se comparan años anteriores con datos parciales. "
                    "Los acumulados parciales no representan un cierre fiscal.")
        if self.partial_years:
            return "Año en curso o período parcial según la fuente; no representa un cierre fiscal."
        return ""

    @property
    def caption(self) -> str:
        return f"{self.institution} · {self.period}"

    def payload(self) -> dict:
        return {
            "institution": self.institution, "years": self.years,
            "period": self.period, "updated": self.updated, "source": self.source,
            "filters": self.filters, "note": self.note,
        }


def cgr_scope(base: Scope, rows: pd.DataFrame, years: tuple[int, ...]) -> Scope:
    dates = pd.to_datetime(rows["retrieval_date"], errors="coerce", format="mixed").dropna()
    if dates.empty:
        updated = "No disponible para la selección"
    elif dates.min().date() == dates.max().date():
        updated = dates.max().strftime("%d/%m/%Y") + " (consulta de la fuente)"
    else:
        updated = f"{dates.min():%d/%m/%Y}–{dates.max():%d/%m/%Y} (consultas de la fuente)"
    statuses = tuple(
        (int(year), str(status))
        for year, status in rows[["fiscal_year", "period_status"]].drop_duplicates().itertuples(index=False, name=None)
    ) or tuple((year, status) for year, status in base.statuses if year in years)
    return replace(base, years=years, updated=updated, source="CGR-SIPP", statuses=statuses)


def begin_render() -> None:
    st.session_state.pop(SCOPE_KEY, None)
    st.session_state.pop(BAR_KEY, None)


def get_scope() -> Scope | None:
    return st.session_state.get(SCOPE_KEY)


def activate(scope: Scope, *, bar: bool = False) -> None:
    st.session_state[SCOPE_KEY] = scope
    if bar:
        st.session_state[BAR_KEY] = scope
    payload = escape(json.dumps(scope.payload(), ensure_ascii=False), quote=True)
    st.html(f'<span class="obs-analysis-scope-marker" data-scope="{payload}" hidden></span>')


@contextmanager
def using_scope(scope: Scope):
    previous = get_scope()
    activate(scope)
    try:
        yield
    finally:
        if previous is not None:
            activate(previous)
        else:
            st.session_state.pop(SCOPE_KEY, None)


def annotate_figure(figure: go.Figure, scope: Scope | None = None) -> None:
    scope = scope or get_scope()
    if scope is None:
        return
    meta = figure.layout.meta
    meta = dict(meta) if isinstance(meta, dict) else {"original_meta": meta}
    original = meta.get("_obs_original_title", figure.layout.title.text or "")
    meta["_obs_original_title"] = original
    meta["analytical_context"] = scope.payload()
    figure.update_layout(title_text=f"{original}<br>{escape(scope.period)}", meta=meta)
    for axis in (*figure.select_xaxes(), *figure.select_yaxes()):
        label = (axis.title.text or "").casefold()
        if "año" in label or "year" in label:
            axis.labelalias = {
                **(axis.labelalias or {}),
                **{str(year): f"{year} (parcial)" for year in scope.partial_years},
            }


def bar_html(scope: Scope, saved: tuple[tuple[str, str], ...]) -> str:
    filters = "".join(
        f'<li><strong>{escape(label)}:</strong> {escape(value)}</li>'
        for label, value in scope.filters
    ) or "<li>Sin filtros locales adicionales.</li>"
    saved_html = "".join(
        f'<li><strong>{escape(label)}:</strong> {escape(value)}</li>'
        for label, value in saved
    )
    short_warning = ("Comparación con períodos parciales: no equivalen a cierres fiscales."
                     if scope.partial_years and set(scope.years or ()).difference(scope.partial_years)
                     else "Datos parciales; no representan un cierre fiscal.")
    warning = (f'<p class="obs-analysis-warning" role="note">{escape(short_warning)}</p>'
               if scope.comparison_warning else "")
    payload = escape(json.dumps(scope.payload(), ensure_ascii=False), quote=True)
    closed = ("<p>Cerrados según la fuente: " + escape(years_text(scope.closed_years)) + ".</p>"
              if scope.closed_years else "")
    dates = list(dict.fromkeys(re.findall(r"\d{2}/\d{2}/\d{4}", scope.updated)))
    compact_updated = "–".join(dates) if dates else scope.updated
    return (
        f'<section class="obs-analysis-bar" aria-label="Contexto del análisis" data-scope="{payload}">'
        f'<strong>{escape(scope.institution)}</strong>'
        f'<p class="obs-analysis-period" role="status">Período: {escape(scope.period)}</p>'
        f'<p>Actualización: {escape(compact_updated)} · {escape(scope.source)}</p>'
        + warning
        + '<details><summary>Filtros y alcance de esta vista</summary>'
        + f'<p>{escape(scope.note)}</p><p>Actualización detallada: {escape(scope.updated)}</p>'
        + closed + f"<ul>{filters}</ul>"
        + ("<p>Selección guardada (no necesariamente aplicada a esta vista):</p><ul>"
           + saved_html + "</ul>" if saved_html else "")
        + "</details></section>"
    )


RUNTIME = """
(function () {
  if (window.__obsAnalysisContext) return;
  window.__obsAnalysisContext = true;
  let pending = false;
  function enhanceRoot(root) {
    const bar = document.querySelector('.obs-analysis-bar');
    const dialog = root.matches('[role="dialog"]');
    const firstMarker = dialog && root.querySelector('.obs-analysis-scope-marker');
    if (dialog && !firstMarker) return;
    let scope = firstMarker ? JSON.parse(firstMarker.getAttribute('data-scope'))
      : (bar ? JSON.parse(bar.getAttribute('data-scope')) : null);
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
    const targets = [];
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (node.classList.contains('obs-analysis-scope-marker')) {
        scope = JSON.parse(node.getAttribute('data-scope'));
      } else if (scope && node.matches(
        '[data-testid="stMetric"],.obs-card,.cgr-kpi-card,' +
        '[data-testid="stDataFrame"],table,[data-testid="stHeading"] h2,[data-testid="stHeading"] h3,' +
        '.observador-section-title,.observador-header h1'
      )) {
        if (node.closest('[class*="st-key-obs_sources"],.obs-analysis-bar') || node.matches('.obs-explain-table') ||
            (node.tagName === 'TABLE' && node.closest('[data-testid="stDataFrame"]'))) continue;
        targets.push([node, scope]);
      }
    }
    targets.forEach(([node, scope]) => {
      const heading = node.matches('h1,h2,h3,.observador-section-title');
      const container = node.tagName === 'TABLE'
        ? (node.querySelector('caption') || node.createCaption()) : node;
      let caption = container.querySelector(':scope > .obs-analysis-caption');
      if (!caption) {
        caption = document.createElement(heading || node.tagName === 'TABLE' ? 'span' : 'p');
        caption.className = 'obs-analysis-caption';
        container.appendChild(caption);
      }
      const text = heading ? ' · ' + scope.period : scope.institution + ' · ' + scope.period;
      if (caption.textContent !== text) caption.textContent = text;
      node.dataset.analysisYears = JSON.stringify(scope.years);
      node.dataset.analysisUpdated = scope.updated;
    });
  }
  function enhance() {
    pending = false;
    const main = document.querySelector('[data-testid="stMainBlockContainer"]');
    if (main) enhanceRoot(main);
    document.querySelectorAll('[role="dialog"]').forEach(enhanceRoot);
    const bar = document.querySelector('.st-key-obs_analysis_context');
    if (bar) document.documentElement.style.setProperty(
      '--obs-analysis-offset', (bar.getBoundingClientRect().height + 80) + 'px'
    );
  }
  new MutationObserver(() => {
    if (!pending) { pending = true; requestAnimationFrame(enhance); }
  }).observe(document.body, {childList:true, subtree:true});
  enhance();
})();
"""

STYLES = """
<style>
.st-key-obs_analysis_context {
  background: var(--obs-card, white); border: 1px solid var(--obs-border, #E9E8F1);
  border-radius: 10px; padding: .6rem .8rem; box-shadow: var(--obs-shadow);
}
[data-testid="stLayoutWrapper"]:has(> .st-key-obs_analysis_context) {
  position: sticky; top: 3.5rem; z-index: 50;
}
.st-key-dashboard_active_page h2,.st-key-dashboard_active_page h3,
.st-key-dashboard_active_page [data-testid="stDataFrame"] {
  scroll-margin-top: var(--obs-analysis-offset, 14rem);
}
.obs-analysis-bar p { margin: .15rem 0; font-size: .84rem; line-height: 1.35; }
.obs-analysis-bar .obs-analysis-period { font-weight: 700; color: var(--obs-text, #25243A); }
.obs-analysis-bar summary { cursor: pointer; font-size: .84rem; }
.obs-analysis-bar details[open] { max-height: 25vh; overflow: auto; }
.obs-analysis-bar .obs-analysis-warning { color: #674B00; }
.obs-analysis-caption { font-size: .78rem !important; font-weight: 400; color: #555064; margin: .2rem 0; }
.observador-header .obs-analysis-caption { display: block; }
.stElementContainer:has(.obs-analysis-scope-marker) { display: none; }
.obs-analysis-bar summary:focus-visible { outline: 3px solid #25243A; }
@media(max-width:640px) {
  .st-key-obs_analysis_context { padding: .4rem .6rem; }
  .obs-analysis-bar p { font-size: .8rem; }
}
</style>
"""
