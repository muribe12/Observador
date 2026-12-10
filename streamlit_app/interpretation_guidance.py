"""
Interpretation Guidance System for SICOP Dashboard

Provides educational guidance, searchable glossary, tips rotation,
and decision trees for dashboard interpretation and escalation.
"""

import random
import pandas as pd

# ═══════════════════════════════════════════════════════════════════════════
# INTERPRETATION GUIDANCE SECTIONS
# ═══════════════════════════════════════════════════════════════════════════

INTERPRETATION_GUIDES = {
    "¿Qué tipo de información hay aquí?": {
        "content": """
**Lo que SÍ puedes encontrar aquí:**
- ✅ Análisis descriptivo de datos de SICOP (procedimientos, montos, proveedores)
- ✅ Tendencias temporales y patrones estadísticos
- ✅ Comparativas con estándares legales y pares municipales
- ✅ Indicadores de riesgo basados en datos

**Lo que NO encontrarás aquí:**
- ❌ Conclusiones legales sobre incumplimientos
- ❌ Determinaciones de fraude o corrupción
- ❌ Resultados de auditorías formales
- ❌ Investigaciones del Ministerio Público

**Analogía útil:**
Este dashboard es como un **X-ray médico**. Muestra patrones visuales que permiten
hacer preguntas inteligentes, pero el diagnóstico final lo hace el especialista
(auditor, investigador, abogado).
        """,
    },
    "¿Cómo interpretar cada sección?": {
        "sections": {
            "Resumen Ejecutivo": {
                "icon": "📌",
                "guidance": """
**KPIs clave:**
- **Total Gasto:** Suma de montos en procedimientos completos
- **Completos:** Procedimientos con todas las etapas (pliego → orden de pedido)
- **En Proceso:** Procedimientos sin completar (sin adjudicar, sin contrato, sin PO)

**Semáforo:**
- 🟢 **Verde:** Concentración/anomalías/backlog dentro de rangos saludables
- 🟡 **Amarillo:** Requiere monitoreo; revisar contexto
- 🔴 **Rojo:** Fuera de rangos normales; investigar causa raíz
                """,
            },
            "Anomalías": {
                "icon": "🚨",
                "guidance": """
**¿Qué significa "estadísticamente inusual"?**
Procedimientos con monto o plazo ≥2 desviaciones estándar de la media.
Es decir, outliers estadísticos.

**Interpretación CORRECTA:**
✅ "Uyy, este procedimiento es inusual. Necesito revisar por qué."
✅ "¿Hay contexto legítimo? (especialización técnica, mercado único, urgencia)"

**Interpretación INCORRECTA:**
❌ "Es una anomalía = es fraude"
❌ "Es inusual = debe ser cancelado"

**Acción recomendada:**
1. Revisar descripción y categoría
2. Buscar justificación (resolución, memo, especificaciones)
3. Contactar al área de contratación para contexto
4. Solo si hay indicios reales, escalar a CGR
                """,
            },
            "Concentración": {
                "icon": "🔎",
                "guidance": """
**¿Qué significa "concentración de proveedores"?**
Porcentaje del gasto total controlado por los top 10 proveedores.

**Razones LEGÍTIMAS para concentración alta:**
✅ Especialización técnica (e.g., proveedor único certificado para servicios especiales)
✅ Economía de escala (relación comercial estratégica probada)
✅ Mercado reducido (pocos proveedores califican en el país)
✅ Continuidad de servicio (servicios complementarios del mismo proveedor)

**Razones que REQUIEREN INVESTIGACIÓN:**
⚠️ Patrón sistemático (siempre el mismo proveedor)
⚠️ Ciclos acelerados combinados con concentración
⚠️ Cambio repentino de patrones normales

**Acción recomendada:**
1. Analizar contexto de especialización
2. Revisar diversidad en categorías de compra
3. Si sostenible y documentado = aceptable
4. Si sin justificación = escalar
                """,
            },
            "Ciclos Acelerados": {
                "icon": "⚡",
                "guidance": """
**¿Qué es un ciclo acelerado?**
Procedimiento completado en <50% del tiempo típico para su tipo.

**Razones LEGÍTIMAS para ciclos rápidos:**
✅ Procedimiento simple (especificaciones claras, mercado competitivo)
✅ Urgencia justificada (emergencia documentada, excepción legal)
✅ Especialización (criterios de evaluación simples, sin competencia)
✅ Eficiencia operativa (equipo entrenado, procesos ágiles)

**Razones que REQUIEREN INVESTIGACIÓN:**
⚠️ Falta de publicidad (sin tiempo razonable para oferentes)
⚠️ Requisitos excesivamente restrictivos (diseñados para un solo oferente)
⚠️ Saltarse etapas (especificaciones, evaluación, recursos)

**Acción recomendada:**
1. Revisar resolución de excepción (si aplica)
2. Verificar plazos de publicidad contra LGCP
3. Revisar criterios de evaluación
4. Si cumple LGCP = aceptable; si no = escalar
                """,
            },
            "Duración de Procesos": {
                "icon": "⏱️",
                "guidance": """
**¿Qué son los ciclos de tiempo?**
Días desde publicación del pliego hasta orden de pedido (emisión).

**Componentes:**
- Pliego → Adjudicación: Tiempo de evaluación
- Adjudicación → Contrato: Tiempo de formalización
- Contrato → PO: Tiempo de emisión

**SLA (Service Level Agreement) por tipo:**
- Directa: 7-14 días (menor cuantía)
- Reducida: 14-30 días (simplificado)
- Menor: 21-45 días (ordinario bajo)
- Mayor: 30-90 días (ordinario alto)

**¿Cuándo es un retraso problemático?**
- >2x del máximo típico = ineficiencia administrativa
- Específicamente en etapa X = identifica cuello de botella
- Backlog acumulando = capacidad insuficiente
                """,
            },
        },
    },
    "¿Cuándo escalar a autoridades?": {
        "content": """
**INVESTIGACIÓN RECOMENDADA (🔴 Escalación inmediata):**

1. **Múltiples indicadores simultáneamente:**
   - Ciclos acelerados + concentración extrema + sin justificación documentada
   - Patrón recurrente con mismo proveedor + procedimientos inusuales

2. **Evidencia de falta de competencia:**
   - Exclusión sistemática de competidores (requisitos imposibles)
   - Especificaciones diseñadas para único oferente (sin causa técnica)

3. **Documentación faltante:**
   - Resolución de excepción inexistente/inespecífica
   - Falta justificación para ciclos acelerados
   - Modificaciones de contrato sin autorización

**REVISAR INTERNAMENTE (🟡 Monitoreo)**

1. **Indicadores moderados aislados:**
   - Ciclo lento en una etapa específica
   - Concentración moderada con justificación plausible
   - Anomalía estadística explícita

2. **Ineficiencia administrativa:**
   - Ciclos lentos sin causa técnica → optimizar procesos
   - Backlog en evaluación → aumentar recursos
   - Cuellos de botella identificados → automatizar

**ACEPTABLE SIN ACCIÓN (🟢 Monitoreo rutinario)**

1. **Variación estadística normal:**
   - <3% de procedimientos con anomalías
   - Concentración <40%
   - Ciclos dentro de SLA típico

2. **Contexto legítimo documentado:**
   - Especialización técnica probada
   - Emergencia documentada
   - Economía de escala justificada

---

**CONTACTOS PARA ESCALACIÓN:**

📧 **CGR (Contraloría General de la República)**
   - Denuncias de auditoría: denuncias@cgr.go.cr
   - Portal: www.cgr.go.cr
   - Teléfono: +506 2587-2000

📧 **SINALEVI (Servicio de Información Jurídica)**
   - Consultas legales: www.sinalevi.go.cr
   - Teléfono: +506 2240-0500

📧 **OIJ (Organismo de Investigación Judicial)**
   - Denuncia Online: denuncia.online@oij.go.cr
   - Portal: www.poder-judicial.go.cr
   - Teléfono: 2531-7500

📧 **FISCALÍA (Ministerio Público)**
   - Denuncias de delitos: www.poder-judicial.go.cr
        """,
    },
}

