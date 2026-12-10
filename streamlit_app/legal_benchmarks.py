"""
Legal Benchmarks & Regulatory Context for SICOP Dashboard

This module provides Costa Rican Ley General de Contratación Pública (LGCP) 
thresholds, peer benchmarking context, and legal risk indicators.

Reference: LGCP 8764 (latest amendments through 2023)
"""

import pandas as pd
from datetime import datetime

# ═══════════════════════════════════════════════════════════════════════════
# LGCP 8764 PROCEDURE THRESHOLDS (2026)
# Source: Hacienda Costa Rica, adjusted for inflation
# ═══════════════════════════════════════════════════════════════════════════

LGCP_THRESHOLDS_2026 = {
    "Contratación Directa": {
        "description": "Adquisición de menor cuantía, servicios de profesionales únicos, o situaciones específicas autorizadas",
        "amount_range": "Hasta ₡9,000,000",
        "articles": ["LGCP 8764: Art. 74-80"],
        "min_amount": 0,
        "max_amount": 9_000_000,
        "procedimiento_type": "Excepción",
        "timeline_days": {"min": 3, "typical": 7, "max": 14},
        "legal_justification_required": True,
    },
    "Licitación Reducida": {
        "description": "Procedimiento ordinario para contrataciones de menor cuantía",
        "amount_range": "₡9,000,001 a ₡35,000,000",
        "articles": ["LGCP 8764: Art. 49-60"],
        "min_amount": 9_000_001,
        "max_amount": 35_000_000,
        "procedimiento_type": "Ordinario",
        "timeline_days": {"min": 14, "typical": 21, "max": 30},
        "legal_justification_required": False,
    },
    "Licitación Menor": {
        "description": "Procedimiento ordinario para contrataciones de cuantía intermedia",
        "amount_range": "₡35,000,001 a ₡100,000,000",
        "articles": ["LGCP 8764: Art. 49-60"],
        "min_amount": 35_000_001,
        "max_amount": 100_000_000,
        "procedimiento_type": "Ordinario",
        "timeline_days": {"min": 21, "typical": 30, "max": 45},
        "legal_justification_required": False,
    },
    "Licitación Mayor": {
        "description": "Procedimiento ordinario para contrataciones de mayor cuantía",
        "amount_range": "₡100,000,001 en adelante",
        "articles": ["LGCP 8764: Art. 49-60"],
        "min_amount": 100_000_001,
        "max_amount": float('inf'),
        "procedimiento_type": "Ordinario",
        "timeline_days": {"min": 30, "typical": 45, "max": 90},
        "legal_justification_required": False,
    },
    "Licitación Abreviada": {
        "description": "Procedimiento especial con trámite simplificado (norma anterior, aún en transición)",
        "amount_range": "Variable según año/ley anterior",
        "articles": ["LGCP anterior: Ley 7107"],
        "min_amount": 0,
        "max_amount": float('inf'),
        "procedimiento_type": "Especial",
        "timeline_days": {"min": 14, "typical": 21, "max": 30},
        "legal_justification_required": False,
    },
    "Licitación Pública Nacional": {
        "description": "Procedimiento abierto (norma anterior)",
        "amount_range": "Variable según año/ley anterior",
        "articles": ["LGCP anterior: Ley 7107"],
        "min_amount": 0,
        "max_amount": float('inf'),
        "procedimiento_type": "Ordinario",
        "timeline_days": {"min": 30, "typical": 45, "max": 90},
        "legal_justification_required": False,
    },
}

# ═══════════════════════════════════════════════════════════════════════════
# PEER BENCHMARKING CONTEXT (Costa Rican Municipalities)
# Estimated based on CGR audit patterns and SICOP historical data
# ═══════════════════════════════════════════════════════════════════════════

