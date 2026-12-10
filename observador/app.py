"""
Observador de Gasto Público — Streamlit App
Interactive RAG agent + data explorer + architecture dashboard.

Usage:
    streamlit run observador/app.py
"""

import sys
from pathlib import Path

# Add project root for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
from streamlit_app.display_values import display_text, format_number, render_dataframe, render_plotly_chart
import pandas as pd
from urllib.parse import quote

st.set_page_config(
    page_title="Observador de Gasto Público",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Helpers ───────────────────────────────────────────────────────────────────

SCHEMA = "observador"
NEXUS_BASE_URL = "https://nexuspj.poder-judicial.go.cr/document"
CGR_BASE_URL = "https://cgrfiles.cgr.go.cr/publico/informes"


def _nexus_url(case_number):
    """Build Nexus PJ link from case number."""
    return f"{NEXUS_BASE_URL}/{quote(str(case_number))}" if case_number else None


def _cgr_url(report_number):
    """Build CGR link from report number."""
    return f"{CGR_BASE_URL}/{quote(str(report_number))}" if report_number else None


def _source_url(source_type, ref):
    """Build external URL based on source type and reference."""
    if not ref:
        return None
    if source_type == "case":
        return _nexus_url(ref)
    elif source_type == "audit_finding":
        return _cgr_url(ref)
    return None


@st.cache_resource
def _db_query(query, params=()):
    from observador.src.database import execute_query
    return execute_query(query, params)


def _safe_query(query, params=()):
    try:
        return _db_query(query, params)
    except Exception:
        return []


def _get_stats():
    stats = {}
    for table, label in [("laws", "Leyes"), ("cases", "Casos"),
                          ("audit_findings", "Hallazgos"), ("correlations", "Correlaciones")]:
        rows = _safe_query(f"SELECT COUNT(*) as cnt FROM {SCHEMA}.{table}")
        stats[label] = rows[0]["cnt"] if rows else 0
    return stats


def init_agent():
    from observador.src.agent import ObservadorAgent
    return ObservadorAgent()


# ── Sidebar ───────────────────────────────────────────────────────────────────

def render_sidebar():
    with st.sidebar:
        st.title("🏛️ Observador")
        st.caption("Agente de IA · Gasto Público CR")
        st.divider()

        st.markdown("**Fuentes de datos:**")
        st.markdown("- 📜 SINALEVI (Leyes)")
        st.markdown("- ⚖️ Nexus (Casos Judiciales)")
        st.markdown("- 🔍 Contraloría (Auditorías)")

        st.divider()
        stats = _get_stats()
        col1, col2 = st.columns(2)
        col1.metric("📜 Leyes", stats.get("Leyes", 0))
        col2.metric("⚖️ Casos", stats.get("Casos", 0))
        col1.metric("🔍 Hallazgos", stats.get("Hallazgos", 0))
        col2.metric("🔗 Correlaciones", stats.get("Correlaciones", 0))

        st.divider()
        if st.button("🗑️ Limpiar conversación", use_container_width=True):
            st.session_state.messages = []
            st.session_state.pop("agent", None)
            st.rerun()

        st.caption("v1.0 · RAG + Azure OpenAI + AI Search")


# ── Page: Architecture ────────────────────────────────────────────────────────

def page_architecture():
    st.header("🏗️ Arquitectura del Sistema")

    st.markdown("""
El **Observador de Gasto Público** es un agente de IA que analiza y correlaciona
datos de gasto público de Costa Rica a partir de tres fuentes curadas.
    """)

    # Architecture diagram
    st.subheader("Diagrama de Arquitectura")
    st.markdown("""
```mermaid
graph TB
    subgraph "Fuentes de Datos (Curadas)"
        S1["📜 SINALEVI<br/>Leyes CSV/Excel"]
        S2["⚖️ Nexus<br/>Casos Judiciales CSV/Excel"]
        S3["🔍 Contraloría<br/>Hallazgos de Auditoría CSV/Excel"]
    end

    subgraph "Capa de Ingesta"
        I["ingest.py<br/>Mapeo de columnas + Upsert<br/>Detección de cambios via hash"]
    end

    subgraph "PostgreSQL — esquema observador"
        T1[("laws")]
        T2[("cases")]
        T3[("audit_findings")]
        T4[("correlations")]
    end

    subgraph "Capa Semántica"
        E["embeddings.py<br/>Chunking + Azure OpenAI<br/>text-embedding-3-large"]
        AIS[("Azure AI Search<br/>Híbrido: vector + texto<br/>Analizador español")]
    end

    subgraph "Capa de Inteligencia"
        CE["correlations.py<br/>Reglas + Semántica<br/>4 estrategias"]
        AG["agent.py<br/>RAG + Tool Calling<br/>Azure OpenAI GPT-4o"]
    end

    subgraph "Interfaz"
        ST["app.py<br/>Streamlit"]
    end

    S1 & S2 & S3 --> I --> T1 & T2 & T3
    T1 & T2 & T3 --> E --> AIS
    T1 & T2 & T3 --> CE --> T4
    AIS --> AG
    T1 & T2 & T3 & T4 --> AG
    AG --> ST
```
    """)

    # Components table
    st.subheader("Componentes")

    components = pd.DataFrame([
        {"Módulo": "sql/01_schema.sql", "Función": "7 tablas + 2 vistas (laws, cases, audit_findings, correlations, embedding_registry, ingestion_log, agent_query_log)"},
        {"Módulo": "src/config.py", "Función": "Configuración tipada desde variables de entorno"},
        {"Módulo": "src/database.py", "Función": "Capa de acceso a datos con operaciones upsert y logging"},
        {"Módulo": "src/ingest.py", "Función": "Ingesta de CSV/Excel para las 3 fuentes con mapeo de columnas"},
        {"Módulo": "src/embeddings.py", "Función": "Chunking → Azure OpenAI embeddings → Azure AI Search indexing"},
        {"Módulo": "src/agent.py", "Función": "Agente RAG con 3 herramientas: search_documents, query_structured_data, find_correlations"},
        {"Módulo": "src/correlations.py", "Función": "4 estrategias de correlación (citas legales, coincidencia institucional, similitud semántica)"},
        {"Módulo": "pipeline.py", "Función": "Orquestador CLI: init → ingest → embed → correlate"},
        {"Módulo": "app.py", "Función": "Interfaz Streamlit con chat, explorador de datos y arquitectura"},
    ])
    render_dataframe(components, use_container_width=True, hide_index=True)

    # Design principles
    st.subheader("Principios de Diseño")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("""
**Fuente de verdad (SOT)**
- Datos provienen SOLO de datasets curados internos
- Sin acceso en tiempo real a sistemas externos
- Sin scraping directo de sitios web

**Estrategias de Correlación**
1. **Auditoría → Ley** (citas legales en hallazgos)
2. **Caso → Ley** (leyes citadas en resoluciones)
3. **Auditoría ↔ Caso** (misma institución)
4. **Auditoría ↔ Caso** (similitud semántica)
        """)
    with col2:
        st.markdown("""
**Herramientas del Agente**
1. `search_documents` — Búsqueda híbrida semántica + texto
2. `query_structured_data` — Consultas SQL seguras sobre tablas SOT
3. `find_correlations` — Red de correlaciones entre fuentes

**Seguridad**
- Consultas SQL parametrizadas (anti-inyección)
- Columnas permitidas validadas por whitelist
- Sin ejecución de SQL dinámico arbitrario
        """)

    # Pipeline commands
    st.subheader("Comandos del Pipeline")
    st.code("""
# Crear esquema de base de datos
python -m observador.pipeline init

# Ingestar datos desde archivos CSV/Excel
python -m observador.pipeline ingest --data-dir observador/data

# Construir embeddings e índice de búsqueda (requiere Azure)
python -m observador.pipeline embed

# Ejecutar motor de correlaciones
python -m observador.pipeline correlate

# Pipeline completo
python -m observador.pipeline full
    """, language="bash")


# ── Page: Data Explorer ───────────────────────────────────────────────────────

def page_data_explorer():
    st.header("📊 Explorador de Datos")

    tab_laws, tab_cases, tab_audit, tab_corr = st.tabs([
        "📜 Leyes (SINALEVI)", "⚖️ Casos (Nexus)",
        "🔍 Hallazgos (Contraloría)", "🔗 Correlaciones"
    ])

    with tab_laws:
        rows = _safe_query(f"""
            SELECT law_id, law_number, title, law_type, status,
                   subject_area, publication_date, issuing_body
            FROM {SCHEMA}.laws ORDER BY law_id
        """)
        if rows:
            df = pd.DataFrame(rows)
            render_dataframe(df, use_container_width=True, hide_index=True)

            # Detail expander
            selected = st.selectbox(
                "Ver detalle de ley:", list(range(len(rows))),
                format_func=lambda index: (
                    f"{display_text(rows[index]['law_number'])} - {display_text(rows[index]['title'])}"
                ), key="law_sel",
            )
            if selected is not None:
                idx = selected
                detail = _safe_query(f"SELECT * FROM {SCHEMA}.laws WHERE law_id = %s", (rows[idx]["law_id"],))
                if detail:
                    d = detail[0]
                    col1, col2 = st.columns(2)
                    col1.markdown(f"**Número:** {display_text(d.get('law_number'), field='law_number')}")
                    col1.markdown(f"**Tipo:** {display_text(d.get('law_type'), field='law_type')}")
                    col1.markdown(f"**Estado:** {display_text(d.get('status'), field='status')}")
                    col2.markdown(f"**Órgano emisor:** {display_text(d.get('issuing_body'), field='issuing_body')}")
                    col2.markdown(f"**Fecha publicación:** {display_text(d.get('publication_date'), field='publication_date')}")
                    col2.markdown(f"**Materia:** {display_text(d.get('subject_area'), field='subject_area')}")
                    if d.get("summary"):
                        st.markdown(f"**Resumen:** {display_text(d['summary'])}")
                    if d.get("tags"):
                        st.markdown(f"**Etiquetas:** {', '.join(display_text(tag, field='tags') for tag in d['tags']) if isinstance(d['tags'], list) else display_text(d['tags'], field='tags')}")
        else:
            st.info("No hay leyes cargadas.")

    with tab_cases:
        rows = _safe_query(f"""
            SELECT case_id, case_number, court, jurisdiction, case_type,
                   institution_name, status, filing_date, amount_disputed
            FROM {SCHEMA}.cases ORDER BY case_id
        """)
        if rows:
            df = pd.DataFrame(rows)
            df["🔗 Nexus"] = df["case_number"].apply(_nexus_url)
            render_dataframe(
                df,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "🔗 Nexus": st.column_config.LinkColumn(
                        "🔗 Nexus", display_text="Ver en Nexus"
                    ),
                },
            )

            selected = st.selectbox(
                "Ver detalle de caso:", list(range(len(rows))),
                format_func=lambda index: display_text(rows[index]["case_number"]), key="case_sel",
            )
            if selected is not None:
                idx = selected
                detail = _safe_query(f"SELECT * FROM {SCHEMA}.cases WHERE case_id = %s", (rows[idx]["case_id"],))
                if detail:
                    d = detail[0]
                    col1, col2 = st.columns(2)
                    col1.markdown(f"**Expediente:** {display_text(d.get('case_number'), field='case_number')}")
                    col1.markdown(f"**Tribunal:** {display_text(d.get('court'), field='court')}")
                    col1.markdown(f"**Jurisdicción:** {display_text(d.get('jurisdiction'), field='jurisdiction')}")
                    col1.markdown(f"**Estado:** {display_text(d.get('status'), field='status')}")
                    col2.markdown(f"**Demandante:** {display_text(d.get('plaintiff'), field='plaintiff')}")
                    col2.markdown(f"**Demandado:** {display_text(d.get('defendant'), field='defendant')}")
                    col2.markdown(f"**Monto disputado:** {format_number(d.get('amount_disputed'), prefix='₡')}")
                    col2.markdown(f"**Institución:** {display_text(d.get('institution_name'), field='institution_name')}")
                    if d.get("subject_matter"):
                        st.markdown(f"**Materia:** {display_text(d['subject_matter'])}")
                    if d.get("resolution_summary"):
                        st.markdown(f"**Resolución:** {display_text(d['resolution_summary'])}")
        else:
            st.info("No hay casos cargados.")

    with tab_audit:
        rows = _safe_query(f"""
            SELECT finding_id, report_number, finding_title, audit_type,
                   audit_area, severity, institution_name, report_date,
                   disposition_status, amount_observed
            FROM {SCHEMA}.audit_findings ORDER BY finding_id
        """)
        if rows:
            df = pd.DataFrame(rows)

            # Severity filter
            severities = sorted(set(r["severity"] for r in rows if r.get("severity")))
            sel_sev = st.multiselect("Filtrar por severidad:", severities, default=severities, key="sev_filter")
            filtered = [r for r in rows if r.get("severity") in sel_sev]
            df_audit = pd.DataFrame(filtered)
            df_audit["🔗 CGR"] = df_audit["report_number"].apply(_cgr_url)
            render_dataframe(
                df_audit,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "🔗 CGR": st.column_config.LinkColumn(
                        "🔗 CGR", display_text="Ver en CGR"
                    ),
                },
            )

            # Severity summary
            if filtered:
                sev_counts = {}
                for r in filtered:
                    s = r.get("severity", "desconocida")
                    sev_counts[s] = sev_counts.get(s, 0) + 1
                st.bar_chart(pd.DataFrame({"Severidad": list(sev_counts.keys()), "Cantidad": list(sev_counts.values())}).set_index("Severidad"))

            selected = st.selectbox("Ver detalle:", [
                f"{display_text(r['report_number'])} — {display_text(r['finding_title'])}"
                for r in filtered
            ], key="audit_sel")
            if selected:
                idx = [
                    f"{display_text(r['report_number'])} — {display_text(r['finding_title'])}"
                    for r in filtered
                ].index(selected)
                d = filtered[idx]
                detail = _safe_query(f"SELECT * FROM {SCHEMA}.audit_findings WHERE finding_id = %s", (d["finding_id"],))
                if detail:
                    d = detail[0]
                    col1, col2 = st.columns(2)
                    col1.markdown(f"**Informe:** {display_text(d.get('report_number'), field='report_number')}")
                    col1.markdown(f"**Severidad:** {display_text(d.get('severity'), field='severity')}")
                    col1.markdown(f"**Estado disposición:** {display_text(d.get('disposition_status'), field='disposition_status')}")
                    col2.markdown(f"**Institución:** {display_text(d.get('institution_name'), field='institution_name')}")
                    col2.markdown(f"**Área:** {display_text(d.get('audit_area'), field='audit_area')}")
                    col2.markdown(f"**Monto observado:** {format_number(d.get('amount_observed'), prefix='₡')}")
                    if d.get("finding_description"):
                        st.markdown(f"**Descripción:** {display_text(d['finding_description'])}")
                    if d.get("recommendation"):
                        st.info(f"**Recomendación:** {display_text(d['recommendation'])}")
                    if d.get("laws_cited"):
                        tags = d["laws_cited"] if isinstance(d["laws_cited"], list) else [d["laws_cited"]]
                        st.markdown(f"**Leyes citadas:** {', '.join(display_text(tag, field='laws_cited') for tag in tags)}")
        else:
            st.info("No hay hallazgos cargados.")

    with tab_corr:
        rows = _safe_query(f"""
            SELECT c.correlation_id, c.source_a_type, c.source_a_id, c.source_b_type,
                   c.source_b_id, c.correlation_type, c.confidence_score, c.method, c.evidence,
                   CASE c.source_a_type
                       WHEN 'case' THEN (SELECT case_number FROM {SCHEMA}.cases WHERE case_id = c.source_a_id)
                       WHEN 'audit_finding' THEN (SELECT report_number FROM {SCHEMA}.audit_findings WHERE finding_id = c.source_a_id)
                       WHEN 'law' THEN (SELECT law_number FROM {SCHEMA}.laws WHERE law_id = c.source_a_id)
                   END AS source_a_ref,
                   CASE c.source_b_type
                       WHEN 'case' THEN (SELECT case_number FROM {SCHEMA}.cases WHERE case_id = c.source_b_id)
                       WHEN 'audit_finding' THEN (SELECT report_number FROM {SCHEMA}.audit_findings WHERE finding_id = c.source_b_id)
                       WHEN 'law' THEN (SELECT law_number FROM {SCHEMA}.laws WHERE law_id = c.source_b_id)
                   END AS source_b_ref
            FROM {SCHEMA}.correlations c ORDER BY c.confidence_score DESC
        """)
        if rows:
            # Summary metrics
            types = {}
            for r in rows:
                t = r["correlation_type"]
                types[t] = types.get(t, 0) + 1

            cols = st.columns(len(types))
            for i, (t, cnt) in enumerate(types.items()):
                cols[i].metric(t.replace("_", " ").title(), cnt)

            # Filter by type
            sel_type = st.multiselect("Filtrar por tipo:", list(types.keys()), default=list(types.keys()), key="corr_type")
            filtered = [r for r in rows if r["correlation_type"] in sel_type]
            df_corr = pd.DataFrame(filtered)
            df_corr["🔗 Fuente A"] = df_corr.apply(
                lambda r: _source_url(r["source_a_type"], r.get("source_a_ref")), axis=1
            )
            df_corr["🔗 Fuente B"] = df_corr.apply(
                lambda r: _source_url(r["source_b_type"], r.get("source_b_ref")), axis=1
            )
            render_dataframe(
                df_corr,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "🔗 Fuente A": st.column_config.LinkColumn(
                        "🔗 Fuente A", display_text="Ver detalle"
                    ),
                    "🔗 Fuente B": st.column_config.LinkColumn(
                        "🔗 Fuente B", display_text="Ver detalle"
                    ),
                },
            )

            # Network visualization (text-based)
            st.subheader("Red de Correlaciones")
            network = _safe_query(f"SELECT * FROM {SCHEMA}.v_correlation_network ORDER BY confidence_score DESC")
            if network:
                for n in network:
                    conf = n.get("confidence_score", 0) or 0
                    emoji = "🟢" if conf >= 0.9 else "🟡" if conf >= 0.6 else "🔴"
                    st.markdown(
                        f"{emoji} **{n.get('source_a_type', '')}** `{n.get('source_a_title', '—')[:50]}` "
                        f"↔ **{n.get('source_b_type', '')}** `{n.get('source_b_title', '—')[:50]}` "
                        f"— _{n.get('correlation_type', '')}_ ({conf:.0%})"
                    )
        else:
            st.info("No hay correlaciones calculadas.")


