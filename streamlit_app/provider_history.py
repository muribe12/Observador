"""A provider's final-award relationships: one filtered universe, count and pages."""

from dataclasses import dataclass
import hashlib
import logging
import math

import pandas as pd

from display_values import display_text, format_date, format_number
from procurement_status import parse_sicop_dates
from supplier_relationships import ID, NAME, PROC, key, supplier_key
from data_availability import DataAvailability, log_status, render_status
import data_reporting

logger = logging.getLogger(__name__)
INSTITUTION = "institucion_id"
AWARD_KEY = [INSTITUTION, PROC, ID]
CONTEXT = ["fecha_adj", "no acto", "tipo procedimiento", "categoría", "etapa", "descripción"]
DISPLAY_COLUMNS = {
    PROC: "Procedimiento", "descripción": "Descripción",
    "institución compradora": "Institución compradora", NAME: "Proveedor", ID: "Cédula proveedor",
    "fecha_adj": "Fecha adjudicación", "monto_crc": "Monto adjudicado (CRC)", "moneda": "Moneda",
    "etapa": "Estado", "tipo procedimiento": "Tipo de procedimiento",
    "no sicop": "Cartel SICOP", "no acto": "Acto SICOP", "categoría": "Categoría",
}


def build_awards(links: pd.DataFrame, procedures: pd.DataFrame, institution: str) -> pd.DataFrame:
    """Only identified, published awardees of firm awarded procedures; never contract inference."""
    columns = [*AWARD_KEY, NAME, "no sicop", *CONTEXT, "fuente relación"]
    if links.attrs.get("retrieval_error") or procedures.attrs.get("retrieval_error"):
        log_status(DataAvailability.QUERY_ERROR, source="adjudicatarios/adjudicaciones", field="history",
                   identifiers={"institution": institution}, error_type="source_recovery", logger=logger)
        raise ValueError("No se recuperaron las fuentes del historial.")
    institution_id = key(institution)
    if institution_id is None:
        logger.error("Provider award history: institution key missing")
        raise ValueError("Debe seleccionar una institución para consultar adjudicaciones.")
    if links.empty or procedures.empty:
        return pd.DataFrame(columns=columns).astype({"fecha_adj": "datetime64[ns]"})
    required = {PROC, ID, NAME, "fuente relación"}
    if missing := required - set(links):
        logger.error("Provider award history: missing relationship columns %s", sorted(missing))
        raise ValueError("El esquema de relaciones no permite consultar adjudicaciones.")
    if PROC not in procedures:
        logger.error("Provider award history: missing procedure key")
        raise ValueError("Falta la clave de procedimiento para consultar adjudicaciones.")
    out = links.copy()
    if INSTITUTION in out:
        out = out[out[INSTITUTION].map(key).eq(institution_id)]
    out[PROC] = out[PROC].map(key)
    out[ID] = out[ID].map(supplier_key)
    out = out[
        out["fuente relación"].astype("string").str.startswith("adjudicatarios", na=False)
    ].dropna(subset=[PROC, ID])
    context_source = procedures
    if INSTITUTION in context_source:
        context_source = context_source[context_source[INSTITUTION].map(key).eq(institution_id)]
    context = context_source.reindex(columns=[PROC, *CONTEXT]).copy()
    context[PROC] = context[PROC].map(key)
    context["fecha_adj"] = parse_sicop_dates(context["fecha_adj"])
    context = context.dropna(subset=[PROC]).drop_duplicates()
    if context[PROC].duplicated().any():
        logger.error("Provider award history: contradictory procedure context")
        raise ValueError("Hay varias versiones analíticas para un procedimiento.")
    out = out.drop(columns=CONTEXT, errors="ignore").merge(
        context, on=PROC, how="inner", validate="many_to_one",
    )
    out[INSTITUTION] = institution_id
    return (
        out.reindex(columns=columns).drop_duplicates(AWARD_KEY)
        .sort_values(["fecha_adj", PROC, ID], ascending=[False, True, True], na_position="last")
        .reset_index(drop=True)
    )