PEER_BENCHMARKS = {
    "concentration_top10_percent": {
        "low_risk": {"max": 40, "description": "Saludable - Mercado competitivo, proveedores diversos"},
        "medium_risk": {"min": 40, "max": 60, "description": "Moderado - Cierta especialización, investigar contexto"},
        "high_risk": {"min": 60, "max": 100, "description": "Alto - Alto nivel de dependencia, análisis detallado recomendado"},
    },
    "anomaly_rate_percent": {
        "low_risk": {"max": 3, "description": "Normal - Variación estadística esperada"},
        "medium_risk": {"min": 3, "max": 8, "description": "Moderado - Algunos procedimientos inusuales, investigar"},
        "high_risk": {"min": 8, "max": 100, "description": "Alto - Múltiples anomalías, análisis detallado recomendado"},
    },
    "average_cycle_days": {
        "directa": {"median": 10, "q1": 5, "q3": 15},
        "abreviada": {"median": 25, "q1": 18, "q3": 35},
        "menor": {"median": 35, "q1": 28, "q3": 50},
        "mayor": {"median": 60, "q1": 45, "q3": 90},
    },
}

# ═══════════════════════════════════════════════════════════════════════════
# LEGAL RISK INDICATORS
# Red flags per LGCP compliance and audit history
# ═══════════════════════════════════════════════════════════════════════════

LEGAL_RISK_INDICATORS = [
    {
        "indicator": "Excepción sin justificación visible",
        "risk_level": "🔴 Alto",
        "description": "Procedimiento por excepción (Directa, Urgencia, Exclusividad) sin justificación documentada",
        "lgcp_reference": "Art. 74-80, 90",
        "action": "Revisar resolución de excepción en SICOP; solicitar justificación al área de contratación",
    },
    {
        "indicator": "Ciclo acelerado (vs. tipo de procedimiento)",
        "risk_level": "🟡 Moderado",
        "description": "Procedimiento completado en <25% del tiempo típico para su tipo",
        "lgcp_reference": "Art. 49-60 (plazos ordinarios)",
        "action": "Investigar si se cumplieron requisitos de publicidad y competencia; revisar resoluciones",
    },
    {
        "indicator": "Concentración extrema (>70% en top 3 proveedores)",
        "risk_level": "🟡 Moderado",
        "description": "Mercado altamente concentrado; potencial falta de competencia",
        "lgcp_reference": "Principio de Competencia (Art. 2)",
        "action": "Analizar si refleja especialización técnica legítima o falta de convocatoria amplia",
    },
    {
        "indicator": "Ciclo retrasado (>2x del máximo típico)",
        "risk_level": "🟡 Moderado",
        "description": "Procedimiento estancado o muy lento; posible ineficiencia administrativa",
        "lgcp_reference": "Principio de Celeridad (Art. 2)",
        "action": "Identificar cuál etapa está retrasada; escalación a dirección de contratación",
    },
    {
        "indicator": "Alternancia frecuente entre Directa y Abreviada",
        "risk_level": "🟡 Moderado",
        "description": "Patrón de usar excepciones para evitar licitaciones ordinarias",
        "lgcp_reference": "Art. 49, 74-80",
        "action": "Revisar justificación de excepciones; evaluar si procede usar licitación ordinaria",
    },
    {
        "indicator": "Procedimiento desierto (sin oferentes)",
        "risk_level": "🟢 Bajo (administrativo)",
        "description": "Falta de competencia en mercado; no necesariamente incumplimiento",
        "lgcp_reference": "Art. 49-60",
        "action": "Analizar especificaciones; considerar simplificar requisitos o relanzar con condiciones ajustadas",
    },
]

# ═══════════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════


def get_procedure_threshold(amount_colones: float) -> dict:
    """
    Returns applicable LGCP procedure type and threshold info for given amount.
    
    Args:
        amount_colones: Procurement amount in Costa Rican colones
    
    Returns:
        dict with procedure type, thresholds, timeline info
    """
    for proc_type, info in LGCP_THRESHOLDS_2026.items():
        if info["min_amount"] <= amount_colones <= info["max_amount"]:
            return {
                "procedimiento": proc_type,
                "amount_range": info["amount_range"],
                "timeline_days": info["timeline_days"],
                "legal_justification_required": info["legal_justification_required"],
            }
    return {"procedimiento": "Unknown", "amount_range": "Out of range"}


def get_concentration_risk_level(concentration_pct: float) -> dict:
    """Returns risk level for provider concentration."""
    benchmarks = PEER_BENCHMARKS["concentration_top10_percent"]
    if concentration_pct <= benchmarks["low_risk"]["max"]:
        return {
            "level": "🟢 Bajo",
            "description": benchmarks["low_risk"]["description"],
            "color": "green",
        }
    elif concentration_pct <= benchmarks["medium_risk"]["max"]:
        return {
            "level": "🟡 Moderado",
            "description": benchmarks["medium_risk"]["description"],
            "color": "yellow",
        }
    else:
        return {
            "level": "🔴 Alto",
            "description": benchmarks["high_risk"]["description"],
            "color": "red",
        }