# ═══════════════════════════════════════════════════════════════════════════
# TIPS ROTATION SYSTEM
# ═══════════════════════════════════════════════════════════════════════════

TIPS_POOL = [
    {
        "title": "💡 Concentración ≠ Corrupción",
        "content": "Concentración alta de proveedores puede reflejar especialización técnica legítima. Siempre analiza contexto antes de sacar conclusiones.",
    },
    {
        "title": "💡 Ciclos Rápidos ≠ Ilegalidad",
        "content": "Procedimientos completados rápidamente pueden ser eficientes. Verifica que se cumplieron plazos de publicidad y competencia.",
    },
    {
        "title": "💡 Anomalías Estadísticas",
        "content": "Una anomalía estadística (±2σ) es simplemente un outlier. Investiga el contexto; puede haber razones válidas para procedimientos inusuales.",
    },
    {
        "title": "💡 Datos ≠ Conclusiones Legales",
        "content": "Este dashboard muestra datos y patrones. Las conclusiones legales sobre incumplimientos requieren investigación formal.",
    },
    {
        "title": "💡 Benchmark Municipal",
        "content": "Tus indicadores se comparan con promedios municipales. Si estás en percentil 60, eso NO significa incumplimiento; es contexto.",
    },
    {
        "title": "💡 Escala Internamente Primero",
        "content": "Antes de escalar a CGR u OIJ, revisa internamente. ¿Hay documentación? ¿Justificación técnica? Clarifica el contexto.",
    },
    {
        "title": "💡 Cuello de Botella Operativo",
        "content": "Si ciclos están retrasados, identifica la etapa: ¿evaluación, formalización o PO? Luego optimiza ese proceso específico.",
    },
    {
        "title": "💡 Proveedores: Oferentes vs. Contratistas",
        "content": "'Oferente' = participó en licitación (ganador o no). 'Proveedor' = ganó y tiene contrato. No confundas los términos.",
    },
    {
        "title": "💡 Etapas: En Proceso ≠ En Peligro",
        "content": "Procedimiento 'en proceso' simplemente significa no está completo. No implica problema. Monitorea ciclos para detectar retrasos.",
    },
    {
        "title": "💡 Datos Dinámicos",
        "content": "Los datos se actualizan periódicamente desde SICOP. La última fecha de actualización está en la parte superior. No son datos en tiempo real.",
    },
]