def filter_rows(frame: pd.DataFrame, *, years=(), types=(), categories=(),
                stages=(), include_unknown: bool = True) -> pd.DataFrame:
    """Shared dashboard predicates: multiple selected values mean OR, dimensions mean AND."""
    out = frame.copy()
    if not include_unknown:
        out = out.dropna(subset=["fecha_adj", "tipo procedimiento", "categoría"])
    for selected, column in (
        (years, "fecha_adj"), (types, "tipo procedimiento"),
        (categories, "categoría"), (stages, "etapa"),
    ):
        if selected:
            values = out[column].dt.year if column == "fecha_adj" else out[column]
            out = out[values.isin(selected) | (out[column].isna() & include_unknown)]
    return out


def for_provider(awards: pd.DataFrame, identifier) -> pd.DataFrame:
    normalized = supplier_key(identifier)
    if normalized is None:
        log_status(DataAvailability.RELATIONSHIP_NOT_RESOLVED, source="adjudicatarios", field=ID,
                   error_type="invalid_supplier_key", logger=logger)
        raise ValueError("No se verificó la identificación del proveedor para consultar su historial.")
    return awards[awards[ID].eq(normalized)].copy()


@dataclass(frozen=True)
class AwardPage:
    rows: pd.DataFrame
    number: int
    size: int
    total: int
    pages: int
    first: int
    last: int


def paginate(awards: pd.DataFrame, number: int = 1, size: int = 25) -> AwardPage:
    if (isinstance(number, bool) or not isinstance(number, int) or number < 1
            or isinstance(size, bool) or not isinstance(size, int) or size < 1):
        logger.error("Provider history pagination: invalid page or page size")
        raise ValueError("La página y su tamaño deben ser enteros positivos.")
    total = len(awards)
    pages = max(1, math.ceil(total / size))
    number = min(number, pages)
    start = (number - 1) * size
    rows = awards.iloc[start:start + size].copy()
    return AwardPage(rows, number, size, total, pages, start + 1 if total else 0, start + len(rows))


def view_rows(awards: pd.DataFrame, query: str = "", sort_by: str = "Fecha adjudicación",
              descending: bool = True) -> pd.DataFrame:
    """Search only within the counted universe; sort the full result before paging."""
    columns = {label: column for column, label in DISPLAY_COLUMNS.items()}
    if sort_by not in columns or columns[sort_by] not in awards:
        logger.error("Provider history: unavailable sort column")
        raise ValueError("No está disponible la columna de ordenamiento del historial.")
    out = awards.copy()
    if query.strip():
        matches = pd.Series(False, index=out.index)
        for column in DISPLAY_COLUMNS:
            if column in out:
                matches |= out[column].astype("string").str.contains(
                    query.strip(), case=False, regex=False, na=False,
                )
        out = out[matches]
    sort_column = columns[sort_by]
    tie_breakers = [column for column in (PROC, ID) if column != sort_column]
    return out.sort_values(
        [sort_column, *tie_breakers], ascending=[not descending, *([True] * len(tie_breakers))],
        na_position="last", kind="stable",
    )


def accessible_table(page: AwardPage) -> str:
    shown = page.rows.reindex(columns=list(DISPLAY_COLUMNS)).rename(columns=DISPLAY_COLUMNS)
    readable = shown.map(display_text)
    readable["Fecha adjudicación"] = page.rows["fecha_adj"].map(format_date).to_numpy()
    readable["Monto adjudicado (CRC)"] = page.rows.get(
        "monto_crc", pd.Series(None, index=page.rows.index),
    ).map(lambda value: format_number(value, ",.2f")).to_numpy()
    caption = f"Adjudicaciones: página {page.number} de {page.pages}, {len(page.rows)} registros."
    table = readable.to_html(index=False, escape=True, border=0)
    table = table.replace("<thead>", f"<caption>{caption}</caption><thead>")
    table = table.replace("<th>", '<th scope="col">')
    return (
        '<div role="region" aria-label="Adjudicaciones de esta página" tabindex="0" '
        'style="overflow-x:auto;max-width:100%">' + table + "</div>"
    )