def get_anomaly_rate_risk_level(anomaly_pct: float) -> dict:
    """Returns risk level for anomaly rate."""
    benchmarks = PEER_BENCHMARKS["anomaly_rate_percent"]
    if anomaly_pct <= benchmarks["low_risk"]["max"]:
        return {
            "level": "🟢 Bajo",
            "description": benchmarks["low_risk"]["description"],
            "color": "green",
        }
    elif anomaly_pct <= benchmarks["medium_risk"]["max"]:
        return {
            "level": "🟡 Moderado",
            "description": benchmarks["medium_risk"]["description"],
            "color": "yellow",
        }
    else:
        return {
            "level": "🔴 Alto",
            "description": benchmarks["high_risk"]["description"],
            "color": "red",
        }


def get_lgcp_thresholds_dataframe() -> pd.DataFrame:
    """Returns dataframe of LGCP procedure thresholds for display."""
    data = []
    for proc_type, info in LGCP_THRESHOLDS_2026.items():
        data.append({
            "Procedimiento": proc_type,
            "Rango de Montos": info["amount_range"],
            "Tipo": info["procedimiento_type"],
            "Plazo Típico": f"{info['timeline_days']['typical']} días",
            "Plazo Máximo": f"{info['timeline_days']['max']} días",
            "Justificación Legal": "✅ Requerida" if info["legal_justification_required"] else "❌ No requerida",
        })
    return pd.DataFrame(data)


def get_legal_risk_indicators_dataframe() -> pd.DataFrame:
    """Returns dataframe of legal risk indicators for display."""
    data = []
    for indicator_info in LEGAL_RISK_INDICATORS:
        data.append({
            "Indicador": indicator_info["indicator"],
            "Riesgo": indicator_info["risk_level"],
            "Descripción": indicator_info["description"],
            "Referencia Legal": indicator_info["lgcp_reference"],
            "Acción Recomendada": indicator_info["action"],
        })
    return pd.DataFrame(data)


def build_peer_comparison_data(current_concentration: float = None, 
                                current_anomaly_rate: float = None) -> dict:
    """
    Builds peer comparison context for current institution.
    
    Args:
        current_concentration: Current institution's top 10 concentration %
        current_anomaly_rate: Current institution's anomaly rate %
    
    Returns:
        dict with percentile comparisons and interpretations
    """
    # Estimated Costa Rican municipality benchmark distribution
    # (Based on historical SICOP patterns)
    estimated_peer_distribution = {
        "concentration": [28, 35, 42, 48, 55, 62, 68, 75, 82],  # percentiles
        "anomaly_rate": [1.2, 2.1, 3.4, 4.8, 6.2, 7.5, 9.1, 11.3, 15.8],
    }
    
    result = {}
    
    if current_concentration is not None:
        percentile = sum(
            1 for x in estimated_peer_distribution["concentration"] 
            if x <= current_concentration
        ) * (100 / len(estimated_peer_distribution["concentration"]))
        
        result["concentration"] = {
            "value": current_concentration,
            "percentile": percentile,
            "interpretation": (
                f"Esta institución está en percentil {percentile:.0f} de concentración "
                f"entre municipios costarricenses. "
                f"{'Mejor que promedio (diversificación)' if percentile < 50 else 'Peor que promedio (concentración)'}"
            ),
        }
    
    if current_anomaly_rate is not None:
        percentile = sum(
            1 for x in estimated_peer_distribution["anomaly_rate"] 
            if x <= current_anomaly_rate
        ) * (100 / len(estimated_peer_distribution["anomaly_rate"]))
        
        result["anomaly_rate"] = {
            "value": current_anomaly_rate,
            "percentile": percentile,
            "interpretation": (
                f"Esta institución está en percentil {percentile:.0f} de tasa de anomalías. "
                f"{'Mejor que promedio (menos anomalías)' if percentile < 50 else 'Peor que promedio (más anomalías)'}"
            ),
        }
    
    return result
