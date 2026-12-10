"""
Timeline Analysis & SLA Metrics for SICOP Dashboard

Calculates procurement cycle times, defines SLAs per procedure type,
and detects bottlenecks in the procurement workflow.

Stages: Pliego Publicado → Adjudicación → Contrato → Orden de Pedido
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# ═══════════════════════════════════════════════════════════════════════════
# SLA DEFINITIONS BY PROCEDURE TYPE (Costa Rican LGCP norms + best practices)
# ═══════════════════════════════════════════════════════════════════════════

SLA_DEFINITIONS = {
    "Contratación Directa": {
        "min_days": 3,
        "typical_days": 7,
        "max_days": 14,
        "description": "Adquisición de menor cuantía con trámite urgente",
    },
    "Licitación Reducida": {
        "min_days": 14,
        "typical_days": 21,
        "max_days": 30,
        "description": "Procedimiento simplificado para montos menores",
    },
    "Licitación Menor": {
        "min_days": 21,
        "typical_days": 35,
        "max_days": 45,
        "description": "Procedimiento ordinario para montos intermedios",
    },
    "Licitación Mayor": {
        "min_days": 30,
        "typical_days": 60,
        "max_days": 90,
        "description": "Procedimiento ordinario para montos mayores",
    },
    "Licitación Pública Nacional": {
        "min_days": 30,
        "typical_days": 45,
        "max_days": 90,
        "description": "Procedimiento abierto (norma anterior)",
    },
    "Licitación Abreviada": {
        "min_days": 14,
        "typical_days": 25,
        "max_days": 40,
        "description": "Procedimiento especial (norma anterior)",
    },
}

# ═══════════════════════════════════════════════════════════════════════════
# STAGE-SPECIFIC SLA (days from one stage to next)
# ═══════════════════════════════════════════════════════════════════════════

STAGE_SLA_DAYS = {
    "Pliego → Adjudicación": {
        "typical": 20,
        "max": 40,
        "description": "Tiempo de evaluación y adjudicación",
    },
    "Adjudicación → Contrato": {
        "typical": 15,
        "max": 30,
        "description": "Tiempo de formalización del contrato",
    },
    "Contrato → Orden de Pedido": {
        "typical": 10,
        "max": 20,
        "description": "Tiempo de generación de orden de pedido",
    },
}

# ═══════════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════


def parse_date(date_str):
    """Parse date string, handling various formats."""
    if pd.isna(date_str) or date_str == "":
        return None
    
    if isinstance(date_str, pd.Timestamp):
        return date_str
    
    if isinstance(date_str, str):
        # Try ISO format first
        try:
            return pd.to_datetime(date_str, format="%Y-%m-%d %H:%M:%S")
        except:
            pass
        try:
            return pd.to_datetime(date_str, format="%Y-%m-%d")
        except:
            pass
        try:
            return pd.to_datetime(date_str)
        except:
            return None
    
    return None


def _parse_dates(values: pd.Series) -> pd.Series:
    codes, unique = pd.factorize(values, sort=False)
    parsed = [parse_date(value) for value in unique]
    return pd.Series(
        [parsed[code] if code >= 0 else None for code in codes],
        index=values.index, name=values.name,
    )


def calculate_cycle_times(adj_df, cont_df, ord_df, det_df, proc_type_col="tipo procedimiento"):
    """
    Calculate cycle times for procedures across all stages.
    
    Returns dataframe with:
    - Days from Pliego → Adjudicación
    - Days from Adjudicación → Contrato
    - Purchase-order stage unavailable: its date is not in the source
    - Total observed days (Pliego → Notificación de Contrato)
    
    Args:
        adj_df: Adjudicaciones dataframe (must have 'número de procedimiento', 'fecha adj firme')
        cont_df: Contratos dataframe (must have 'nro procedimiento', 'fecha notificación')
        ord_df: Ordenes_pedido dataframe (must have 'número procedimiento')
        det_df: Detalle_pliego dataframe (must have 'número procedimiento', 'fecha publicación', proc_type_col)
    
    Returns:
        Dataframe with cycle time calculations and SLA status
    """
    
    # Start with detalle (source of truth for pliego publication)
    cycles = det_df[["número procedimiento", "fecha publicación", proc_type_col]].copy()
    cycles = cycles.rename(columns={"número procedimiento": "nro_proc", "fecha publicación": "fecha_pliego"})
    cycles["fecha_pliego"] = _parse_dates(cycles["fecha_pliego"])
    
    # Merge adjudicación date
    adj_clean = adj_df[["número de procedimiento", "fecha adj firme"]].copy()
    adj_clean = adj_clean.rename(columns={
        "número de procedimiento": "nro_proc",
        "fecha adj firme": "fecha_adjudicacion"
    })
    adj_clean["fecha_adjudicacion"] = _parse_dates(adj_clean["fecha_adjudicacion"])
    
    cycles = cycles.merge(adj_clean, on="nro_proc", how="left")
    
    # Merge contrato date
    cont_clean = cont_df[["nro procedimiento", "fecha notificación"]].copy()
    cont_clean = cont_clean.rename(columns={
        "nro procedimiento": "nro_proc",
        "fecha notificación": "fecha_contrato"
    })
    cont_clean["fecha_contrato"] = _parse_dates(cont_clean["fecha_contrato"])
    
    cycles = cycles.merge(cont_clean, on="nro_proc", how="left")
    
    # Merge orden de pedido date (use earliest PO date per procedure)
    ord_clean = ord_df[["número procedimiento", "no orden pedido"]].copy()
    ord_clean = ord_clean.rename(columns={"número procedimiento": "nro_proc"})
    ord_clean = ord_clean.drop_duplicates(subset=["nro_proc"], keep="first")
    
    # For now, use a placeholder (dates not in ordenes_pedido; would come from operational data)
    cycles["fecha_orden_pedido"] = None
    
    # Calculate days between stages
    cycles["dias_pliego_adj"] = (cycles["fecha_adjudicacion"] - cycles["fecha_pliego"]).dt.days
    cycles["dias_adj_contrato"] = (cycles["fecha_contrato"] - cycles["fecha_adjudicacion"]).dt.days
    cycles["dias_contrato_orden"] = None  # Would need orden_pedido date
    
    cycles["dias_total"] = (cycles["fecha_contrato"] - cycles["fecha_pliego"]).dt.days
    
    # Filter for procedures with valid dates (complete procedures)
    cycles_complete = cycles[
        (cycles["fecha_pliego"].notna()) & 
        (cycles["fecha_adjudicacion"].notna()) & 
        (cycles["fecha_contrato"].notna())
    ].copy()
    
    return cycles_complete


def calculate_sla_status(cycles_df, proc_type_col="tipo procedimiento"):
    """
    Evaluate SLA compliance for each procedure.
    
    Returns dataframe with SLA_STATUS (✅ On-time, ⚠️ At-risk, ❌ Delayed)
    """
    
    cycles_df = cycles_df.copy()
    
    def get_sla_status(dias, proc_type):
        """Determine SLA compliance status."""
        if pd.isna(dias) or pd.isna(proc_type):
            return "Unknown"
        
        proc_type_lower = str(proc_type).lower()
        sla_max = None
        
        for key, sla in SLA_DEFINITIONS.items():
            if key.lower() in proc_type_lower:
                sla_max = sla["max_days"]
                break
        
        if sla_max is None:
            sla_max = 60  # Default fallback
        
        if dias <= sla_max * 0.8:
            return "✅ On-time"
        elif dias <= sla_max:
            return "⚠️ At-risk"
        else:
            return "❌ Delayed"
    
    cycles_df["sla_status"] = cycles_df.apply(
        lambda row: get_sla_status(row["dias_total"], row.get(proc_type_col)),
        axis=1
    )
    
    return cycles_df


def get_cycle_time_statistics(cycles_df, group_by_col="tipo procedimiento"):
    """
    Calculate statistics (median, Q1, Q3, outliers) grouped by procedure type.
    
    Returns dataframe suitable for Plotly box plot.
    """
    
    stats_data = []
    
    for proc_type in cycles_df[group_by_col].unique():
        if pd.isna(proc_type):
            continue
        
        subset = cycles_df[cycles_df[group_by_col] == proc_type]["dias_total"].dropna()
        
        if len(subset) > 0:
            stats_data.append({
                "Tipo de Procedimiento": proc_type,
                "Días": subset.tolist(),
                "Median": subset.median(),
                "Count": len(subset),
                "Q1": subset.quantile(0.25),
                "Q3": subset.quantile(0.75),
                "Min": subset.min(),
                "Max": subset.max(),
                "Mean": subset.mean(),
                "Std": subset.std(),
            })
    
    return pd.DataFrame(stats_data)


def get_bottleneck_analysis(cycles_df, proc_type_col="tipo procedimiento"):
    """
    Identify which stage takes the longest (bottleneck) for each procedure type.
    
    Returns dict with bottleneck stages and analysis.
    """
    
    bottlenecks = {}
    
    for proc_type in cycles_df[proc_type_col].unique():
        if pd.isna(proc_type):
            continue
        
        subset = cycles_df[cycles_df[proc_type_col] == proc_type].copy()
        
        # Calculate average days per stage
        stage_1_avg = subset["dias_pliego_adj"].mean()  # Pliego → Adj
        stage_2_avg = subset["dias_adj_contrato"].mean()  # Adj → Contrato
        
        total_avg = subset["dias_total"].mean()
        
        if pd.notna(stage_1_avg) and pd.notna(stage_2_avg):
            stage_1_pct = (stage_1_avg / total_avg * 100) if total_avg > 0 else 0
            stage_2_pct = (stage_2_avg / total_avg * 100) if total_avg > 0 else 0
            
            bottleneck_stage = "Pliego → Adjudicación" if stage_1_pct > stage_2_pct else "Adjudicación → Contrato"
            
            bottlenecks[proc_type] = {
                "bottleneck_stage": bottleneck_stage,
                "stage_1_days": stage_1_avg,
                "stage_1_pct": stage_1_pct,
                "stage_2_days": stage_2_avg,
                "stage_2_pct": stage_2_pct,
                "total_days": total_avg,
                "count": len(subset),
            }
    
    return bottlenecks


def get_delayed_procedures(cycles_df, proc_type_col="tipo procedimiento"):
    """
    Identify procedures that are delayed (>SLA max days) and still in process.
    
    Returns dataframe of delayed procedures with age and risk level.
    """
    
    delayed = cycles_df[cycles_df["sla_status"] == "❌ Delayed"].copy()
    
    # Add age in days (from today to contrato date)
    delayed["edad_dias"] = (datetime.now() - delayed["fecha_contrato"]).dt.days
    
    # Add risk level
    def risk_level(dias_total):
        if dias_total > 120:
            return "🔴 Crítico"
        elif dias_total > 90:
            return "🔴 Alto"
        elif dias_total > 60:
            return "🟡 Moderado"
        else:
            return "🟡 Moderado"
    
    delayed["riesgo"] = delayed["dias_total"].apply(risk_level)
    
    # Sort by age (oldest first)
    delayed = delayed.sort_values("edad_dias", ascending=False)
    
    return delayed[[
        "nro_proc",
        proc_type_col,
        "dias_total",
        "edad_dias",
        "riesgo",
        "sla_status"
    ]]


def get_control_chart_data(cycles_df, proc_type_col="tipo procedimiento"):
    """
    Prepare time-series data for control charts (trend over time).
    
    Groups by month and calculates mean, std, control limits.
    
    Returns dataframe with:
    - Year-Month
    - Mean cycle time
    - Control limits (±2σ)
    - Count of procedures
    """
    
    # Extract year-month from fecha_pliego
    cycles_df = cycles_df.copy()
    cycles_df["year_month"] = pd.to_datetime(cycles_df["fecha_pliego"]).dt.to_period("M")
    
    # Group by month and calculate stats
    monthly_stats = cycles_df.groupby("year_month").agg({
        "dias_total": ["mean", "std", "count"],
    }).reset_index()
    
    monthly_stats.columns = ["year_month", "mean_dias", "std_dias", "count"]
    
    # Calculate control limits (±2σ from overall mean)
    overall_mean = cycles_df["dias_total"].mean()
    overall_std = cycles_df["dias_total"].std()
    
    monthly_stats["ucl"] = overall_mean + (2 * overall_std)  # Upper control limit
    monthly_stats["lcl"] = overall_mean - (2 * overall_std)  # Lower control limit
    monthly_stats["center_line"] = overall_mean
    
    # Convert period to string for plotting
    monthly_stats["year_month_str"] = monthly_stats["year_month"].astype(str)
    
    return monthly_stats


def get_backlog_procedures(cycles_df, det_df):
    """
    Identify procedures stuck at each stage (not yet completed to next stage).
    
    Returns dataframe of in-process procedures with stage and age.
    """
    
    # Procedures with adjudicación but no contrato (stuck in adjudicación→contrato)
    stuck_adj_contrato = cycles_df[
        (cycles_df["fecha_adjudicacion"].notna()) & 
        (cycles_df["fecha_contrato"].isna())
    ].copy()
    
    stuck_adj_contrato["etapa"] = "Adjudicación → Contrato"
    stuck_adj_contrato["fecha_evento"] = stuck_adj_contrato["fecha_adjudicacion"]
    stuck_adj_contrato["dias_estancado"] = (
        datetime.now() - stuck_adj_contrato["fecha_evento"]
    ).dt.days
    
    # Procedures with no adjudicación yet (stuck in pliego→adjudicación)
    stuck_pliego_adj = cycles_df[
        (cycles_df["fecha_pliego"].notna()) & 
        (cycles_df["fecha_adjudicacion"].isna())
    ].copy()
    
    stuck_pliego_adj["etapa"] = "Pliego → Adjudicación"
    stuck_pliego_adj["fecha_evento"] = stuck_pliego_adj["fecha_pliego"]
    stuck_pliego_adj["dias_estancado"] = (
        datetime.now() - stuck_pliego_adj["fecha_evento"]
    ).dt.days
    
    # Combine
    backlog = pd.concat([
        stuck_pliego_adj[["nro_proc", "etapa", "dias_estancado", "tipo procedimiento"]],
        stuck_adj_contrato[["nro_proc", "etapa", "dias_estancado", "tipo procedimiento"]],
    ], ignore_index=True)
    
    # Add risk level
    def stage_risk(dias, etapa):
        if etapa == "Pliego → Adjudicación":
            if dias > 60:
                return "🔴 Crítico"
            elif dias > 40:
                return "🔴 Alto"
            elif dias > 20:
                return "🟡 Moderado"
            else:
                return "🟢 Normal"
        else:  # Adjudicación → Contrato
            if dias > 45:
                return "🔴 Crítico"
            elif dias > 30:
                return "🔴 Alto"
            elif dias > 15:
                return "🟡 Moderado"
            else:
                return "🟢 Normal"
    
    backlog["riesgo"] = backlog.apply(
        lambda row: stage_risk(row["dias_estancado"], row["etapa"]),
        axis=1
    )
    
    # Sort by days stuck (oldest first)
    backlog = backlog.sort_values("dias_estancado", ascending=False)
    
    return backlog
