"""
Transaction Drill-Through System for SICOP Dashboard

Enables detailed procedure investigation by clicking summary rows.
Provides transaction-level detail with timeline, documents, and related procedures.
"""

import pandas as pd
import logging
from dataclasses import dataclass
from enum import StrEnum
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from display_values import display_text, format_date, format_number, normalize_number, normalize_scalar
from supplier_relationships import key as relationship_key, supplier_key


logger = logging.getLogger(__name__)


def _related_records(
    frame: pd.DataFrame | None, proc_number: str, source: str,
) -> tuple[list[dict], str]:
    if frame is None:
        return [], "No disponible"
    key = next(
        (name for name in ("número procedimiento", "nro procedimiento",
                          "número de procedimiento") if name in frame.columns),
        None,
    )
    if key is None:
        logger.error("Procedure lookup: incompatible %s schema", source)
        return [], "Esquema no compatible; contacta al equipo de datos"
    records = frame.loc[frame[key].map(relationship_key).eq(relationship_key(proc_number))].drop_duplicates().to_dict("records")
    return records, "Disponible" if records else "Sin coincidencias"

# ═══════════════════════════════════════════════════════════════════════════
# PROCEDURE DETAIL EXTRACTION
# ═══════════════════════════════════════════════════════════════════════════


def extract_procedure_details(
    proc_number: str,
    adj_df: pd.DataFrame,
    cont_df: pd.DataFrame | None = None,
    ord_df: pd.DataFrame | None = None,
    det_df: pd.DataFrame | None = None,
) -> Dict:
    """
    Extract complete transaction chain for a single procedure.
    
    Args:
        proc_number: Número de procedimiento to look up
        adj_df: Adjudicaciones dataframe
        cont_df: Contratos dataframe (optional)
        ord_df: Ordenes de Pedido dataframe (optional)
        det_df: Detalle Pliego dataframe (optional)
    
    Returns:
        Dict with procedure details, timeline, and related records
    """
    
    result = {
        "found": False,
        "adjudicacion": None,
        "contratos": [],
        "ordenes_pedido": [],
        "detalle_pliego": [],
        "timeline": [],
        "status": "No encontrado",
        "sources": {},
    }
    
    # Get adjudicación
    if "número de procedimiento" not in adj_df.columns:
        raise ValueError("Adjudication procedure key unavailable")
    adj = adj_df[adj_df["número de procedimiento"] == proc_number]
    if len(adj) == 0:
        return result
    
    result["found"] = True
    adj_row = adj.iloc[0].to_dict()
    result["adjudicacion"] = adj_row
    
    # Get contratos
    result["contratos"], result["sources"]["Contratos"] = _related_records(
        cont_df, proc_number, "contratos"
    )
    
    # Get órdenes de pedido
    result["ordenes_pedido"], result["sources"]["Órdenes de pedido"] = _related_records(
        ord_df, proc_number, "ordenes_pedido"
    )
    
    # Get detalle pliego
    result["detalle_pliego"], result["sources"]["Pliegos"] = _related_records(
        det_df, proc_number, "detalle_pliego"
    )
    
    # Build timeline
    result["timeline"] = _build_procedure_timeline(
        adj_row, result["contratos"], result["ordenes_pedido"]
    )
    
    # Determine status
    result["status"] = _determine_procedure_status(
        adj_row, result["contratos"], result["ordenes_pedido"]
    )
    if any(
        result["sources"][name] not in ("Disponible", "Sin coincidencias")
        for name in ("Contratos", "Órdenes de pedido")
    ):
        result["status"] = "Estado no determinado: datos relacionados no disponibles"
    
    return result