def _show_history() -> None:
    import streamlit as st
    st.session_state["provider_history_open"] = True


def _reset_page() -> None:
    import streamlit as st
    st.session_state["provider_history_page"] = 1


def render_history(awards: pd.DataFrame, scope: tuple, scope_text: str, open_procedure,
                   *, source_rows: pd.DataFrame | None = None, provider_id: str | None = None,
                   provider_name: str | None = None, open_contracts=None) -> None:
    import streamlit as st
    import procedure_detail
    import provider_search

    if provider_id:
        provider_search.history_heading(provider_id, provider_name or provider_id)
    else:
        st.subheader("Historial de adjudicaciones del proveedor")
    st.caption(scope_text)

    def report_history(local_filters=()):
        data_reporting.render(
            data_reporting.capture_context(
                "historial", {"institution": scope[0] if scope else None, "supplier": provider_id},
                source="SICOP (adjudicatarios de procedimientos en firme)",
                filters=(("Alcance del historial", scope_text), *local_filters),
            ),
            (data_reporting.Field("Total de adjudicaciones",
                                  display_text(None) if awards.attrs.get("retrieval_error") else str(len(awards)),
                                  "Plataforma / conteo de relaciones únicas publicadas"),),
            key="historial",
        )

    if awards.attrs.get("retrieval_error"):
        log_status(DataAvailability.QUERY_ERROR, source="adjudicatarios", field="history",
                   error_type="source_recovery", logger=logger)
        render_status(DataAvailability.QUERY_ERROR)
        report_history()
        st.button("Reintentar adjudicaciones", key="provider_history_retry")
        return
    st.metric("Adjudicaciones encontradas", f"{len(awards):,}")
    st.button(
        "Ver adjudicaciones", key="provider_history_show", on_click=_show_history,
        help=f"Consultar las {len(awards):,} adjudicaciones que componen el indicador del proveedor.",
    )
    if not st.session_state.get("provider_history_open", False):
        report_history()
        return
    st.caption(
        "Una adjudicación única es la relación institución–procedimiento–proveedor del resultado "
        "publicado. Las líneas, monedas y versiones contractuales no añaden adjudicaciones. "
        "Los montos se presentan en CRC, reconciliados con el mismo conjunto del indicador; "
        "no representan necesariamente la moneda original del acto."
    )
    if st.session_state.get("_provider_history_scope") != scope:
        st.session_state["_provider_history_scope"] = scope
        st.session_state["provider_history_page"] = 1
        st.session_state["provider_history_query"] = ""
    query = st.text_input(
        "Buscar dentro de las adjudicaciones", key="provider_history_query", on_change=_reset_page,
        help="Busca texto literal en los registros de este indicador, sin modificar los filtros principales.",
    )
    sort_by = st.selectbox(
        "Ordenar adjudicaciones por", list(DISPLAY_COLUMNS.values()),
        index=list(DISPLAY_COLUMNS.values()).index("Fecha adjudicación"),
        key="provider_history_sort", on_change=_reset_page,
    )
    direction = st.radio(
        "Dirección del orden", ["Descendente", "Ascendente"], horizontal=True,
        key="provider_history_direction", on_change=_reset_page,
    )
    size = st.selectbox(
        "Adjudicaciones por página", [10, 25, 50, 100], index=1, key="provider_history_size",
    )
    if st.session_state.get("_provider_history_size") != size:
        st.session_state["_provider_history_size"] = size
        st.session_state["provider_history_page"] = 1
    try:
        with st.spinner("Cargando adjudicaciones del proveedor…"):
            results = view_rows(awards, query, sort_by, direction == "Descendente")
            initial = paginate(results, int(st.session_state.get("provider_history_page", 1)), size)
    except (KeyError, ValueError, TypeError) as exc:
        logger.error("Provider history view unavailable (%s)", type(exc).__name__)
        log_status(DataAvailability.QUERY_ERROR, source="adjudicatarios", field="history",
                   error_type=type(exc).__name__, logger=logger)
        render_status(DataAvailability.QUERY_ERROR, detail="Sus filtros se conservan.")
        report_history()
        st.button("Reintentar adjudicaciones", key="provider_history_retry")
        return
    st.session_state["provider_history_page"] = initial.number
    number = st.number_input(
        "Página de adjudicaciones", min_value=1, max_value=initial.pages,
        step=1, key="provider_history_page", disabled=initial.pages == 1,
    )
    page = paginate(results, number, size)
    report_history((
        ("Búsqueda en historial", query or "Sin búsqueda"), ("Página", str(page.number)),
        ("Orden", sort_by), ("Dirección", direction), ("Tamaño de página", str(size)),
    ))
    import data_provenance

    evidence = pd.DataFrame() if source_rows is None else source_rows
    if not evidence.empty and {PROC, ID}.issubset(evidence):
        evidence = evidence[
            evidence[PROC].map(key).isin(page.rows[PROC])
            & evidence[ID].map(supplier_key).isin(page.rows[ID])
        ]
    info = data_provenance.get_context().infos.get("adjudicatarios")
    original = data_provenance.row_metadata(
        "Registros publicados de esta página", "adjudicatarios", evidence,
        (PROC, "no sicop", "no acto", ID), info=info, period=scope_text,
        method="Identificadores tal como están en el archivo de adjudicatarios; "
               "no se crean enlaces a expedientes a partir de ellos.",
    )
    data_provenance.render_metadata(
        (*original, *(item for item in data_provenance.methods_for("gasto_proveedores", scope_text)
                      if item.kind != data_provenance.DataKind.INFERRED)),
        label="Fuente y actualización del historial",
    )
    st.caption(
        f"Resultados de búsqueda: {len(results):,} · Total del indicador: {len(awards):,}. "
        "La búsqueda dentro del historial no modifica el total del proveedor."
    )
    st.caption(
        f"Mostrando {page.first}–{page.last} de {page.total:,} adjudicaciones · "
        f"{len(page.rows)} en la página actual · Página {page.number} de {page.pages} · "
        f"Total disponible con estos filtros: {page.total:,}."
    )
    if awards.empty:
        st.info("No se encontraron adjudicaciones publicadas para este proveedor con los filtros actuales.")
    elif results.empty:
        st.info("Ninguna adjudicación coincide con la búsqueda. Borre el texto para ver todo el historial.")
    else:
        shown = page.rows.reindex(columns=list(DISPLAY_COLUMNS)).rename(columns=DISPLAY_COLUMNS)
        signature = hashlib.sha256(
            repr((scope, query, sort_by, direction, page.number, size)).encode()
        ).hexdigest()[:16]
        st.caption(
            "Para abrir cualquier expediente con teclado, utilice el selector de procedimiento "
            "y los accesos a detalle y contratos encima de la tabla. "
            "«Volver a los resultados» conserva su búsqueda, orden y página."
        )
        with st.expander("Lectura accesible de esta página"):
            st.html(accessible_table(page))
        procedure_detail.dataframe_with_open(
            shown, f"provider_history_{signature}", "Procedimiento", open_procedure,
            open_contracts=open_contracts,
            hide_index=True, width="stretch",
            column_config={"Monto adjudicado (CRC)": st.column_config.NumberColumn(format="%.2f")},
        )
        data_reporting.render_rows(
            shown, module="adjudicacion",
            identifiers={"procedure": "Procedimiento", "supplier": "Cédula proveedor",
                         "tender": "Cartel SICOP", "award": "Acto SICOP"},
            source="SICOP / historial transformado a CRC", key=f"historial_{signature}",
        )
    exported = awards.reindex(columns=[INSTITUTION, *DISPLAY_COLUMNS]).rename(columns=DISPLAY_COLUMNS)
    st.download_button(
        "Descargar historial completo (CSV)", exported.to_csv(index=False).encode("utf-8-sig"),
        "historial_adjudicaciones_proveedor.csv", "text/csv", key="provider_history_download",
    )
    if provider_id:
        provider_search.detail_ready(provider_id)