# ═══════════════════════════════════════════════════════════════════════════
# GLOSSARY WITH LINKS
# ═══════════════════════════════════════════════════════════════════════════

GLOSSARY_EXTENDED = [
    {
        "term": "Adjudicación",
        "definition": "Decisión formal de otorgar el contrato a un oferente específico. Acto administrativo con efecto vinculante según LGCP.",
        "section": "Marco Legal y Contexto",
        "icon": "📜",
    },
    {
        "term": "Anomalía Estadística",
        "definition": "Procedimiento con monto o plazo ≥2 desviaciones estándar de la media. Estadístico, no jurídico. Requiere investigación de contexto.",
        "section": "Duración de Procesos",
        "icon": "🚨",
    },
    {
        "term": "Ciclo de Contratación",
        "definition": "Período desde publicación del pliego hasta orden de pedido. Etapas: Publicación → Adjudicación → Contrato → PO.",
        "section": "Duración de Procesos",
        "icon": "⏱️",
    },
    {
        "term": "Concentración de Proveedores",
        "definition": "Porcentaje del gasto total controlado por top 10 proveedores. Puede reflejar especialización legítima o falta de competencia.",
        "section": "Gasto",
        "icon": "🔎",
    },
    {
        "term": "Contratación Directa",
        "definition": "Procedimiento por excepción para adquisiciones de menor cuantía o situaciones especiales. Requiere justificación legal.",
        "section": "Marco Legal y Contexto",
        "icon": "⚡",
    },
    {
        "term": "Contrato",
        "definition": "Acuerdo formal entre institución y proveedor. Formaliza términos, montos, plazos después de adjudicación.",
        "section": "Adjudicaciones abiertas por etapa",
        "icon": "📋",
    },
    {
        "term": "Etapa (En Proceso)",
        "definition": "Procedimiento que no está completo: sin adjudicar, adjudicado sin contrato, o contrato sin orden de pedido. Requiere seguimiento.",
        "section": "Resumen Ejecutivo",
        "icon": "📊",
    },
    {
        "term": "Licitación Mayor",
        "definition": "Procedimiento ordinario para contrataciones de mayor cuantía (₡100M+). Máximos requisitos de publicidad y evaluación.",
        "section": "Marco Legal y Contexto",
        "icon": "📢",
    },
    {
        "term": "Licitación Menor",
        "definition": "Procedimiento ordinario para cuantía intermedia (₡35M-₡100M). Plazos y requisitos más ágiles que Mayor.",
        "section": "Marco Legal y Contexto",
        "icon": "📢",
    },
    {
        "term": "Licitación Reducida",
        "definition": "Procedimiento ordinario para menor cuantía (₡9M-₡35M). Plazos simplificados, mantiene competencia.",
        "section": "Marco Legal y Contexto",
        "icon": "📢",
    },
    {
        "term": "Oferente",
        "definition": "Entidad que presentó una propuesta en licitación. NO implica relación contractual hasta adjudicación. Puede ser ganador o no.",
        "section": "Gasto",
        "icon": "👥",
    },
    {
        "term": "Orden de Pedido",
        "definition": "Documento que autoriza y documenta entrega de bienes/servicios. Completa el ciclo de contratación.",
        "section": "Adjudicaciones abiertas por etapa",
        "icon": "✅",
    },
    {
        "term": "Procedimiento",
        "definition": "Solicitud formal de compra o contrato emitida por institución pública. Ciclo completo: Publicación → Adjudicación → Contrato → PO.",
        "section": "Resumen Ejecutivo",
        "icon": "📁",
    },
    {
        "term": "Proveedor",
        "definition": "Entidad que ganó la licitación y posee contrato registrado. Entidad que entrega bienes/servicios.",
        "section": "Gasto",
        "icon": "🏢",
    },
    {
        "term": "SLA (Service Level Agreement)",
        "definition": "Plazo máximo legal para completar procedimiento según tipo. Directa (14d), Reducida (30d), Menor (45d), Mayor (90d).",
        "section": "Duración de Procesos",
        "icon": "⏰",
    },
]