def _build_procedure_timeline(
    adj_row: Dict, contratos: List[Dict], ordenes: List[Dict]
) -> List[Dict]:
    """Build chronological timeline of procedure events."""
    
    timeline = []
    
    # Pliego publication
    if "fecha_publicación" in adj_row or "fecha_pliego" in adj_row:
        fecha = adj_row.get("fecha_publicación") or adj_row.get("fecha_pliego")
        if pd.notna(fecha):
            timeline.append({
                "fecha": fecha,
                "evento": "📋 Pliego Publicado",
                "etapa": "Preparación",
                "detalles": "Publicación oficial de los términos de referencia",
            })
    
    # Adjudicación
    if "fecha_adj" in adj_row:
        fecha = adj_row.get("fecha_adj")
        if pd.notna(fecha):
            proveedor = adj_row.get("proveedores", "No especificado")
            timeline.append({
                "fecha": fecha,
                "evento": "✅ Adjudicación Realizada",
                "etapa": "Adjudicación",
                "detalles": f"Adjudicado a: {proveedor}",
                "monto": adj_row.get("monto_total_crc", 0),
            })
    
    # Contratos
    for cont in contratos:
        if "fecha_registro" in cont:
            fecha = cont.get("fecha_registro")
            if pd.notna(fecha):
                timeline.append({
                    "fecha": fecha,
                    "evento": "📝 Contrato Registrado",
                    "etapa": "Contratación",
                    "detalles": f"Contrato #{cont.get('código contrato', 'N/A')}",
                })
    
    # Órdenes de Pedido
    for orden in ordenes:
        if "fecha_notificación" in orden:
            fecha = orden.get("fecha_notificación")
            if pd.notna(fecha):
                timeline.append({
                    "fecha": fecha,
                    "evento": "📦 Orden de Pedido",
                    "etapa": "Ejecución",
                    "detalles": f"Orden #{orden.get('número orden', 'N/A')}",
                })
    
    # Sort chronologically
    timeline = sorted(timeline, key=lambda x: str(x.get("fecha", "")))
    
    return timeline


def _determine_procedure_status(
    adj_row: Dict, contratos: List[Dict], ordenes: List[Dict]
) -> str:
    """Determine current procedure status/stage."""
    
    has_adjudicacion = pd.notna(adj_row.get("fecha_adj"))
    has_contrato = len(contratos) > 0
    has_orden = len(ordenes) > 0
    
    if has_orden:
        return "✅ Completo"
    elif has_contrato and not has_orden:
        return "⚠️ Contrato sin Orden"
    elif has_adjudicacion and not has_contrato:
        return "⚠️ Adjudicado sin Contrato"
    else:
        return "⏳ En Proceso"


# ═══════════════════════════════════════════════════════════════════════════
# SUMMARY GENERATION
# ═══════════════════════════════════════════════════════════════════════════


def generate_procedure_summary(details: Dict) -> str:
    """Generate human-readable summary of procedure."""
    
    if not details["found"]:
        return "❌ Procedimiento no encontrado"
    
    adj = details["adjudicacion"]
    
    summary_parts = [
        f"**Número de Procedimiento:** {display_text(adj.get('número de procedimiento'))}",
        f"**Estado:** {details['status']}",
        f"**Tipo:** {display_text(adj.get('tipo procedimiento'))}",
        f"**Proveedor:** {display_text(adj.get('proveedores'))}",
        f"**Monto:** {format_number(adj.get('monto_total_crc'), prefix='₡')}",
        f"**Categoría:** {display_text(adj.get('categoría'))}",
    ]
    
    return "\n".join(summary_parts)


def get_risk_flags(details: Dict) -> List[Tuple[str, str]]:
    """Identify risk flags for procedure."""
    
    flags = []
    
    if not details["found"]:
        return flags
    
    adj = details["adjudicacion"]
    timeline = details["timeline"]
    
    # Check for delays
    if len(timeline) >= 2:
        first_date = timeline[0].get("fecha")
        last_date = timeline[-1].get("fecha")
        
        if pd.notna(first_date) and pd.notna(last_date):
            try:
                if isinstance(first_date, str):
                    first_date = pd.to_datetime(first_date)
                if isinstance(last_date, str):
                    last_date = pd.to_datetime(last_date)
                
                days_elapsed = (last_date - first_date).days
                
                if days_elapsed > 180:
                    flags.append(("⏳ Duración Prolongada", f"{days_elapsed} días"))
            except:
                pass
    
    # Check for desert procedures
    if adj.get("desierto", "").upper() == "S":
        flags.append(("🏜️ Procedimiento Desierto", "Sin participantes"))
    
    # Check for concentration
    if details.get("contratos") and len(details["contratos"]) > 0:
        flags.append(("📋 Contratos Registrados", f"{len(details['contratos'])} contrato(s)"))
    
    return flags


