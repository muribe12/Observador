"""
Export & Reporting System for SICOP Dashboard

Enables CSV/PDF export, saved filter views, and audit report generation.
"""

import pandas as pd
import json
from datetime import datetime
from pathlib import Path
import io
import logging
import os
import tempfile
from display_values import display_text, format_number, normalize_number


logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════
# EXPORT FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════


def export_dataframe_to_csv(df: pd.DataFrame, filename: str = None) -> bytes:
    """
    Convert dataframe to CSV bytes for download.
    
    Args:
        df: Pandas dataframe to export
        filename: Optional filename (for reference only)
    
    Returns:
        CSV data as bytes
    """
    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False, encoding='utf-8-sig')
    return csv_buffer.getvalue().encode('utf-8-sig')


def create_audit_report_data(
    institution: str,
    filtered_data: pd.DataFrame,
    kpis: dict,
    anomalies: pd.DataFrame = None,
    concentration: float = None,
) -> pd.DataFrame:
    """
    Create audit report dataframe combining KPIs, anomalies, and concentration.
    
    Args:
        institution: Institution name/code
        filtered_data: Filtered procurement data
        kpis: Dict of KPI values
        anomalies: Anomaly dataframe (optional)
        concentration: Provider concentration % (optional)
    
    Returns:
        Audit report dataframe
    """
    
    report_data = {
        "Institución": institution,
        "Fecha de Reporte": datetime.now().strftime("%d de %B de %Y, %H:%M"),
        "Total Procedimientos": len(filtered_data),
        "Gasto Total": kpis.get("total_monto"),
        "Procedimientos Completos": kpis.get("n_completo"),
        "Procedimientos en Proceso": kpis.get("n_in_process"),
        "Procedimientos Anómalos": len(anomalies) if anomalies is not None else None,
        "Concentración Top 10": format_number(concentration, ".1f", suffix="%"),
    }
    
    return pd.DataFrame([report_data])


def format_currency_for_export(amount: float, currency: str = "CRC") -> str:
    """Format currency for export (human readable)."""
    if currency == "CRC":
        return format_number(amount, prefix="₡")
    return display_text(amount)


# ═══════════════════════════════════════════════════════════════════════════
# SAVED VIEWS (FILTER PERSISTENCE)
# ═══════════════════════════════════════════════════════════════════════════

SAVED_VIEWS_FILE = Path(__file__).parent / "saved_views.json"


def load_saved_views() -> dict:
    """Load all saved filter views from file."""
    if SAVED_VIEWS_FILE.exists():
        try:
            with open(SAVED_VIEWS_FILE, "r", encoding="utf-8") as f:
                views = json.load(f)
            if not isinstance(views, dict) or any(
                not isinstance(view, dict) or not isinstance(view.get("filters"), dict)
                for view in views.values()
            ):
                raise ValueError("Invalid saved view schema")
        except (OSError, ValueError) as exc:
            logger.error("Saved views unavailable (%s)", type(exc).__name__)
            raise ValueError("No fue posible leer las vistas guardadas. Contacta al equipo de datos.") from exc
        return views
    return {}


def _write_saved_views(views: dict) -> None:
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=SAVED_VIEWS_FILE.parent,
            prefix=".saved_views-", suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(views, handle, indent=2, ensure_ascii=False)
        os.replace(temporary, SAVED_VIEWS_FILE)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def save_view(view_name: str, filters: dict, description: str = "", *, overwrite: bool = False) -> bool:
    """
    Save current filter state as a named view.
    
    Args:
        view_name: Name for this filter view
        filters: Shared institution, years, categories, procedure_types and include_unknown
        description: Optional explanation shown when loading the view
        overwrite: Explicit confirmation required to replace an existing name
    
    Returns:
        True if successful, False otherwise
    """
    try:
        views = load_saved_views()
        if not view_name.strip() or (view_name in views and not overwrite):
            logger.warning("Saved view requires a name and explicit overwrite confirmation")
            return False
        views[view_name] = {
            "filters": filters,
            "created": datetime.now().isoformat(),
            "description": description,
        }
        _write_saved_views(views)
        return True
    except (OSError, ValueError, TypeError) as exc:
        logger.error("Saved view write failed (%s)", type(exc).__name__)
        return False


def delete_view(view_name: str) -> bool:
    """Delete a saved view."""
    try:
        views = load_saved_views()
        if view_name in views:
            del views[view_name]
            _write_saved_views(views)
            return True
        logger.warning("Saved view to delete was not found")
    except (OSError, ValueError, TypeError) as exc:
        logger.error("Saved view deletion failed (%s)", type(exc).__name__)
    return False


def get_view(view_name: str) -> dict:
    """Retrieve saved filters for a view."""
    views = load_saved_views()
    return views.get(view_name, {})


# ═══════════════════════════════════════════════════════════════════════════
# PDF REPORT GENERATION (Using text-based approach for simplicity)
# ═══════════════════════════════════════════════════════════════════════════

