"""CGR-SIPP budget and execution view for the Streamlit dashboard."""

from collections.abc import Callable
from html import escape
import logging
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import analytical_context
import data_provenance
from cgr_account_detail import build_hierarchy, year_over_year
from dataclasses import replace
from display_values import display_text, format_number, normalize_numeric_series, render_dataframe
from dashboard_assistant import Catalog

logger = logging.getLogger(__name__)


AGGREGATE_FILENAME = "cgr_budget_execution_2020_2026.parquet"
DETAIL_FILENAME = "cgr_budget_execution_detail_2020_2026.parquet"

AGGREGATE_COLUMNS = {
    "institution_id",
    "institution_name",
    "fiscal_year",
    "income_presupuestado_million_crc",
    "income_ejecutado_million_crc",
    "income_difference_million_crc",
    "expense_presupuestado_million_crc",
    "expense_ejecutado_million_crc",
    "expense_available_million_crc",
    "surplus_deficit_million_crc",
    "period_status",
    "retrieval_date",
}
DETAIL_COLUMNS = {
    "institution_id",
    "institution_name",
    "fiscal_year",
    "flow",
    "account_code",
    "account_description",
    "account_level",
    "budgeted_million_crc",
    "executed_million_crc",
    "balance_million_crc",
    "execution_percentage",
    "period_status",
    "source_url",
    "retrieval_date",
}


def cgr_data_version(data_dir: Path) -> tuple:
    """Cache key that changes whenever the CGR datasets are replaced."""
    return tuple(
        (name, (data_dir / name).stat().st_mtime_ns if (data_dir / name).exists() else 0)
        for name in (AGGREGATE_FILENAME, DETAIL_FILENAME)
    )