# ═══════════════════════════════════════════════════════════════════════════
# RELATED PROCEDURES
# ═══════════════════════════════════════════════════════════════════════════


class RelatedState(StrEnum):
    AVAILABLE = "available"
    EMPTY = "empty"
    UNIDENTIFIED = "unidentified"
    INSUFFICIENT = "insufficient"
    ERROR = "error"


@dataclass(frozen=True)
class RelatedResult:
    rows: pd.DataFrame
    state: RelatedState
    explanation: str

    @property
    def availability(self):
        from data_availability import DataAvailability

        return {
            RelatedState.AVAILABLE: DataAvailability.AVAILABLE,
            RelatedState.EMPTY: DataAvailability.AVAILABLE,
            RelatedState.UNIDENTIFIED: DataAvailability.RELATIONSHIP_NOT_RESOLVED,
            RelatedState.INSUFFICIENT: DataAvailability.UNKNOWN,
            RelatedState.ERROR: DataAvailability.QUERY_ERROR,
        }[self.state]


def related_procedure_result(
    proc_number: str, adj_df: pd.DataFrame, relation_type: str = "provider",
    allowed_procedures: set[str] | None = None,
) -> RelatedResult:
    """Relate the caller's institutional award universe, never supplier names or alerts."""
    if relation_type not in {"provider", "category"}:
        logger.error("Unsupported related procedure criterion: %s", relation_type)
        raise ValueError("Unsupported related procedure criterion")
    empty = adj_df.iloc[:0].copy()
    if adj_df.attrs.get("retrieval_error"):
        logger.error("Related procedure source recovery failed")
        return RelatedResult(empty, RelatedState.ERROR, "No fue posible recuperar el conjunto de procedimientos.")
    proc_column = "número de procedimiento"
    if proc_column not in adj_df:
        logger.error("Related procedures: procedure key missing")
        return RelatedResult(empty, RelatedState.ERROR, "No fue posible consultar los identificadores de procedimiento.")
    normalized = adj_df[proc_column].map(relationship_key)
    reference = relationship_key(proc_number)
    ref_proc = adj_df[normalized.eq(reference)] if reference is not None else empty
    if ref_proc.empty:
        return RelatedResult(empty, RelatedState.INSUFFICIENT,
                             "El expediente no está incluido en el histórico de adjudicaciones consultado. "
                             "No es posible establecer este criterio de relación.")

    def identifiers(value) -> set[str]:
        cleaned = normalize_scalar(value)
        return set() if cleaned is None else {
            identifier for part in str(cleaned).split("|")
            if (identifier := supplier_key(part)) is not None
        }

    if relation_type == "provider":
        if "cedulas_prov" not in adj_df:
            logger.warning("Related procedures: supplier identification field missing")
            return RelatedResult(empty, RelatedState.INSUFFICIENT,
                                 "No está disponible el campo de identificación jurídica del proveedor (cedulas_prov).")
        ref_ids = set().union(*(identifiers(value) for value in ref_proc["cedulas_prov"]))
        if not ref_ids:
            has_name = "proveedores" in ref_proc and any(
                normalize_scalar(value) is not None for value in ref_proc["proveedores"]
            )
            return RelatedResult(
                empty, RelatedState.INSUFFICIENT if has_name else RelatedState.UNIDENTIFIED,
                "Hay información del proveedor, pero no una identificación jurídica recuperable. "
                "No se relacionan procedimientos solamente por nombre." if has_name else
                "No fue posible identificar al proveedor por una identificación jurídica válida. "
                "Esto no significa que tenga cero procedimientos relacionados.",
            )
        shared = adj_df["cedulas_prov"].map(lambda value: identifiers(value) & ref_ids)
        mask = shared.map(bool)
        explanation = (
            "Estos resultados se relacionan porque comparten al menos una identificación jurídica "
            f"recuperable del expediente: {', '.join(sorted(ref_ids))}. "
            "Campos: cedulas_prov y número de procedimiento. No se compara el nombre."
        )
    else:
        if "categoría" not in adj_df:
            logger.warning("Related procedures: category field missing")
            return RelatedResult(empty, RelatedState.INSUFFICIENT, "No está disponible el campo categoría.")
        values = [normalize_scalar(raw) for raw in ref_proc["categoría"]]
        if any(value is not None and not isinstance(value, str) for value in values):
            logger.warning("Related procedures: invalid reference category type")
            return RelatedResult(empty, RelatedState.INSUFFICIENT, "La categoría del expediente no es interpretable.")
        categories = {value for value in values if isinstance(value, str)}
        if len(categories) != 1:
            if len(categories) > 1:
                logger.warning("Related procedures: conflicting reference categories")
            return RelatedResult(empty, RelatedState.INSUFFICIENT,
                                 "La categoría del expediente no está disponible o no es única; "
                                 "no se selecciona una clasificación arbitrariamente.")
        category = next(iter(categories))
        mask = adj_df["categoría"].map(normalize_scalar).eq(category)
        explanation = (
            f"Estos resultados se relacionan porque comparten la categoría «{category}». "
            "Es una clasificación automática de la plataforma, no una señal de irregularidad. "
            "Campos: categoría y número de procedimiento."
        )

    mask &= normalized.notna() & normalized.ne(reference)
    if allowed_procedures is not None:
        allowed = {key for value in allowed_procedures if (key := relationship_key(value)) is not None}
        mask &= normalized.isin(allowed)
    related = adj_df[mask].copy()
    if related.empty:
        return RelatedResult(related, RelatedState.EMPTY, explanation)
    if relation_type == "provider":
        matches: dict[str, set[str]] = {}
        for key, ids in zip(normalized[mask], shared[mask]):
            matches.setdefault(key, set()).update(ids)
        related["Identificación jurídica compartida"] = [
            ", ".join(sorted(matches[key])) for key in normalized[mask]
        ]
        related["Razón de la relación"] = related["Identificación jurídica compartida"].map(
            lambda ids: f"Misma identificación jurídica: {ids}"
        )
    else:
        related["Razón de la relación"] = f"Misma categoría: {category} (clasificación automática)"
    # Duplicate source lines may contribute different shared IDs to the same procedure.
    related = related.loc[~normalized[mask].duplicated()].copy()
    return RelatedResult(related, RelatedState.AVAILABLE, explanation)