# ═══════════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════


def get_random_tip():
    """Return a random tip from the tips pool."""
    return random.choice(TIPS_POOL)


def search_glossary(search_term: str) -> list:
    """
    Search glossary by term or definition.
    
    Args:
        search_term: String to search for
    
    Returns:
        List of matching glossary entries
    """
    search_lower = search_term.lower()
    matches = []
    
    for entry in GLOSSARY_EXTENDED:
        if (search_lower in entry["term"].lower() or 
            search_lower in entry["definition"].lower()):
            matches.append(entry)
    
    return matches


def get_glossary_by_section(section: str) -> list:
    """Get all glossary entries for a specific dashboard section."""
    return [entry for entry in GLOSSARY_EXTENDED if entry["section"] == section]


def get_guidance_text(guide_key: str) -> str:
    """Get the full guidance text for a specific topic."""
    if guide_key in INTERPRETATION_GUIDES:
        guide = INTERPRETATION_GUIDES[guide_key]
        if "content" in guide:
            return guide["content"]
    return None


def get_interpretation_guide(metric: str) -> str:
    """
    Get interpretation guidance for a specific metric/section.
    
    Args:
        metric: Section name (e.g., "Anomalías", "Concentración")
    
    Returns:
        Guidance text for the metric
    """
    try:
        guides = INTERPRETATION_GUIDES.get("¿Cómo interpretar cada sección?", {}).get("sections", {})
        if metric in guides:
            return guides[metric]["guidance"]
    except:
        pass
    
    return None


def get_escalation_criteria() -> str:
    """Get the complete escalation decision tree."""
    return INTERPRETATION_GUIDES.get("¿Cuándo escalar a autoridades?", {}).get("content", "")


def build_glossary_dataframe() -> pd.DataFrame:
    """Build dataframe of glossary for display."""
    return pd.DataFrame([
        {
            "Término": f"{entry['icon']} {entry['term']}",
            "Definición": entry['definition'],
            "Sección": entry['section'],
        }
        for entry in GLOSSARY_EXTENDED
    ])
