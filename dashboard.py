"""
SICOP Procurement Dashboard - Municipalidad de San José
Cédula Jurídica: 3-014-042058
"""
import streamlit as st
from streamlit_app.display_values import normalize_numeric_series, normalize_source_frame, sum_available
from streamlit_app.display_values import (MissingReason, normalize_number, render_dataframe, render_plotly_chart)
import pandas as pd
import psycopg2
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
from dotenv import load_dotenv
import os
from datetime import datetime

load_dotenv()

SCHEMA = "sicop_3014042058"
INST_NAME = "Municipalidad de San José"

# UNSPSC product category mapping (first 8 digits → descriptive name)
# We'll build this dynamically from the data, but provide known mappings
UNSPSC_MAP = {
    "92": "Seguridad y Orden Público",
    "90": "Viajes, Alimentación y Alojamiento",
    "72": "Servicios de Construcción",
    "78": "Servicios de Transporte",
    "80": "Gestión y Negocios",
    "81": "Ingeniería e Investigación",
    "82": "Editorial y Diseño",
    "83": "Servicios Públicos",
    "84": "Servicios Financieros",
    "85": "Servicios de Salud",
    "86": "Educación y Capacitación",
    "43": "Tecnología e Informática",
    "44": "Equipos de Oficina",
    "25": "Vehículos y Transporte",
    "42": "Equipos Médicos",
    "56": "Mobiliario",
    "50": "Alimentos y Bebidas",
    "15": "Combustibles y Lubricantes",
    "47": "Equipos de Limpieza",
    "27": "Herramientas",
    "77": "Servicios Ambientales",
    "76": "Limpieza Industrial",
    "53": "Vestimenta y Textiles",
    "14": "Papel y Materiales de Oficina",
    "30": "Estructuras y Edificios",
    "40": "Distribución y HVAC",
    "26": "Electricidad y Energía",
    "46": "Defensa y Orden Público",
    "31": "Componentes de Manufactura",
    "39": "Iluminación",
    "48": "Equipos de Servicio",
    "55": "Publicaciones",
    "51": "Farmacia y Medicamentos",
    "52": "Electrodomésticos",
    "41": "Equipos de Laboratorio",
    "32": "Componentes Electrónicos",
    "91": "Servicios Personales y Domésticos",
    "93": "Política y Asuntos Cívicos",
    "95": "Terrenos y Mantenimiento de Edificios",
    "70": "Servicios Agrícolas",
    "73": "Producción Industrial",
    "12": "Químicos",
    "11": "Minerales y Textiles",
    "10": "Plantas y Animales",
    "21": "Agricultura y Pesca",
    "22": "Construcción y Mantenimiento",
    "23": "Manufactura Industrial",
    "24": "Manejo de Materiales",
    "49": "Equipos Deportivos y Recreativos",
    "60": "Instrumentos Musicales",
    "94": "Organizaciones",
}