def find_related_procedures(
    proc_number: str, adj_df: pd.DataFrame, relation_type: str = "provider",
) -> pd.DataFrame:
    """Compatibility API; new views use the explicit result state."""
    result = related_procedure_result(proc_number, adj_df, relation_type)
    if result.state == RelatedState.ERROR:
        raise ValueError(result.explanation)
    result.rows.attrs["relation_state"] = result.state.value
    result.rows.attrs["relation_explanation"] = result.explanation
    return result.rows


# ═══════════════════════════════════════════════════════════════════════════
# FORMATTING HELPERS
# ═══════════════════════════════════════════════════════════════════════════


def format_timeline_display(timeline: List[Dict]) -> str:
    """Format timeline as markdown timeline visualization."""
    
    if not timeline:
        return "*(Sin eventos registrados)*"
    
    lines = []
    for i, event in enumerate(timeline):
        fecha = event.get("fecha", "")
        evento = event.get("evento", "Evento")
        detalles = event.get("detalles", "")
        monto = event.get("monto")
        
        fecha_str = format_date(fecha, "%d/%m/%Y")
        
        # Build line
        connector = "├─" if i < len(timeline) - 1 else "└─"
        line = f"{connector} **{fecha_str}**: {display_text(evento)}\n   └─ {display_text(detalles)}"
        
        if normalize_number(monto) is not None:
            line += f" ({format_number(monto, prefix='₡')})"
        
        lines.append(line)
    
    return "\n".join(lines)


def get_procedure_color(status: str) -> str:
    """Get visual color/emoji for procedure status."""
    
    if "Completo" in status:
        return "🟢"
    elif "Contrato sin" in status or "Adjudicado sin" in status:
        return "🟡"
    elif "Desierto" in status:
        return "🔴"
    else:
        return "⚪"
