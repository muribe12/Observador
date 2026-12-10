"""Verify displayed periods against the frames used by the dashboard."""

from dataclasses import replace
from pathlib import Path
import sys
import unittest

import pandas as pd
import plotly.graph_objects as go
from streamlit.testing.v1 import AppTest

from . import analytical_context as context
from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.scope = context.Scope("Municipalidad", (2025, 2026), "15/11/2026", "SICOP", calendar_year=2026)

    def test_current_year_is_partial_without_assuming_fiscal_close(self):
        self.assertIn("Datos parciales: 2026", self.scope.period)
        self.assertIn("no representan un cierre fiscal", self.scope.comparison_warning)
        old = replace(self.scope, years=(2025,))
        self.assertNotIn("cerrad", old.period.lower())
        self.assertFalse(old.partial_years)

    def test_source_can_keep_a_past_year_partial(self):
        scope = replace(self.scope, years=(2024, 2025),
                        statuses=((2024, "completed_year"), (2025, "current_year_to_date")))
        self.assertIn("Cerrados según la fuente: 2024", context.bar_html(scope, ()))
        self.assertIn("Datos parciales: 2025", scope.period)

    def test_calendar_current_year_is_not_a_source_certified_close(self):
        scope = replace(self.scope, statuses=((2026, "completed_year"),))
        self.assertEqual(scope.partial_years, (2026,))
        self.assertNotIn("Cerrados", scope.period)
        future = replace(scope, years=(2027,), statuses=((2027, "completed_year"),))
        self.assertFalse(future.closed_years)

    def test_empty_selection_resolves_available_years_not_all_calendar_years(self):
        self.assertEqual(context.effective_years([2020, 2022, 2026], []), (2020, 2022, 2026))
        self.assertEqual(context.effective_years([2024, 2025], [2025, 2026]), (2025,))
        self.assertEqual(context.effective_years([2024], [2026]), ())
        self.assertEqual(context.years_text(None), "Sin filtro temporal")
        self.assertIn("Sin datos", context.years_text(()))

    def test_source_date_range_uses_selected_rows(self):
        rows = pd.DataFrame({"fiscal_year": [2025, 2026], "period_status": ["completed_year", "current_year_to_date"],
                             "retrieval_date": ["2026-01-15", "2026-11-15"]})
        scope = context.cgr_scope(self.scope, rows.tail(1), (2026,))
        self.assertIn("15/11/2026", scope.updated)
        self.assertNotIn("15/01", scope.updated)
        empty = context.cgr_scope(scope, rows.iloc[:0], (2026,))
        self.assertIn("No disponible", empty.updated)
        self.assertEqual(empty.partial_years, (2026,))

    def test_chart_titles_are_idempotent_and_data_are_unchanged(self):
        figure = go.Figure(go.Bar(x=[2025, 2026], y=[1, 2]))
        figure.update_layout(title_text="Gasto", xaxis_title="Año")
        context.annotate_figure(figure, self.scope)
        context.annotate_figure(figure, self.scope)
        self.assertEqual(figure.layout.title.text.count("Datos parciales"), 1)
        self.assertEqual(tuple(figure.data[0].y), (1, 2))
        self.assertEqual(figure.layout.meta["analytical_context"]["years"], (2025, 2026))
        self.assertEqual(figure.layout.xaxis.labelalias["2026"], "2026 (parcial)")

    def test_bar_escapes_values_and_separates_saved_from_applied_filters(self):
        scope = replace(self.scope, institution="<script>x</script>", filters=(("Flujo", "EGRESO"),))
        html = context.bar_html(scope, (("Categoría guardada", "Materiales"),))
        self.assertNotIn("<script>", html)
        self.assertIn("EGRESO", html)
        self.assertIn("no necesariamente aplicada", html)
        self.assertIn("Actualización", html)

    def test_record_without_date_does_not_claim_the_selected_period_has_no_data(self):
        scope = replace(self.scope, years=(), period_label="Período no disponible en la fuente")
        self.assertEqual(scope.period, "Período no disponible en la fuente")
        self.assertFalse(scope.partial_years)


class AnalyticalContextAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.append(str(Path(APP).parent))
        cls.app = AppTest.from_file(str(APP), default_timeout=120).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])

    def run_clean(self, selections=None):
        run_dashboard(self.app, selections)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])

    def scope(self):
        return self.app.session_state[context.BAR_KEY]

    def use_budget(self, years):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": "Municipalidad de San José (3014042058)", "years": years,
            "categories": [], "procedure_types": [], "include_unknown": True,
        }
        self.run_clean({"dashboard_active_page": nav.PAGE_BUDGET})

    def test_a_budget_context_matches_series_table_and_latest_year(self):
        self.use_budget([2025, 2026])
        self.run_clean({"dashboard_cgr_page_3014042058": "📈 Evolución anual"})
        scope = self.scope()
        self.assertEqual(scope.years, (2025, 2026))
        self.assertIn("Datos parciales: 2026", scope.period)
        table = next(frame.value for frame in self.app.dataframe if "Estado del período" in frame.value.columns)
        self.assertEqual(set(table["Año"]), {2025, 2026})
        self.assertEqual(table.loc[table["Año"].eq(2026), "Estado del período"].iloc[0], "Datos parciales")
        html = " ".join(item.proto.body for item in self.app.get("html"))
        self.assertIn("Contexto del análisis", html)
        self.assertIn("Presupuesto de egresos 2026", " ".join(item.value for item in self.app.markdown))
        annual_tab = next(tab for tab in self.app.tabs if tab.label == "📈 Evolución anual")
        self.assertIn("&quot;years&quot;: [2025, 2026]", annual_tab.get("html")[0].proto.body)

    def test_b_detail_year_search_and_query_are_synchronized(self):
        self.use_budget([2025, 2026])
        self.run_clean({"dashboard_cgr_page_3014042058": "📋 Detalle por cuenta"})
        self.app.selectbox(key="cgr_detail_year_3014042058").set_value(2025)
        self.app.text_input(key="cgr_account_search_3014042058").set_value("NO_ACCOUNT_MATCH")
        self.run_clean()
        scope = self.scope()
        self.assertEqual(scope.years, (2025,))
        self.assertIn(("Buscar cuenta", "NO_ACCOUNT_MATCH"), scope.filters)
        self.assertIn("No disponible", scope.updated)
        self.assertEqual(self.app.session_state["dashboard_years"], [2025, 2026])
        self.app.text_input(key="cgr_account_search_3014042058").set_value("")
        self.run_clean()
        self.assertEqual(self.scope().years, (2025,))
        self.assertIn("2025", self.scope().period)
        self.use_budget([2026])
        self.assertEqual(self.app.selectbox(key="cgr_detail_year_3014042058").value, 2026)
        self.assertEqual(self.scope().years, (2026,))

    def test_c_global_filters_persist_and_context_changes_for_unfiltered_views(self):
        self.use_budget([2026])
        self.app.button(key="nav_awards").click()
        self.run_clean()
        self.assertEqual(self.scope().years, (2026,))
        self.assertIn("Datos parciales", self.scope().period)
        self.run_clean({"dashboard_active_page": nav.PAGE_OPEN_STAGES,
                        "dashboard_etapas_page": "📢 Sin Adjudicar"})
        self.assertIsNone(self.scope().years)
        self.assertEqual(self.app.session_state["dashboard_years"], [2026])
        self.app.selectbox(key="dashboard_page_shortcut").select(nav.PAGE_LEGAL_LINKS)
        self.run_clean()
        self.assertIsNone(self.scope().years)
        self.assertEqual(self.app.session_state["dashboard_years"], [2026])
        self.app.button(key="nav_budget").click()
        self.run_clean()
        self.assertEqual(self.scope().years, (2026,))
        self.app.button(key="reset_shared_filters").click()
        self.run_clean()
        self.assertEqual(self.app.session_state["dashboard_years"], [])
        self.assertGreater(len(self.app.selectbox(key="cgr_detail_year_3014042058").options), 1)

    def test_d_record_keeps_its_own_period_outside_the_selected_year(self):
        self.use_budget([2025])
        self.run_clean({"dashboard_active_page": nav.PAGE_SPENDING, "dashboard_gasto_page": nav.SPENDING_AWARDS})
        run_dashboard(self.app, widget_events={
            "dashboard_procedure_table": '{"selection": {"rows": [0], "columns": []}}',
        })
        self.app.button(key="open_selected_procedure").click()
        self.run_clean()
        number = self.app.session_state["proc_lookup_input"]
        self.app.button(key="close_procedure_detail").click()
        self.run_clean()
        self.app.multiselect(key="dashboard_years").set_value([2026])
        self.app.text_input(key="proc_lookup_input").set_value(number)
        self.run_clean()
        caption = next(item.value for item in self.app.caption if "Contexto del expediente:" in item.value)
        self.assertIn("2025", caption.split(". Actualización")[0])
        self.assertNotIn("2026", caption.split(". Actualización")[0])
        self.assertEqual(self.scope().years, (2026,))


if __name__ == "__main__":
    unittest.main()