def generate_audit_report_text(
    institution: str,
    filtered_data: pd.DataFrame,
    kpis: dict,
    anomalies: pd.DataFrame | None = None,
    concentration: float | None = None,
    top_procedures: pd.DataFrame | None = None,
    reporting_context: dict[str, str] | None = None,
) -> str:
    """
    Generate audit report as formatted text (can be converted to PDF).
    
    Args:
        institution: Institution name
        filtered_data: Filtered procurement data
        kpis: KPI dictionary
        anomalies: Anomalies dataframe
        concentration: Provider concentration %
        top_procedures: Top procedures dataframe
    
    Returns:
        Formatted report text
    """
    
    anomaly_count = normalize_number(kpis.get("anomaly_count"))
    anomaly_pct = normalize_number(kpis.get("anomaly_pct"))
    concentration = normalize_number(concentration)
    if "anomaly_count" not in kpis and anomalies is not None:
        anomaly_count = len(anomalies)
        anomaly_pct = len(anomalies) / len(filtered_data) * 100 if len(filtered_data) else None
    anomaly_text = (
        f"{anomaly_count:,.0f} ({anomaly_pct:.1f}%)"
        if anomaly_count is not None and anomaly_pct is not None
        else "No evaluado o no disponible"
    )
    if top_procedures is not None and not top_procedures.empty:
        required = {"Número Procedimiento", "Monto", "Proveedor"}
        if not required.issubset(top_procedures.columns):
            raise ValueError("Top procedures require Número Procedimiento, Monto and Proveedor")

    report_lines = [
        "═" * 80,
        "OBSERVATORIO DE TRANSPARENCIA, ÉTICA PÚBLICA Y FISCALIZACIÓN DEMOCRÁTICA DEL GASTO PÚBLICO",
        "REPORTE DE ANÁLISIS DESCRIPTIVO",
        "═" * 80,
        "",
        f"INSTITUCIÓN: {display_text(institution)}",
        f"FECHA DE REPORTE: {datetime.now().strftime('%d de %B de %Y, %H:%M')}",
        *(f"{label}: {display_text(value)}" for label, value in (reporting_context or {}).items()),
        "",
        "─" * 80,
        "1. RESUMEN EJECUTIVO",
        "─" * 80,
        f"Total de Procedimientos: {format_number(kpis.get('n_total'))}",
        f"  • Cerrados: {format_number(kpis.get('n_closed', kpis.get('n_completo')))}",
        f"  • Abiertos: {format_number(kpis.get('n_open', kpis.get('n_in_process')))}",
        f"Gasto Total Adjudicado: {format_number(kpis.get('total_monto'), prefix='₡')}",
        f"Procedimientos Anómalos: {anomaly_text}",
        f"Concentración (Top 10 Proveedores): {concentration:.1f}%" if concentration is not None else "Concentración: N/A",
        "",
        "─" * 80,
        "2. INDICADORES DE RIESGO",
        "─" * 80,
        f"  🔴 Anomalías Detectadas: {anomaly_text}",
        f"  🟡 Concentración Alta (>60%): {'SÍ' if concentration > 60 else 'NO'}" if concentration is not None else "  🟡 Concentración Alta: N/A",
        f"  📋 Procedimientos Abiertos: {format_number(kpis.get('n_open', kpis.get('n_in_process')))} procedimientos",
        "",
        "─" * 80,
        "3. PROCEDIMIENTOS TOP 10 POR MONTO",
        "─" * 80,
    ]
    
    if top_procedures is not None and len(top_procedures) > 0:
        for position, (_, row) in enumerate(top_procedures.head(10).iterrows(), 1):
            amount = format_number(row["Monto"], prefix="₡")
            provider = display_text(row["Proveedor"])
            report_lines.append(
                f"  {position}. {display_text(row['Número Procedimiento'])} - {amount} - {provider}"
            )
    else:
        report_lines.append("  (Sin procedimientos para mostrar)")
    
    report_lines.extend([
        "",
        "─" * 80,
        "4. NOTAS Y OBSERVACIONES",
        "─" * 80,
        "  • Este reporte contiene análisis descriptivo de datos públicos de SICOP.",
        "  • Anomalías estadísticas (≥2σ) requieren investigación de contexto.",
        "  • Concentración alta puede reflejar especialización técnica legítima.",
        "  • Ciclos acelerados deben validarse contra LGCP y publicidad.",
        "  • Para conclusiones legales, consulta con autoridades competentes (CGR, OIJ, SINALEVI).",
        "",
        "─" * 80,
        "5. REFERENCIAS LEGALES",
        "─" * 80,
        "  • Ley General de Contratación Pública (LGCP 8764)",
        "  • SICOP - Portal de Datos Abiertos (www.sicop.go.cr)",
        "  • Contraloría General de la República (www.cgr.go.cr)",
        "",
        "═" * 80,
        f"Reporte generado automáticamente por Observatorio de Transparencia, Ética Pública y Fiscalización Democrática del Gasto Público",
        "═" * 80,
    ])
    
    return "\n".join(report_lines)


def get_report_filename(institution: str) -> str:
    """Generate a standardized report filename."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"Reporte_SICOP_{institution}_{timestamp}.txt"


# ═══════════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS FOR STREAMLIT INTEGRATION
# ═══════════════════════════════════════════════════════════════════════════

def get_export_options() -> list:
    """Return available export format options."""
    return [
        ("📊 CSV - Para análisis en Excel", "csv"),
        ("📄 Reporte de Texto - Para lectura rápida", "txt"),
        ("📋 Resumen - KPIs y recomendaciones", "summary"),
    ]


def format_kpi_for_export(kpi_value, kpi_type: str = "number") -> str:
    """Format KPI value for export."""
    if kpi_type == "currency":
        return f"₡{kpi_value:,.0f}"
    elif kpi_type == "percent":
        return f"{kpi_value:.1f}%"
    elif kpi_type == "number":
        return f"{kpi_value:,}"
    return str(kpi_value)