@st.cache_data(ttl=3600)
def load_cgr_budget_data(
    data_dir: Path, data_version: tuple = ()
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load and validate the normalized CGR aggregate and account datasets."""
    aggregate_path = data_dir / AGGREGATE_FILENAME
    detail_path = data_dir / DETAIL_FILENAME
    missing_files = [
        str(path)
        for path in (aggregate_path, detail_path)
        if not path.exists()
    ]
    if missing_files:
        raise FileNotFoundError(
            "No se encontraron los archivos CGR requeridos: "
            + ", ".join(missing_files)
        )

    aggregate = pd.read_parquet(aggregate_path)
    detail = pd.read_parquet(detail_path)

    missing_aggregate = AGGREGATE_COLUMNS.difference(aggregate.columns)
    missing_detail = DETAIL_COLUMNS.difference(detail.columns)
    if missing_aggregate or missing_detail:
        raise ValueError(
            "Esquema CGR incompleto. "
            f"Agregado: {sorted(missing_aggregate)}; "
            f"detalle: {sorted(missing_detail)}"
        )

    for frame in (aggregate, detail):
        frame["institution_id"] = frame["institution_id"].astype(str)
        frame["fiscal_year"] = pd.to_numeric(
            frame["fiscal_year"], errors="raise"
        ).astype(int)

    aggregate_key = ["institution_id", "fiscal_year"]
    detail_key = aggregate_key + ["flow", "account_code"]
    if aggregate.duplicated(aggregate_key).any():
        raise ValueError("El agregado CGR contiene instituciones-año duplicadas")
    if detail.duplicated(detail_key).any():
        raise ValueError("El detalle CGR contiene cuentas duplicadas")

    return aggregate, detail


def _format_million_crc(value: float) -> str:
    return format_number(value, ",.1f", prefix="₡", suffix=" M", field="monto CGR")


def _indent_account_description(description: str, level: int) -> str:
    """Indent an account label according to its hierarchy depth."""
    indent = "\u00a0\u00a0" * max(int(level) - 1, 0)
    return indent + display_text(description, field="cuenta CGR")


def _render_metric_cards(metrics: list[tuple[str, str, str]]) -> None:
    """Render compact KPI cards without truncating monetary values."""
    cards = "".join(
        (
            f'<div class="cgr-kpi-card" title="{escape(tooltip)}">'
            f'<div class="cgr-kpi-label">{escape(label)}</div>'
            f'<div class="cgr-kpi-value">{escape(value)}</div>'
            "</div>"
        )
        for label, value, tooltip in metrics
    )
    st.markdown(
        f"""
        <style>
            .cgr-kpi-grid {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(min(100%, 14rem), 1fr));
                gap: var(--obs-gap, 1rem);
                margin: 0;
            }}
            .cgr-kpi-card {{
                min-width: 0;
                min-height: 118px;
                padding: var(--obs-card-padding, 1rem);
                border: 1px solid var(--obs-border, #E9E8F1);
                border-radius: 0.75rem;
                background: var(--obs-card, #FFFFFF);
                box-shadow: var(--obs-shadow, 0 3px 14px rgba(45, 41, 80, 0.06));
            }}
            .cgr-kpi-label {{
                min-height: 2.6em;
                color: rgba(49, 51, 63, 0.78);
                font-size: 0.85rem;
                font-weight: 600;
                line-height: 1.3;
            }}
            .cgr-kpi-value {{
                margin-top: 0.22rem;
                color: rgb(49, 51, 63);
                font-size: clamp(1rem, 1.15vw, 1.3rem);
                font-weight: 650;
                line-height: 1.05;
                overflow-wrap: anywhere;
                font-variant-numeric: tabular-nums;
            }}
            .cgr-hierarchy-notice {{
                display: flex;
                align-items: flex-start;
                gap: 0.5rem;
                margin: 0;
                padding: 0.75rem;
                border: 1px solid rgba(108, 92, 231, 0.08);
                border-radius: 7px;
                background: #EEF3FF;
                color: #68657A;
                font-size: 0.85rem;
                line-height: 1.3;
            }}
        </style>
        <div class="cgr-kpi-grid">{cards}</div>
        """,
        unsafe_allow_html=True,
    )


def _download_csv(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8-sig")


def _render_account_explorer(source_rows, matches, selected_detail, detail_scope) -> None:
    st.subheader("Explorar cuentas y rubros")
    st.caption(
        "Abra «Ver desglose» para explorar sin salir de esta vista. La búsqueda y el nivel "
        "filtran la lista inicial; el desglose conserva todos los rubros publicados de la cuenta, "
        "en el mismo año y flujo. Los montos del padre no se suman otra vez."
    )
    if matches.empty:
        st.info("No hay cuentas que coincidan con los filtros seleccionados.")
        return
    try:
        hierarchy = build_hierarchy(source_rows)
        roots = hierarchy.visible_roots(matches["account_code"].tolist())
    except (ValueError, KeyError, TypeError) as exc:
        from data_availability import DataAvailability, log_status, render_status

        log_status(DataAvailability.QUERY_ERROR, source="CGR-SIPP", field="account_hierarchy",
                   error_type=type(exc).__name__, logger=logger)
        with st.expander("Ver desglose · No fue posible cargar las cuentas", expanded=True):
            render_status(DataAvailability.QUERY_ERROR, detail="Sus filtros se conservan.")
            st.button("Reintentar desglose", key="cgr_account_hierarchy_retry")
        return
    st.caption(f"{len(matches):,} cuentas coinciden · {len(roots):,} cuentas iniciales; sus rubros se abren debajo.")

    def render_account(code):
        row = hierarchy.rows.loc[code]
        children = hierarchy.children[code]
        key = f"cgr_account_expand_{row['institution_id']}_{row['flow']}_{code}"
        action = f"Ver desglose · {len(children)} rubros" if children else "Ver resultados · sin subcuentas publicadas"
        budget = format_number(row["budgeted_million_crc"], ",.2f", prefix="₡", suffix=" M")
        label = f"{code} · {display_text(row['account_description'])} · Presupuesto {budget} · {action}"
        with st.expander(label, key=key, on_change="rerun") as panel:
            if not panel.open:
                return
            with st.spinner("Cargando desglose de la cuenta…"):
                try:
                    account_scope = analytical_context.cgr_scope(detail_scope, source_rows.loc[source_rows["account_code"].eq(code)], (int(row["fiscal_year"]),))
                    account_scope = replace(
                        account_scope, filters=(("Cuenta", code), ("Flujo", row["flow"])),
                        note="Rubros de la cuenta publicada; búsqueda y nivel solo filtran la lista inicial.",
                    )
                    with analytical_context.using_scope(account_scope):
                        path = hierarchy.path(code)
                        crumbs = " › ".join(
                            escape(f"{item} {display_text(hierarchy.rows.loc[item, 'account_description'])}")
                            for item in path
                        )
                        st.html(f'<nav aria-label="Jerarquía de la cuenta">{crumbs}</nav>')
                        st.caption(account_scope.caption + " · Actualización: " + account_scope.updated)
                        _render_metric_cards([
                            ("Presupuestado", format_number(row["budgeted_million_crc"], ",.2f", prefix="₡", suffix=" M"), "Monto publicado por CGR"),
                            ("Ejecutado", format_number(row["executed_million_crc"], ",.2f", prefix="₡", suffix=" M"), "Monto publicado por CGR"),
                            ("Saldo", format_number(row["balance_million_crc"], ",.2f", prefix="₡", suffix=" M"), "Saldo publicado; no recalculado"),
                            ("Ejecución", format_number(row["execution_percentage"], ",.2f", suffix=" %"), "Porcentaje del detalle normalizado CGR"),
                        ])
                        history = selected_detail[
                            selected_detail["account_code"].eq(code) & selected_detail["flow"].eq(row["flow"])
                        ].sort_values("fiscal_year")
                        originals = data_provenance.row_metadata(
                            "Cuenta presupuestaria publicada", "cgr_presupuesto", pd.DataFrame([row]),
                            ("institution_id", "fiscal_year", "flow", "account_code", "source_report"),
                            period=account_scope.period,
                            fields=("budgeted_million_crc", "executed_million_crc", "balance_million_crc",
                                    "execution_percentage"),
                            method="Montos, saldo y porcentaje publicados en el detalle CGR; no se suman padres e hijos.",
                        )
                        data_provenance.render_metadata(
                            (*originals, data_provenance.Metadata(
                                "Variación interanual del ejecutado", "CGR-SIPP → plataforma",
                                data_provenance.DataKind.CALCULATED,
                                fields=("executed_million_crc", "fiscal_year", "institution_id", "flow", "account_code"),
                                method="Misma institución, cuenta y flujo: ejecutado actual − anterior; porcentaje "
                                       "sobre el valor absoluto anterior. Sin año anterior no se calcula; "
                                       "si es cero no se calcula porcentaje. No equipara años parciales a cierres.",
                                period=f"{int(row['fiscal_year']) - 1} → {int(row['fiscal_year'])}",
                            )),
                            label="Fuente y actualización de esta cuenta",
                        )
                        change = year_over_year(history, int(row["fiscal_year"]))
                        if change.amount is not None:
                            st.caption(
                                f"Variación interanual del ejecutado ({int(row['fiscal_year']) - 1} → {int(row['fiscal_year'])}): "
                                + _format_million_crc(change.amount) + " · "
                                + (format_number(change.percentage, "+,.2f", suffix=" %")
                                   if change.percentage is not None else change.message)
                            )
                        else:
                            st.caption("Variación interanual del ejecutado: " + change.message)
                        if len(history) > 1:
                            comparison_scope = analytical_context.cgr_scope(detail_scope, history, tuple(history["fiscal_year"].astype(int)))
                            with analytical_context.using_scope(comparison_scope):
                                if comparison_scope.comparison_warning:
                                    st.caption(comparison_scope.comparison_warning)
                                st.caption("Esta cuenta en los años seleccionados")
                                render_dataframe(
                                    history[["fiscal_year", "budgeted_million_crc", "executed_million_crc", "balance_million_crc"]].rename(columns={
                                        "fiscal_year": "Año", "budgeted_million_crc": "Presupuestado (M CRC)",
                                        "executed_million_crc": "Ejecutado (M CRC)", "balance_million_crc": "Saldo (M CRC)",
                                    }), hide_index=True, width="stretch",
                                )
                        amounts = pd.DataFrame({
                            "Monto": ["Presupuestado", "Ejecutado"],
                            "Millones de CRC": [row["budgeted_million_crc"], row["executed_million_crc"]],
                        })
                        amounts["Millones de CRC"] = normalize_numeric_series(amounts["Millones de CRC"], field="desglose CGR")
                        amounts = amounts.dropna(subset=["Millones de CRC"])
                        if not amounts.empty:
                            chart = px.bar(
                                amounts, x="Millones de CRC", y="Monto", orientation="h",
                                color="Monto", color_discrete_map={"Presupuestado": "#6C5CE7", "Ejecutado": "#4F9CF9"},
                                title=f"Presupuestado y ejecutado · {code}", text_auto=",.2f",
                            )
                            chart.update_layout(height=240, showlegend=False, margin=dict(l=0, r=0, t=70, b=0), yaxis_title="")
                            chart.update_xaxes(nticks=3, tickangle=0)
                            st.plotly_chart(chart, width="stretch", key=f"cgr_account_chart_{row['institution_id']}_{row['flow']}_{code}")
                        else:
                            st.info("No hay montos disponibles en la fuente para esta cuenta.")
                        if children:
                            st.caption("Rubros publicados · seleccione una subcuenta para continuar")
                            for child in children:
                                render_account(child)
                        else:
                            st.info("La fuente no publica subcuentas para esta cuenta. No se inventa un desglose.")
                except (ValueError, KeyError, TypeError) as exc:
                    from data_availability import DataAvailability, log_status, render_status

                    log_status(DataAvailability.QUERY_ERROR, source="CGR-SIPP", field="account_breakdown",
                               identifiers={"institution": row["institution_id"]},
                               error_type=type(exc).__name__, logger=logger)
                    render_status(DataAvailability.QUERY_ERROR, detail="Sus filtros se conservan.")
                    st.button("Reintentar esta cuenta", key=f"cgr_account_retry_{row['institution_id']}_{row['flow']}_{code}")

    with st.container(key="cgr_account_explorer"):
        st.html("""
            <style>
            .st-key-cgr_account_explorer [data-testid="stExpanderDetails"] { padding: .5rem; }
            .st-key-cgr_account_explorer summary { min-height: 44px; overflow-wrap: anywhere; }
            .st-key-cgr_account_explorer nav { overflow-wrap: anywhere; font-size: .85rem; }
            .st-key-cgr_account_explorer summary:focus-visible { outline: 3px solid #25243A; }
            </style>
        """)
        for code in roots:
            render_account(code)


def _open_account_detail(institution_id: str) -> None:
    st.session_state[f"dashboard_cgr_page_{institution_id}"] = "📋 Detalle por cuenta"


def render_cgr_budget_view(
    institution_id: str,
    institution_name: str,
    selected_years: list[int],
    data_dir: Path,
    section_intro_renderer: Callable[..., None],
    *,
    assistant_catalog: Catalog | None = None,
) -> None:
    """Render the institution-level CGR budget and account-detail view."""
    intro_args = (
        "🏦",
        "CGR Presupuesto",
        "Presupuesto y ejecución de ingresos y egresos publicados por el "
        "Sistema de Información sobre Planes y Presupuestos (SIPP) de la CGR.",
    )

    try:
        aggregate, detail = load_cgr_budget_data(data_dir, cgr_data_version(data_dir))
    except (FileNotFoundError, ValueError) as exc:
        from data_availability import DataAvailability, log_status, render_status

        section_intro_renderer(*intro_args)
        log_status(DataAvailability.QUERY_ERROR, source="CGR-SIPP", field="budget",
                   identifiers={"institution": institution_id}, error_type=type(exc).__name__, logger=logger)
        render_status(DataAvailability.QUERY_ERROR)
        return

    aggregate = aggregate[aggregate["institution_id"] == str(institution_id)].copy()
    detail = detail[detail["institution_id"] == str(institution_id)].copy()
    if aggregate.empty or detail.empty:
        section_intro_renderer(*intro_args)
        st.warning(
            f"No hay datos CGR disponibles para {institution_name} "
            f"({institution_id})."
        )
        return

    requested_years = tuple(selected_years)
    selected_years = list(analytical_context.effective_years(aggregate["fiscal_year"], selected_years))
    if not selected_years:
        section_intro_renderer(*intro_args)
        st.info(
            "La institución no tiene datos CGR para los años seleccionados "
            "en el filtro principal."
        )
        return

    selected_aggregate = aggregate[
        aggregate["fiscal_year"].isin(selected_years)
    ].sort_values("fiscal_year")
    selected_detail = detail[detail["fiscal_year"].isin(selected_years)].copy()
    latest = selected_aggregate.iloc[-1]
    latest_year = int(latest["fiscal_year"])
    base_scope = analytical_context.get_scope() or analytical_context.Scope(
        institution_name, None, "No disponible", "CGR-SIPP",
    )
    missing_years = sorted(set(requested_years).difference(selected_years))
    series_scope = analytical_context.cgr_scope(base_scope, selected_aggregate, tuple(selected_years))
    series_scope = replace(
        series_scope, filters=(),
        note=f"Indicadores superiores: {latest_year}. Tipo y categoría SICOP no aplican."
        + (f" Sin datos CGR para: {', '.join(map(str, missing_years))}." if missing_years else ""),
    )
    latest_scope = analytical_context.cgr_scope(series_scope, selected_aggregate.tail(1), (latest_year,))
    analytical_context.activate(latest_scope)
    expense_budget = latest["expense_presupuestado_million_crc"]
    expense_executed = latest["expense_ejecutado_million_crc"]
    expense_execution = (
        expense_executed / expense_budget * 100 if expense_budget else float("nan")
    )

    if latest_scope.partial_years:
        section_intro_renderer(
            *intro_args,
            "⚠️",
            "Datos parciales",
            f"Los datos de {latest_year} son parciales, con fecha de consulta "
            f"{latest['retrieval_date']}; no representan el cierre fiscal.",
        )
    else:
        section_intro_renderer(*intro_args)

    st.button(
        "Ver detalle por cuenta", key=f"cgr_detail_shortcut_{institution_id}",
        on_click=_open_account_detail, args=(institution_id,),
        help="Abre el desglose existente y conserva institución, años, flujo, nivel y búsqueda.",
    )
    st.caption("Consulte las cuentas del presupuesto sin cambiar los filtros seleccionados.")

    _render_metric_cards(
        [
            (
                f"Presupuesto de egresos {latest_year}",
                _format_million_crc(expense_budget),
                f"₡{expense_budget:,.2f} millones",
            ),
            (
                f"Egreso ejecutado {latest_year}",
                _format_million_crc(expense_executed),
                f"₡{expense_executed:,.2f} millones",
            ),
            (
                f"Ejecución del gasto {latest_year}",
                f"{expense_execution:,.1f}%",
                f"{expense_execution:,.2f}%",
            ),
            (
                f"Ingreso ejecutado {latest_year}",
                _format_million_crc(latest["income_ejecutado_million_crc"]),
                f"₡{latest['income_ejecutado_million_crc']:,.2f} millones",
            ),
            (
                f"Superávit / déficit {latest_year}",
                _format_million_crc(latest["surplus_deficit_million_crc"]),
                f"₡{latest['surplus_deficit_million_crc']:,.2f} millones",
            ),
        ]
    )

    st.caption(
        "Los indicadores superiores corresponden al año más reciente dentro "
        "de la selección. Los montos se muestran en millones de colones."
    )
    originals = data_provenance.row_metadata(
        "Montos de los indicadores CGR", "cgr_presupuesto", selected_aggregate.tail(1),
        ("institution_id", "fiscal_year"), period=latest_scope.period,
        fields=("expense_presupuestado_million_crc", "expense_ejecutado_million_crc",
                "income_ejecutado_million_crc", "surplus_deficit_million_crc"),
        method="Importes publicados en millones de CRC, incluido el superávit/déficit. "
               "Indicadores del último año efectivo seleccionado; la serie anual usa todos los años efectivos.",
    )
    data_provenance.render_metadata(
        (*originals, data_provenance.Metadata(
            "Ejecución del gasto de los indicadores", "CGR-SIPP → plataforma", data_provenance.DataKind.CALCULATED,
            fields=("expense_ejecutado_million_crc", "expense_presupuestado_million_crc"),
            method="Ejecutado / presupuestado × 100. Si el presupuesto es cero, no se calcula. "
                   "Es diferente del porcentaje publicado para cada cuenta.",
            period=latest_scope.period,
        )),
        label="Fuente y actualización de los indicadores",
    )

    overview_tab, detail_tab = st.tabs(
        ["📈 Evolución anual", "📋 Detalle por cuenta"],
        key=f"dashboard_cgr_page_{institution_id}", on_change="rerun",
    )
    analytical_context.activate(series_scope, bar=True)
    if assistant_catalog is not None:
        scope = (
            f"CGR: {institution_name}; anos {selected_years}; indicadores del ano {latest_year}. "
            "Tipos y categorias SICOP no aplican. "
            + ("Ano parcial, no cierre fiscal." if latest_scope.partial_years
               else "Ano completado segun archivo.")
        )
        freshness = str(latest["retrieval_date"])
        assistant_catalog.freshness = freshness
        for key, label, value, unit, aliases, logic in (
            ("cgr_presupuesto", "Presupuesto de egresos", expense_budget, "millones CRC",
             ("presupuesto de egresos", "presupuesto", "expense budget", "budget"),
             "Presupuesto publicado por CGR-SIPP para el ano mas reciente seleccionado."),
            ("cgr_egreso", "Egreso ejecutado", expense_executed, "millones CRC",
             ("egreso ejecutado", "gasto ejecutado", "expense", "spending", "executed expense"),
             "Egreso ejecutado publicado por CGR-SIPP."),
            ("cgr_porcentaje", "Ejecucion del gasto", expense_execution, "%",
             ("ejecucion del gasto", "execution percentage"),
             "Egreso ejecutado / presupuesto de egresos * 100; no disponible si presupuesto cero."),
            ("cgr_ingreso", "Ingreso ejecutado", latest["income_ejecutado_million_crc"], "millones CRC",
             ("ingreso ejecutado", "income"),
             "Ingreso ejecutado publicado por CGR-SIPP."),
            ("cgr_superavit", "Superavit / deficit", latest["surplus_deficit_million_crc"], "millones CRC",
             ("superavit", "deficit", "surplus"),
             "Valor publicado por la fuente; no se calcula restando ingresos y egresos."),
        ):
            assistant_catalog.metric(
                key, label, value, unit, aliases, "CGR-SIPP / Indicadores superiores",
                scope, logic, freshness=freshness,
            )
        if overview_tab.open:
            for key, label, column, aliases in (
                ("cgr_presupuesto_anual", "Presupuesto anual de egresos",
                 "expense_presupuestado_million_crc", ("presupuesto", "budget")),
                ("cgr_egreso_anual", "Egreso ejecutado anual",
                 "expense_ejecutado_million_crc", ("egreso", "gasto", "expense", "spending")),
            ):
                assistant_catalog.chart(
                    key, label, selected_aggregate, "fiscal_year", column,
                    aliases, ("ano", "anual", "year", "yearly"), "millones CRC",
                    "CGR-SIPP / Egresos presupuestados y ejecutados",
                    scope + " Serie de todos los anos seleccionados; anos parciales no comparables con cierres.",
                    temporal="year", freshness=freshness,
                )

    with overview_tab:
        if overview_tab.open:
            analytical_context.activate(series_scope)
            expense_trend = selected_aggregate.melt(
                id_vars=["fiscal_year"],
                value_vars=[
                    "expense_presupuestado_million_crc",
                    "expense_ejecutado_million_crc",
                ],
                var_name="series",
                value_name="amount",
            )
            expense_trend["series"] = expense_trend["series"].map(
                {
                    "expense_presupuestado_million_crc": "Presupuestado",
                    "expense_ejecutado_million_crc": "Ejecutado",
                }
            )
            expense_chart = px.bar(
                expense_trend,
                x="fiscal_year",
                y="amount",
                color="series",
                barmode="group",
                title="Egresos presupuestados y ejecutados",
                labels={
                    "fiscal_year": "Año fiscal",
                    "amount": "Millones de CRC",
                    "series": "",
                },
                color_discrete_map={
                    "Presupuestado": "#6C5CE7",
                    "Ejecutado": "#4F9CF9",
                },
            )
            expense_chart.update_xaxes(type="category")
            expense_chart.update_layout(
                legend_orientation="h",
                legend_y=1.12,
                margin=dict(l=0, r=0, t=70, b=0),
            )

            execution_trend = selected_aggregate[
                ["fiscal_year", "expense_presupuestado_million_crc",
                 "expense_ejecutado_million_crc"]
            ].copy()
            execution_trend["execution_percentage"] = (
                execution_trend["expense_ejecutado_million_crc"]
                / execution_trend["expense_presupuestado_million_crc"]
                * 100
            )
            execution_chart = px.line(
                execution_trend,
                x="fiscal_year",
                y="execution_percentage",
                markers=True,
                title="Porcentaje de ejecución del gasto",
                labels={
                    "fiscal_year": "Año fiscal",
                    "execution_percentage": "Ejecución (%)",
                },
            )
            execution_chart.update_xaxes(type="category")
            execution_chart.update_yaxes(rangemode="tozero")
            execution_chart.update_layout(margin=dict(l=0, r=0, t=70, b=0))

            chart_col1, chart_col2 = st.columns(2)
            with chart_col1:
                st.plotly_chart(expense_chart, use_container_width=True)
            with chart_col2:
                st.plotly_chart(execution_chart, use_container_width=True)

            annual_display = selected_aggregate[
                [
                    "fiscal_year",
                    "income_presupuestado_million_crc",
                    "income_ejecutado_million_crc",
                    "expense_presupuestado_million_crc",
                    "expense_ejecutado_million_crc",
                    "expense_available_million_crc",
                    "surplus_deficit_million_crc",
                    "period_status",
                ]
            ].copy()
            annual_display["expense_execution_percentage"] = (
                annual_display["expense_ejecutado_million_crc"]
                / annual_display["expense_presupuestado_million_crc"]
                * 100
            )
            annual_display["period_status"] = [
                "Datos parciales" if int(year) in series_scope.partial_years
                else ("Año cerrado según la fuente" if int(year) in series_scope.closed_years else "Cierre no certificado")
                for year in annual_display["fiscal_year"]
            ]
            annual_display = annual_display.rename(
                columns={
                    "fiscal_year": "Año",
                    "income_presupuestado_million_crc": "Ingreso presupuestado",
                    "income_ejecutado_million_crc": "Ingreso ejecutado",
                    "expense_presupuestado_million_crc": "Egreso presupuestado",
                    "expense_ejecutado_million_crc": "Egreso ejecutado",
                    "expense_available_million_crc": "Disponible",
                    "surplus_deficit_million_crc": "Superávit / déficit",
                    "expense_execution_percentage": "Ejecución del gasto (%)",
                    "period_status": "Estado del período",
                }
            )
            st.subheader("Resumen anual")
            render_dataframe(
                annual_display,
                hide_index=True,
                use_container_width=True,
                column_config={
                    column: st.column_config.NumberColumn(
                        column, format="₡ %,.2f M"
                    )
                    for column in [
                        "Ingreso presupuestado",
                        "Ingreso ejecutado",
                        "Egreso presupuestado",
                        "Egreso ejecutado",
                        "Disponible",
                        "Superávit / déficit",
                    ]
                }
                | {
                    "Ejecución del gasto (%)": st.column_config.NumberColumn(
                        "Ejecución del gasto (%)", format="%.2f %%"
                    )
                },
            )
            st.download_button(
                "Descargar resumen anual CSV",
                data=_download_csv(selected_aggregate),
                file_name=f"cgr_presupuesto_{institution_id}_resumen.csv",
                mime="text/csv",
                key=f"cgr_aggregate_download_{institution_id}",
            )

    with detail_tab:
        if detail_tab.open:
            st.markdown(
                (
                    '<div class="cgr-hierarchy-notice" role="note">'
                    '<span aria-hidden="true">ℹ️</span>'
                    "<span>Las cuentas forman una jerarquía. No sume filas de niveles "
                    "distintos: una cuenta superior ya incluye sus subcuentas.</span>"
                    "</div>"
                ),
                unsafe_allow_html=True,
            )
            filter_col1, filter_col2, filter_col3 = st.columns([1, 1, 2])
            year_key = f"cgr_detail_year_{institution_id}"
            if year_key in st.session_state and st.session_state[year_key] not in selected_years:
                st.session_state[year_key] = latest_year
                st.caption(f"El año del detalle ya no está en la selección; se muestra {latest_year}.")
            detail_year = filter_col1.selectbox(
                "Año del detalle",
                sorted(selected_years, reverse=True),
                key=f"cgr_detail_year_{institution_id}",
            )
            flow = filter_col2.radio(
                "Flujo",
                ["EGRESO", "INGRESO"],
                horizontal=True,
                key=f"cgr_flow_{institution_id}",
            )
            search_text = filter_col3.text_input(
                "Buscar cuenta",
                placeholder="Código o descripción",
                key=f"cgr_account_search_{institution_id}",
            )

            account_rows = selected_detail[
                (selected_detail["fiscal_year"] == detail_year)
                & (selected_detail["flow"] == flow)
            ].copy()
            source_account_rows = account_rows
            levels = sorted(account_rows["account_level"].unique().tolist())
            level_key = f"cgr_account_level_{institution_id}"
            if level_key in st.session_state and st.session_state[level_key] not in ["Todos", *levels]:
                st.session_state[level_key] = "Todos"
                st.caption("El nivel anterior no está disponible para esta selección; se muestran todos.")
            selected_level = st.selectbox(
                "Nivel de la clasificación",
                ["Todos"] + levels,
                format_func=lambda value: (
                    "Todos los niveles" if value == "Todos" else f"Nivel {value}"
                ),
                key=f"cgr_account_level_{institution_id}",
            )
            if selected_level != "Todos":
                account_rows = account_rows[
                    account_rows["account_level"] == selected_level
                ]
            if search_text.strip():
                search_mask = (
                    account_rows["account_code"].astype(str).str.contains(
                        search_text.strip(), case=False, regex=False
                    )
                    | account_rows["account_description"].astype(str).str.contains(
                        search_text.strip(), case=False, regex=False
                    )
                )
                account_rows = account_rows[search_mask]

            detail_scope = analytical_context.cgr_scope(series_scope, account_rows, (int(detail_year),))
            detail_scope = replace(
                detail_scope, filters=(("Año del detalle", str(detail_year)), ("Flujo", flow),
                                       ("Nivel", str(selected_level)), ("Buscar cuenta", search_text or "Sin filtro")),
                note=f"Detalle: {detail_year}; indicadores superiores: {latest_year}. Tipo y categoría SICOP no aplican.",
            )
            analytical_context.activate(detail_scope, bar=True)
            _render_account_explorer(source_account_rows, account_rows, selected_detail, detail_scope)
            chart_rows = (
                account_rows.nlargest(15, "budgeted_million_crc")
                .sort_values("budgeted_million_crc")
                .copy()
            )
            if assistant_catalog is not None and detail_tab.open:
                detail_freshness = "; ".join(
                    sorted(account_rows["retrieval_date"].dropna().astype(str).unique())
                ) or "No disponible para las cuentas seleccionadas"
                account_scope = (
                    f"CGR: {institution_name}; ano detalle {detail_year}; flujo {flow}; "
                    f"nivel {selected_level}; busqueda {search_text or 'Ninguna'}. "
                    "Jerarquia: no se suman cuentas ni se calculan porcentajes entre niveles. "
                    "La fecha de consulta corresponde a las cuentas seleccionadas."
                )
                assistant_catalog.metric(
                    "cgr_cuentas", "Cuentas mostradas", len(account_rows), "registros",
                    ("cuentas", "records", "registros"), "CGR-SIPP / Detalle por cuenta",
                    account_scope, "Filas de account_rows despues de los filtros del detalle.",
                    freshness=detail_freshness,
                )
                assistant_catalog.chart(
                    "cgr_cuentas_presupuesto", "Presupuesto por cuenta (Top 15)",
                    chart_rows, "account_code", "budgeted_million_crc",
                    ("presupuesto", "budget"), ("cuenta", "cuentas", "account", "accounts"),
                    "millones CRC", "CGR-SIPP / Top 15 cuentas presupuestadas",
                    account_scope, ranking=False, freshness=detail_freshness,
                )
            if not chart_rows.empty:
                chart_rows["account_display"] = [
                    _indent_account_description(description, level)
                    for description, level in zip(
                        chart_rows["account_description"],
                        chart_rows["account_level"],
                    )
                ]
                account_chart = px.bar(
                    chart_rows,
                    x="budgeted_million_crc",
                    y="account_display",
                    orientation="h",
                    color="execution_percentage",
                    color_continuous_scale="Purples",
                    title="15 cuentas con mayor monto presupuestado",
                    labels={
                        "budgeted_million_crc": "Presupuestado (millones de CRC)",
                        "account_display": "Cuenta",
                        "execution_percentage": "Ejecución (%)",
                    },
                    hover_data={
                        "account_code": True,
                        "executed_million_crc": ":,.2f",
                        "balance_million_crc": ":,.2f",
                    },
                )
                account_chart.update_layout(
                    height=520,
                    margin=dict(l=0, r=0, t=70, b=0),
                    yaxis_title="",
                )
                with st.expander("Comparación general de cuentas · Top 15"):
                    st.plotly_chart(account_chart, use_container_width=True)

            detail_display = account_rows[
                [
                    "account_code",
                    "account_description",
                    "account_level",
                    "budgeted_million_crc",
                    "executed_million_crc",
                    "balance_million_crc",
                    "execution_percentage",
                ]
            ].rename(
                columns={
                    "account_code": "Código",
                    "account_description": "Cuenta",
                    "account_level": "Nivel",
                    "budgeted_million_crc": "Presupuestado",
                    "executed_million_crc": "Ejecutado",
                    "balance_million_crc": "Saldo",
                    "execution_percentage": "Ejecución (%)",
                }
            )
            detail_display["Cuenta"] = [
                _indent_account_description(description, level)
                for description, level in zip(
                    detail_display["Cuenta"],
                    detail_display["Nivel"],
                )
            ]
            with st.expander("Tabla completa de cuentas · mismos filtros"):
                render_dataframe(
                    detail_display,
                    hide_index=True,
                    use_container_width=True,
                    height=520,
                    column_config={
                        "Presupuestado": st.column_config.NumberColumn(
                            "Presupuestado", format="₡ %,.2f M"
                        ),
                        "Ejecutado": st.column_config.NumberColumn(
                            "Ejecutado", format="₡ %,.2f M"
                        ),
                        "Saldo": st.column_config.NumberColumn(
                            "Saldo", format="₡ %,.2f M"
                        ),
                        "Ejecución (%)": st.column_config.NumberColumn(
                            "Ejecución (%)", format="%.2f %%"
                        ),
                    },
                )
            st.caption(f"{len(account_rows):,} cuentas visibles con los filtros actuales.")
            st.download_button(
                "Descargar detalle filtrado CSV",
                data=_download_csv(account_rows),
                file_name=(
                    f"cgr_presupuesto_{institution_id}_{detail_year}_"
                    f"{flow.lower()}.csv"
                ),
                mime="text/csv",
                key=f"cgr_detail_download_{institution_id}",
                disabled=account_rows.empty,
            )

    source_col1, source_col2 = st.columns([3, 1])
    source_col1.caption(
        f"Fuente: CGR-SIPP · Consulta: {latest['retrieval_date']} · "
        "Montos publicados en millones de colones."
    )
    supplied_url = data_provenance.official_url(latest.get("source_url"))
    if supplied_url:
        source_col2.link_button(
            "Abrir portal CGR (consulta general)", supplied_url, use_container_width=True,
        )
    else:
        source_col2.caption("No disponible en la fuente: enlace oficial no suministrado.")
