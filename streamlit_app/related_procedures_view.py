"""Explicit relationship criteria and non-misleading states inside the expediente."""

import logging

import pandas as pd
import streamlit as st

from display_values import render_dataframe
from drill_through import RelatedResult, RelatedState, related_procedure_result
from data_availability import DataAvailability, MESSAGES, HELP, log_status

logger = logging.getLogger(__name__)


def render_group(
    number: str, enriched: pd.DataFrame, criterion: str, institution: str,
    allowed_procedures: set[str] | None = None, failed_sources: tuple[str, ...] = (),
) -> None:
    provider = criterion == "provider"
    st.markdown("### Del mismo proveedor — identificación jurídica compartida" if provider else
                "### De la misma categoría")
    st.caption(
        f"Institución: {institution}. "
        + ("Se aplican los años, categorías y tipos de procedimiento de los filtros globales."
           if provider else
           "Histórico institucional de adjudicaciones, sin filtros globales de año, categoría o tipo.")
    )
    try:
        if failed_sources:
            logger.error("Related procedures unavailable: failed sources=%s", ",".join(failed_sources))
            log_status(DataAvailability.QUERY_ERROR, source=",".join(failed_sources), field=criterion,
                       identifiers={"procedure": number}, error_type="source_recovery", logger=logger)
            result = RelatedResult(enriched.iloc[:0], RelatedState.ERROR,
                                   "No fue posible consultar las fuentes necesarias para esta relación. "
                                   "No se puede concluir que no existan otros procedimientos.")
        else:
            result = related_procedure_result(number, enriched, criterion, allowed_procedures)
    except (ValueError, KeyError, TypeError) as exc:
        logger.error("Related procedure query failed: criterion=%s error=%s", criterion, type(exc).__name__)
        log_status(DataAvailability.QUERY_ERROR, source="enriched", field=criterion,
                   identifiers={"procedure": number}, error_type=type(exc).__name__, logger=logger)
        result = RelatedResult(enriched.iloc[:0], RelatedState.ERROR,
                               "No fue posible consultar los procedimientos relacionados. "
                               "Intente nuevamente o contacte al equipo de datos.")
    st.caption(result.explanation)
    if result.state == RelatedState.ERROR:
        st.error(MESSAGES[result.availability] + ". " + result.explanation)
    elif result.state == RelatedState.UNIDENTIFIED:
        st.warning(MESSAGES[result.availability] + ". Proveedor no identificado. " + result.explanation)
    elif result.state == RelatedState.INSUFFICIENT:
        st.info(MESSAGES[result.availability] + ". Información insuficiente. " + result.explanation)
    elif result.state == RelatedState.EMPTY:
        st.info("Sin procedimientos relacionados por este criterio dentro del alcance indicado. "
                "No es una conclusión sobre otras instituciones ni otros períodos.")
    else:
        limit = 10 if provider else 5
        display = result.rows.reindex(columns=[
            "número de procedimiento", "tipo procedimiento", "monto_total_crc",
            "fecha_adj" if provider else "proveedores",
            *(["Identificación jurídica compartida", "fuente relación"] if provider else []),
            "Razón de la relación",
        ]).head(limit).copy()
        display = display.rename(columns={
            "número de procedimiento": "Procedimiento", "tipo procedimiento": "Tipo",
            "monto_total_crc": "Monto", "fecha_adj": "Fecha", "proveedores": "Proveedor",
            "fuente relación": "Origen del vínculo de proveedor",
        })
        display["Institución"] = institution
        first = ["Procedimiento", "Razón de la relación", "Institución"]
        display = display[first + [column for column in display if column not in first]]
        st.markdown(f"**Resultados disponibles: {len(result.rows):,} procedimientos.**")
        render_dataframe(display, use_container_width=True, hide_index=True)
        st.caption(f"Vista previa: {len(display)} de {len(result.rows):,}. Cada fila indica la coincidencia.")
        if provider:
            st.caption(
                "cedulas_prov procede de adjudicatarios; cuando falta esa relación, puede proceder "
                "de contratos con identificadores verificables. Compartir proveedor no certifica "
                "una adjudicación adicional."
            )
            st.caption("El historial de adjudicaciones está en Investigar proveedores → Ver adjudicaciones.")
        st.download_button(
            "Descargar todos los procedimientos de este grupo",
            result.rows.assign(Institución=institution).to_csv(index=False).encode("utf-8-sig"),
            f"procedimientos_relacionados_{criterion}.csv", "text/csv",
            key=f"related_{criterion}_download",
        )
    if result.availability != DataAvailability.AVAILABLE:
        st.caption(HELP[result.availability])
        if result.state != RelatedState.ERROR:
            log_status(result.availability, source="enriched", field=criterion,
                       identifiers={"procedure": number}, error_type=result.state.value, logger=logger)