# ── Page: Chat Agent ──────────────────────────────────────────────────────────

def page_chat():
    st.header("💬 Agente de IA")
    st.markdown(
        "Pregunta sobre gasto público, leyes, hallazgos de auditoría o casos judiciales. "
        "El agente busca en las tres fuentes y correlaciona la información."
    )

    # Check if OpenAI is configured
    from observador.src.config import azure_openai_config, openai_config, is_azure_provider
    is_configured = openai_config.is_configured if not is_azure_provider() else bool(azure_openai_config.endpoint)
    if not is_configured:
        st.warning(
            "⚠️ **OpenAI no configurado.** "
            "El chat requiere credenciales en `observador/.env`. "
            "Configura `OPENAI_API_KEY` (o `AZURE_OPENAI_ENDPOINT` + `AZURE_OPENAI_API_KEY` para Azure) para habilitar el agente."
        )
        st.info("Mientras tanto, usa las pestañas **Explorador de Datos** y **Arquitectura** para navegar los datos cargados.")
        return

    # Examples
    if "messages" not in st.session_state:
        st.session_state.messages = []

    if not st.session_state.messages:
        examples = [
            "¿Cuáles son las principales leyes que regulan la contratación administrativa?",
            "Muéstrame los hallazgos de severidad alta para municipalidades",
            "¿Qué casos judiciales están relacionados con contratación pública?",
            "Busca correlaciones entre hallazgos y casos para la misma institución",
            "¿Qué disposiciones de la Contraloría están pendientes?",
            "¿Cuáles leyes son más citadas en los hallazgos?",
        ]
        st.markdown("#### 💡 Ejemplos")
        cols = st.columns(2)
        for i, ex in enumerate(examples):
            if cols[i % 2].button(ex, key=f"ex_{i}", use_container_width=True):
                st.session_state.messages.append({"role": "user", "content": ex})
                st.rerun()

    # Conversation
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_input = st.chat_input("Haz una pregunta sobre gasto público...")

    if user_input:
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner("Analizando fuentes de datos..."):
                try:
                    if "agent" not in st.session_state:
                        st.session_state.agent = init_agent()
                    history = [
                        {"role": m["role"], "content": m["content"]}
                        for m in st.session_state.messages[-10:-1]
                    ]
                    response = st.session_state.agent.chat(user_input, history=history)
                    st.markdown(response)
                    st.session_state.messages.append({"role": "assistant", "content": response})
                except Exception as e:
                    error_msg = f"Error al procesar la consulta: {str(e)}"
                    st.error(error_msg)
                    st.session_state.messages.append({"role": "assistant", "content": f"⚠️ {error_msg}"})


# ── Page: Ingestion Log ──────────────────────────────────────────────────────

def page_ingestion_log():
    st.header("📋 Log de Ingesta")

    rows = _safe_query(f"""
        SELECT log_id, source_system, operation, records_processed,
               records_inserted, records_updated, records_errored,
               started_at, status
        FROM {SCHEMA}.ingestion_log ORDER BY started_at DESC
    """)
    if rows:
        render_dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No hay registros de ingesta.")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    render_sidebar()

    tab_arch, tab_data, tab_explorador, tab_log = st.tabs([
        "🏗️ Arquitectura", "⚖️ Correlaciones Legales de Auditoría",
        "📊 Explorador de Datos", "📋 Log de Ingesta"
    ])

    with tab_arch:
        page_architecture()
    with tab_data:
        page_data_explorer()
    with tab_explorador:
        from observador.explorador_sicop import render as render_explorador
        render_explorador()
    with tab_log:
        page_ingestion_log()


if __name__ == "__main__":
    main()