# ─── Page Config ───
st.set_page_config(
    page_title=f"SICOP - {INST_NAME}",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ───
st.markdown("""
<style>
    .stMetric > div {
        background-color: #f0f2f6;
        padding: 12px 16px;
        border-radius: 8px;
    }
    .stMetric label { font-size: 0.85rem !important; }
    .stMetric div[data-testid="stMetricValue"] { font-size: 1.4rem !important; }
    div[data-testid="stDataFrame"] { border: 1px solid #e0e0e0; border-radius: 8px; }
</style>
""", unsafe_allow_html=True)


# ─── Database Connection ───
@st.cache_resource
def get_conn():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", 5432)),
        database=os.getenv("POSTGRES_DB", "sicop_open_data"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD"),
    )


# ─── Load Data ───
@st.cache_data(ttl=600)
def load_ordenes():
    conn = get_conn()
    df = normalize_source_frame(pd.read_sql(
        f"""
        SELECT
            o."IDENTIFICADOR",
            o."NO CONTRATO",
            o."NÚMERO PROCEDIMIENTO" AS nro_procedimiento,
            o."NO ORDEN",
            o."NO ORDEN PEDIDO",
            o."LINEA ORDEN PEDIDO",
            o."CODIGO PRODUCTO",
            o."CANTIDAD CONTRATADA",
            o."PRECIO UNITARIO",
            o."TIPO MONEDA",
            o."DESCUENTO",
            o."IVA",
            o."OTROS IMPUESTOS",
            o."ACARREOS",
            o."MONTO ORDEN PEDIDO",
            o."TIPO CAMBIO CRC",
            c."CÉDULA PROVEEDOR" AS cedula_proveedor,
            COALESCE(p."Nombre Proveedor", c."CÉDULA PROVEEDOR") AS nombre_proveedor,
            c."FECHA NOTIFICACIÓN" AS fecha_notificacion,
            c."NRO SICOP" AS nro_sicop,
            dp."Descripción" AS descripcion_compra
        FROM {SCHEMA}.ordenes_pedido o
        LEFT JOIN {SCHEMA}.contratos c ON o."NO CONTRATO" = c."NRO CONTRATO"
        LEFT JOIN {SCHEMA}.proveedores p ON c."CÉDULA PROVEEDOR" = p."Cédula Proveedor"
        LEFT JOIN (
            SELECT DISTINCT ON ("Número Procedimiento")
                "Número Procedimiento", "Descripción"
            FROM {SCHEMA}.detalle_pliego
        ) dp ON o."NÚMERO PROCEDIMIENTO" = dp."Número Procedimiento"
        """,
        conn,
    ))
    # Numeric conversions
    df["monto"] = normalize_numeric_series(df["MONTO ORDEN PEDIDO"], field='MONTO ORDEN PEDIDO')
    df["tipo_cambio"] = normalize_numeric_series(df["TIPO CAMBIO CRC"], field='TIPO CAMBIO CRC')
    df["precio_unit"] = normalize_numeric_series(df["PRECIO UNITARIO"], field='PRECIO UNITARIO')
    df["cantidad"] = normalize_numeric_series(df["CANTIDAD CONTRATADA"], field='CANTIDAD CONTRATADA')
    df["iva"] = normalize_numeric_series(df["IVA"], field='IVA')

    # Convert everything to CRC
    df["monto_crc"] = np.where(
        df["TIPO MONEDA"] == "USD",
        df["monto"] * df["tipo_cambio"],
        df["monto"],
    )

    # Date
    df["fecha"] = pd.to_datetime(df["fecha_notificacion"], errors="coerce")
    df["year"] = df["fecha"].dt.year
    df["month"] = df["fecha"].dt.to_period("M").astype(str)

    # Product category = procurement description from detalle_pliego
    df["categoria"] = df["descripcion_compra"].fillna("Sin descripción").str.strip()
    # Truncate long descriptions for chart readability
    df["categoria_short"] = df["categoria"].str[:80]

    # Spend buckets: above or below ₡100M
    df["bucket"] = np.where(df["monto_crc"] >= 100_000_000, "> ₡100M", "< ₡100M")

    return df


@st.cache_data(ttl=600)
def load_adjudicaciones():
    conn = get_conn()
    df = normalize_source_frame(pd.read_sql(f'SELECT * FROM {SCHEMA}.adjudicaciones', conn))
    df["fecha_comunicacion"] = pd.to_datetime(df["FECHA COMUNICACIÓN"], errors="coerce")
    df["fecha_firme"] = pd.to_datetime(df["FECHA ADJ FIRME"], errors="coerce")
    df["fecha_max_recursos"] = pd.to_datetime(df["FECHA MAXIMA RECURSOS"], errors="coerce")
    return df


@st.cache_data(ttl=600)
def load_contratos():
    conn = get_conn()
    return normalize_source_frame(pd.read_sql(f'SELECT * FROM {SCHEMA}.contratos', conn))


# ─── Load all data ───
ordenes = load_ordenes()
adj = load_adjudicaciones()
contratos = load_contratos()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SIDEBAR FILTERS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
st.sidebar.title("🔍 Filtros")

# Date range
valid_dates = ordenes.dropna(subset=["fecha"])
if len(valid_dates) > 0:
    min_date = valid_dates["fecha"].min().date()
    max_date = valid_dates["fecha"].max().date()
    date_range = st.sidebar.date_input(
        "Rango de Fechas",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )
else:
    date_range = None

st.sidebar.divider()

# Spend category filter - use top categories by spend for usability
top_cats_by_spend = (
    ordenes.groupby("categoria_short")["monto_crc"]
    .sum(min_count=1)
    .sort_values(ascending=False)
    .head(50)
    .index.tolist()
)
selected_cats = st.sidebar.multiselect(
    "Descripción de Compra",
    top_cats_by_spend,
    default=[],
    help="Descripción del procedimiento de contratación. Dejar vacío para ver todos.",
)

st.sidebar.divider()

# Top proveedores by name
all_provs = sorted(ordenes["nombre_proveedor"].dropna().unique())
selected_provs = st.sidebar.multiselect(
    "Proveedor",
    all_provs,
    default=[],
    help="Dejar vacío para ver todos",
)

st.sidebar.divider()
st.sidebar.caption(f"Fuente: SICOP Datos Abiertos\nÚltima carga: {datetime.now().strftime('%Y-%m-%d')}")

# ─── Apply Filters ───
filtered = ordenes.copy()

if date_range and len(date_range) == 2:
    filtered = filtered[
        (filtered["fecha"].dt.date >= date_range[0])
        & (filtered["fecha"].dt.date <= date_range[1])
    ]

filtered = filtered[filtered["categoria_short"].isin(selected_cats)] if selected_cats else filtered

if selected_provs:
    filtered = filtered[filtered["nombre_proveedor"].isin(selected_provs)]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# HEADER
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
st.title(f"📊 Dashboard de Compras — {INST_NAME}")
st.markdown(
    f"**Cédula Jurídica:** 3-014-042058  ·  "
    f"**Registros filtrados:** {len(filtered):,} órdenes de pedido  ·  "
    f"**Período:** {min_date} → {max_date}"
)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# KPI CARDS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def fmt_money(val):
    val = normalize_number(val, field="monto CRC")
    if val is None:
        return MissingReason.SOURCE.value
    if val >= 1_000_000_000:
        return f"₡{val / 1_000_000_000:,.2f}B"
    elif val >= 1_000_000:
        return f"₡{val / 1_000_000:,.1f}M"
    elif val >= 1_000:
        return f"₡{val / 1_000:,.0f}K"
    return f"₡{val:,.0f}"


k1, k2, k3, k4, k5 = st.columns(5)
total_spend = filtered["monto_crc"].sum(min_count=1)
avg_spend = filtered["monto_crc"].mean() if len(filtered) > 0 else 0
median_spend = filtered["monto_crc"].median() if len(filtered) > 0 else 0
n_contratos = filtered["NO CONTRATO"].nunique()
n_proveedores = filtered["nombre_proveedor"].nunique()

k1.metric("Gasto Total (₡)", fmt_money(total_spend))
k2.metric("Promedio por Orden", fmt_money(avg_spend))
k3.metric("Mediana por Orden", fmt_money(median_spend))
k4.metric("Contratos Únicos", f"{n_contratos:,}")
k5.metric("Proveedores", f"{n_proveedores:,}")

st.divider()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ROW 1: Spend Buckets + Spend by Category
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
c1, c2 = st.columns(2)

with c1:
    st.subheader("Distribución por Monto")
    bucket_order = ["< ₡100M", "> ₡100M"]
    bucket_df = (
        filtered.groupby("bucket")
        .agg(ordenes=("monto_crc", "count"), total_crc=("monto_crc", sum_available))
        .reindex(bucket_order)
        .fillna(0)
        .reset_index()
    )
    bucket_df["total_label"] = bucket_df["total_crc"].apply(fmt_money)
    fig = px.bar(
        bucket_df,
        x="bucket",
        y="ordenes",
        text="ordenes",
        color="bucket",
        color_discrete_map={"< ₡100M": "#2196F3", "> ₡100M": "#FF5722"},
        labels={"bucket": "Rango de Monto", "ordenes": "# Órdenes"},
    )
    fig.update_traces(textposition="outside", texttemplate="%{text:,.0f}")
    fig.update_layout(
        showlegend=False,
        margin=dict(t=30),
        height=420,
    )
    # Add total spend annotation
    for i, row in bucket_df.iterrows():
        fig.add_annotation(
            x=row["bucket"], y=row["ordenes"] * 0.5,
            text=row["total_label"], showarrow=False,
            font=dict(color="white", size=14, family="Arial Black"),
        )
    render_plotly_chart(fig, use_container_width=True)

with c2:
    st.subheader("Gasto por Descripción de Compra (Top 10)")
    cat_df = (
        filtered.groupby("categoria_short")["monto_crc"]
        .sum(min_count=1)
        .sort_values(ascending=True)
        .tail(10)
        .reset_index()
    )
    fig = px.bar(
        cat_df,
        x="monto_crc",
        y="categoria_short",
        orientation="h",
        text=cat_df["monto_crc"].apply(fmt_money),
        color="monto_crc",
        color_continuous_scale="Teal",
        labels={"monto_crc": "Gasto Total (₡)", "categoria_short": "Descripción"},
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(
        showlegend=False,
        coloraxis_showscale=False,
        margin=dict(t=30),
        height=420,
    )
    render_plotly_chart(fig, use_container_width=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ROW 2: Top 10 Proveedores + Monthly Trend
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
c3, c4 = st.columns(2)

with c3:
    st.subheader("Top 10 Proveedores por Gasto")
    prov_df = (
        filtered.groupby("nombre_proveedor")
        .agg(total=("monto_crc", sum_available), ordenes=("monto_crc", "count"))
        .sort_values("total", ascending=True)
        .tail(10)
        .reset_index()
    )
    fig = px.bar(
        prov_df,
        x="total",
        y="nombre_proveedor",
        orientation="h",
        text=prov_df["total"].apply(fmt_money),
        color="ordenes",
        color_continuous_scale="Oranges",
        labels={
            "total": "Gasto Total (₡)",
            "nombre_proveedor": "Proveedor",
            "ordenes": "# Órdenes",
        },
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(margin=dict(t=30), height=420)
    render_plotly_chart(fig, use_container_width=True)

with c4:
    st.subheader("Tendencia de Gasto Mensual")
    monthly = filtered.dropna(subset=["fecha"]).copy()
    if len(monthly) > 0:
        monthly_df = (
            monthly.groupby("month")["monto_crc"]
            .sum(min_count=1)
            .reset_index()
            .sort_values("month")
        )
        fig = px.area(
            monthly_df,
            x="month",
            y="monto_crc",
            labels={"month": "Mes", "monto_crc": "Gasto (₡)"},
            color_discrete_sequence=["#2196F3"],
        )
        fig.update_layout(
            xaxis_tickangle=-45,
            xaxis_nticks=20,
            margin=dict(t=30),
            height=420,
        )
        render_plotly_chart(fig, use_container_width=True)
    else:
        st.info("No hay datos con fechas válidas para mostrar la tendencia.")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ROW 3: Spend by Year + Currency Split
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
c5, c6 = st.columns(2)

with c5:
    st.subheader("Gasto Anual")
    yearly = filtered.dropna(subset=["year"]).copy()
    if len(yearly) > 0:
        yearly_df = (
            yearly.groupby("year")
            .agg(total=("monto_crc", sum_available), ordenes=("monto_crc", "count"))
            .reset_index()
        )
        fig = px.bar(
            yearly_df,
            x="year",
            y="total",
            text=yearly_df["total"].apply(fmt_money),
            color="ordenes",
            color_continuous_scale="Purples",
            labels={"year": "Año", "total": "Gasto (₡)", "ordenes": "# Órdenes"},
        )
        fig.update_traces(textposition="outside")
        fig.update_layout(margin=dict(t=30), height=380, xaxis_dtick=1)
        render_plotly_chart(fig, use_container_width=True)

with c6:
    st.subheader("Distribución por Moneda")
    curr_df = (
        filtered.groupby("TIPO MONEDA")
        .agg(
            ordenes=("monto", "count"),
            monto_original=("monto", sum_available),
            monto_crc=("monto_crc", sum_available),
        )
        .reset_index()
    )
    fig = px.pie(
        curr_df,
        values="monto_crc",
        names="TIPO MONEDA",
        hole=0.4,
        color_discrete_sequence=["#2196F3", "#FF9800"],
    )
    fig.update_traces(textinfo="label+percent+value", texttemplate="%{label}<br>%{percent}<br>%{value:,.0f} ₡")
    fig.update_layout(margin=dict(t=30), height=380)
    render_plotly_chart(fig, use_container_width=True)


st.divider()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ADJUDICACIONES DETAIL TABLE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
st.subheader("📋 Detalle de Adjudicaciones")


@st.cache_data(ttl=600)
def load_adjudicaciones_detail():
    conn = get_conn()
    return normalize_source_frame(pd.read_sql(
        f"""
        SELECT
            a."NO SICOP",
            a."NÚMERO DE PROCEDIMIENTO",
            a."NO ACTO",
            a."FECHA COMUNICACIÓN",
            a."FECHA ADJ FIRME",
            a."PERMITE RECURSOS",
            a."FECHA MAXIMA RECURSOS",
            a."DESIERTO",
            dp."Descripción" AS descripcion,
            COALESCE(
                (SELECT SUM(CAST(op."MONTO ORDEN PEDIDO" AS NUMERIC))
                 FROM {SCHEMA}.ordenes_pedido op
                 WHERE op."NÚMERO PROCEDIMIENTO" = a."NÚMERO DE PROCEDIMIENTO"),
                0
            ) AS monto_total,
            (SELECT string_agg(DISTINCT p."Nombre Proveedor", ', ')
             FROM {SCHEMA}.contratos c
             JOIN {SCHEMA}.proveedores p ON c."CÉDULA PROVEEDOR" = p."Cédula Proveedor"
             WHERE c."NRO PROCEDIMIENTO" = a."NÚMERO DE PROCEDIMIENTO"
            ) AS nombre_proveedor,
            (SELECT i."Nombre Institucion"
             FROM {SCHEMA}.instituciones i
             WHERE i."Cédula" = '3014042058'
             LIMIT 1
            ) AS nombre_institucion
        FROM {SCHEMA}.adjudicaciones a
        LEFT JOIN (
            SELECT DISTINCT ON ("Número Procedimiento")
                "Número Procedimiento", "Descripción"
            FROM {SCHEMA}.detalle_pliego
        ) dp ON a."NÚMERO DE PROCEDIMIENTO" = dp."Número Procedimiento"
        """,
        conn,
    ))


adj_detail = load_adjudicaciones_detail()
adj_detail["fecha_com"] = pd.to_datetime(adj_detail["FECHA COMUNICACIÓN"], errors="coerce")
adj_detail["monto_total"] = normalize_numeric_series(adj_detail["monto_total"], field='monto_total')

# Apply filters
adj_filtered = adj_detail.copy()

if date_range and len(date_range) == 2:
    adj_filtered = adj_filtered[
        (adj_filtered["fecha_com"].dt.date >= date_range[0])
        & (adj_filtered["fecha_com"].dt.date <= date_range[1])
        | adj_filtered["fecha_com"].isna()
    ]

if selected_cats:
    adj_filtered = adj_filtered[
        adj_filtered["descripcion"].str[:80].isin(selected_cats)
        | adj_filtered["descripcion"].isna()
    ]

if selected_provs:
    # Filter by proveedor cédula via name lookup
    adj_filtered = adj_filtered[
        adj_filtered["NÚMERO DE PROCEDIMIENTO"].isin(
            filtered["nro_procedimiento"].unique()
        )
    ]

# Sort by amount ascending
adj_filtered = adj_filtered.sort_values("monto_total", ascending=True)

# Summary metrics
a1, a2, a3 = st.columns(3)
a1.metric("Total Adjudicaciones", f"{len(adj_filtered):,}")
a2.metric("Monto Total", fmt_money(adj_filtered["monto_total"].sum(min_count=1)))
a3.metric("Con Órdenes de Pedido", f"{(adj_filtered['monto_total'] > 0).sum():,}")

# Build display dataframe
adj_display = adj_filtered[[
    "NÚMERO DE PROCEDIMIENTO", "descripcion", "nombre_proveedor",
    "nombre_institucion", "monto_total",
    "FECHA COMUNICACIÓN", "FECHA ADJ FIRME",
    "PERMITE RECURSOS", "DESIERTO",
]].copy()

adj_display.columns = [
    "Procedimiento", "Descripción", "Proveedor",
    "Institución Compradora", "Monto (₡)",
    "Fecha Comunicación", "Fecha Firme",
    "Permite Recursos", "Desierto",
]

adj_display["Proveedor"] = adj_display["Proveedor"].fillna("—")
adj_display["Descripción"] = adj_display["Descripción"].fillna("—")

render_dataframe(
    adj_display,
    use_container_width=True,
    height=500,
    column_config={
        "Procedimiento": st.column_config.TextColumn("Procedimiento", width="medium"),
        "Descripción": st.column_config.TextColumn("Descripción", width="large"),
        "Proveedor": st.column_config.TextColumn("Proveedor", width="medium"),
        "Institución Compradora": st.column_config.TextColumn("Institución", width="medium"),
        "Monto (₡)": st.column_config.NumberColumn("Monto (₡)", format="₡%,.0f"),
        "Fecha Comunicación": st.column_config.TextColumn("Fecha Com.", width="small"),
        "Fecha Firme": st.column_config.TextColumn("Fecha Firme", width="small"),
        "Permite Recursos": st.column_config.TextColumn("Recursos", width="small"),
        "Desierto": st.column_config.TextColumn("Desierto", width="small"),
    },
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# FOOTER
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
st.divider()
st.caption(
    f"Datos: SICOP Datos Abiertos (sicop.go.cr) · "
    f"Esquema: {SCHEMA} · "
    f"Montos convertidos a CRC usando tipo de cambio del registro · "
    f"{len(ordenes):,} órdenes · {len(adj):,} adjudicaciones · {len(contratos):,} contratos"
)
