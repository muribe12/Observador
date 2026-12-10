"""Provider matches must be visible, distinguishable and explicitly selectable."""

from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

sys.path.append(str(Path(__file__).parent))
from . import provider_search as search
from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard

ID, NAME = search.ID, search.NAME
INSTITUTION = "Municipalidad de San José (3014042058)"
KNOWN_PROVIDER = "3101047695"


class ResultOptionsTests(unittest.TestCase):
    def test_duplicates_are_removed_by_identifier_not_name(self):
        candidates = pd.DataFrame({
            ID: ["3101000001", "3-101-000001", "3101000002", None],
            NAME: ["Nombre igual", "Nombre anterior", "Nombre igual", "Sin identificar"],
        })
        aggregates = pd.DataFrame({
            ID: ["3101000001"], "n_adjudicaciones": [7], "monto_total": [25],
        })
        out = search.result_options(candidates, aggregates)
        self.assertEqual(out.index.tolist(), ["3101000001", "3101000002"])
        self.assertEqual(out["n_adjudicaciones"].tolist(), [7, 0])
        self.assertEqual(candidates[ID].iloc[1], "3-101-000001")

    def test_unknown_amount_is_not_replaced_with_zero(self):
        out = search.result_options(
            pd.DataFrame({ID: ["0123456789"], NAME: ["Nombre válido"]}),
            pd.DataFrame(columns=[ID, "n_adjudicaciones", "monto_total"]),
        )
        self.assertTrue(pd.isna(out.iloc[0]["_monto_filtro"]))
        self.assertEqual(out.index[0], "0123456789")

    def test_invalid_schema_or_conflicting_counts_raise_instead_of_showing_zero(self):
        candidates = pd.DataFrame({ID: ["3101000001"], NAME: ["Empresa"]})
        with self.assertRaises(ValueError):
            search.result_options(candidates, pd.DataFrame())
        with self.assertRaises(ValueError):
            search.result_options(candidates, pd.DataFrame({
                ID: ["3101000001"] * 2, "n_adjudicaciones": [3, 5], "monto_total": [1, 2],
            }))

    def test_feedback_runtime_respects_visibility_motion_and_repeat_renders(self):
        script = search.RESULTS_RUNTIME
        for fragment in ("prefers-reduced-motion", "getBoundingClientRect", "block: 'nearest'",
                         "lastResults", "lastSelection", "aria-live", "polite", "preventScroll: true"):
            self.assertIn(fragment, script)
        self.assertIn("reveal(firstCard, box)", script)
        self.assertNotIn("behavior: 'smooth'", script)


class ProviderSearchAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])

    def use(self, text):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": INSTITUTION, "years": [2024, 2025], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        self.app.session_state["prov_filter_kinds"] = []
        self.app.session_state["prov_filter_text"] = text
        run_dashboard(self.app, {
            "dashboard_active_page": nav.PAGE_SPENDING, "dashboard_gasto_page": nav.SPENDING_SUPPLIERS,
        })
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])

    def result_status(self):
        return next(item.value for item in self.app.markdown if 'id="provider-search-status"' in item.value)

    def profiles(self):
        return [item.value for item in self.app.markdown if "Ficha del proveedor" in item.value]

    def test_one_match_keeps_both_the_result_and_visible_profile(self):
        self.use(KNOWN_PROVIDER)
        self.assertIn("1 proveedor encontrado", self.result_status())
        self.assertTrue(self.profiles())
        self.assertEqual(self.app.selectbox(key="dashboard_selected_provider").value, KNOWN_PROVIDER)
        self.assertTrue(self.app.button(key=f"provider_result_open_{KNOWN_PROVIDER}"))
        self.assertTrue(any(f"Identificación jurídica: {KNOWN_PROVIDER} · Adjudicaciones: 177" in item.value
                            for item in self.app.caption))

    def test_known_company_can_be_found_by_name_or_formatted_identifier(self):
        self.use(KNOWN_PROVIDER)
        name = self.app.selectbox(key="dashboard_selected_provider").options[0].rsplit("·", 1)[0].strip()
        self.use(name.lower())
        self.assertTrue(any(KNOWN_PROVIDER in option
                            for option in self.app.selectbox(key="dashboard_selected_provider").options))
        self.use("3-101-047695")
        self.assertEqual(self.app.selectbox(key="dashboard_selected_provider").value, KNOWN_PROVIDER)
        self.assertEqual(self.app.session_state["dashboard_years"], [2024, 2025])

    def test_selection_opens_loaded_history_and_marks_the_correct_focus_target(self):
        self.use(KNOWN_PROVIDER)
        self.assertTrue(self.app.session_state["provider_history_open"])
        self.assertTrue(any("Fecha adjudicación" in table.value for table in self.app.dataframe))
        markup = " ".join(item.proto.body for item in self.app.get("html"))
        self.assertIn('id="provider-history-heading"', markup)
        self.assertIn(f'data-provider="{KNOWN_PROVIDER}"', markup)
        self.assertIn('id="provider-search-detail-ready"', markup)
        self.assertGreater(self.app.session_state["_provider_selection_revision"], 0)
        self.use("auto")
        identifier = self.app.selectbox(key="dashboard_selected_provider").options[0].rsplit("·", 1)[1].strip()
        self.app.button(key=f"provider_result_open_{identifier}").click()
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertTrue(self.app.session_state["provider_history_open"])
        markup = " ".join(item.proto.body for item in self.app.get("html"))
        self.assertIn(f'data-provider="{identifier}"', markup)

    def test_market_top_one_and_three_do_not_change_with_supplier_search_or_selection(self):
        def concentration():
            return next(table.value for table in self.app.dataframe
                        if {"Top 1 (%)", "Top 3 (%)", "Gasto Total"}.issubset(table.value.columns))

        self.use("")
        original = concentration().copy()
        self.assertGreater(len(original), 0)
        self.assertTrue((original["Top 1 (%)"] <= original["Top 3 (%)"]).all())
        self.use("auto")
        pd.testing.assert_frame_equal(concentration(), original)
        identifier = self.app.selectbox(key="dashboard_selected_provider").options[0].rsplit("·", 1)[1].strip()
        self.app.button(key=f"provider_result_open_{identifier}").click()
        run_dashboard(self.app)
        pd.testing.assert_frame_equal(concentration(), original)
        self.app.multiselect(key="prov_filter_kinds").set_value(["Persona jurídica nacional"])
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        pd.testing.assert_frame_equal(concentration(), original)
        figures = [json.loads(chart.proto.spec) for chart in self.app.get("plotly_chart")]
        figure = next(item for item in figures
                      if "Top 5 Proveedores" in item["layout"]["title"]["text"].replace("<br>", " "))
        chart_scope = figure["layout"]["meta"]["analytical_context"]
        self.assertNotIn("Buscar proveedor", dict(chart_scope["filters"]))
        self.assertNotIn("Naturaleza jurídica", dict(chart_scope["filters"]))
        for column in ("Top 1 (%)", "Top 3 (%)"):
            self.assertTrue(original[column].between(0, 100).all())
        total = next(item.value for item in self.app.metric if item.label == "Proveedores")
        self.app.button(key="dashboard_assistant_open").click()
        run_dashboard(self.app)
        self.app.chat_input(key="dashboard_assistant_question").set_value("proveedores")
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        answer = self.app.session_state["dashboard_assistant_messages"][-1][1]
        self.assertIn(f"{total} registros", answer)
        self.assertIn("Mercado institucional", answer)

    def test_removing_comparison_keeps_table_and_other_market_charts(self):
        self.use("")
        figures = [json.loads(chart.proto.spec) for chart in self.app.get("plotly_chart")]
        titles = " ".join(item["layout"]["title"]["text"].replace("<br>", " ") for item in figures)
        self.assertNotIn("Top 1 vs Top 3", titles)
        self.assertEqual(len(figures), 3)
        self.assertIn("Top 5 Proveedores", titles)
        self.assertIn("Distribución del gasto:", titles)
        self.assertIn("Proveedores por # de categorías", titles)
        table = next(item.value for item in self.app.dataframe
                     if {"Top 1 (%)", "Top 3 (%)", "Gasto Total", "Líder"}.issubset(item.value.columns))
        self.assertGreater(len(table), 0)
        self.assertTrue(any("Los tres gráficos siguientes" in item.value for item in self.app.markdown))
        self.app.button(key="nav_awards").click()
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertTrue(any("Curva de concentración" in json.loads(chart.proto.spec)["layout"]["title"]["text"]
                            for chart in self.app.get("plotly_chart")))
        for label in ("Top 5 proveedores", "Top 10 proveedores"):
            self.assertTrue(any(item.label == label for item in self.app.metric))

    def test_contextual_contract_access_reuses_the_procedure_and_keeps_supplier_filters(self):
        self.use(KNOWN_PROVIDER)
        picker = next(item for item in self.app.selectbox
                      if str(item.key).startswith("provider_history_") and "_pick_" in item.key)
        number = picker.value
        before = {key: self.app.session_state[key] for key in
                  ("dashboard_institution", "dashboard_years", "prov_filter_text",
                   "dashboard_selected_provider", "provider_history_page")}
        button = next(item for item in self.app.button
                      if str(item.key).startswith("provider_history_") and str(item.key).endswith("_contracts"))
        self.assertEqual(button.label, "Ver contratos")
        button.click()
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertEqual(self.app.session_state["procedure_focus_contracts"], number)
        self.assertEqual(self.app.session_state["proc_lookup_input"], number)
        self.assertTrue(any(tab.label == "Contratos" for tab in self.app.tabs))
        self.assertTrue(any("Contratos registrados" in item.value for item in self.app.markdown))
        self.app.button(key="close_procedure_detail").click()
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertEqual({key: self.app.session_state[key] for key in before}, before)
        self.assertNotIn("procedure_focus_contracts", self.app.session_state)

    def test_multiple_matches_do_not_automatically_select_a_company(self):
        self.use(KNOWN_PROVIDER)
        self.use("auto")
        picker = self.app.selectbox(key="dashboard_selected_provider")
        self.assertGreater(len(picker.options), 1)
        self.assertIsNone(picker.value)
        self.assertIn(f"{len(picker.options):,} proveedores encontrados", self.result_status())
        self.assertFalse(self.profiles())

    def test_explicit_selection_and_close_preserve_query_and_filters(self):
        self.use("auto")
        identifier = self.app.selectbox(key="dashboard_selected_provider").options[0].rsplit("·", 1)[1].strip()
        keys = ("prov_filter_text", "prov_filter_kinds", "dashboard_institution",
                "dashboard_years", "dashboard_categories", "dashboard_types", "dashboard_include_unknown")
        before = {key: self.app.session_state[key] for key in keys}
        self.app.button(key=f"provider_result_open_{identifier}").click()
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertEqual(self.app.selectbox(key="dashboard_selected_provider").value, identifier)
        self.assertTrue(self.profiles())
        self.assertTrue(any("Seleccionado" in item.value for item in self.app.markdown))
        self.app.button(key="provider_search_close").click()
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertFalse(self.profiles())
        self.assertIsNone(self.app.selectbox(key="dashboard_selected_provider").value)
        self.assertEqual({key: self.app.session_state[key] for key in keys}, before)
        labels = dict(self.app.session_state["_obs_analysis_bar"].filters)
        self.assertEqual(labels["Buscar proveedor"], "auto")
        self.assertNotIn("Buscar en adjudicaciones", labels)

    def test_zero_matches_have_no_hidden_profile_or_false_selection(self):
        self.use("__no_proveedor__")
        self.assertIn("0 proveedores encontrados", self.result_status())
        self.assertFalse(self.profiles())
        self.assertTrue(any("Ningún proveedor coincide" in item.value for item in self.app.info))

    def test_query_errors_are_not_reported_as_zero_matches_and_retry_recovers(self):
        self.use(KNOWN_PROVIDER)
        with patch("provider_history.build_awards", side_effect=ValueError("test schema failure")):
            run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertTrue(any("No se pudo consultar la información" in item.value for item in self.app.error))
        self.assertFalse(any("0 proveedores encontrados" in item.value for item in self.app.markdown))
        self.assertTrue(any("Resultados de la búsqueda" in item.proto.body for item in self.app.get("html")))
        self.assertIn(("Buscar proveedor", KNOWN_PROVIDER), self.app.session_state["_obs_analysis_bar"].filters)
        self.app.button(key="provider_awards_retry").click()
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertEqual(self.app.text_input(key="prov_filter_text").value, KNOWN_PROVIDER)
        self.assertTrue(self.profiles())

    def test_single_profile_can_be_closed_without_disappearing_from_results(self):
        self.use(KNOWN_PROVIDER)
        self.app.button(key="provider_search_close").click()
        run_dashboard(self.app)
        self.assertFalse(self.profiles())
        self.assertIn("1 proveedor encontrado", self.result_status())
        self.app.button(key=f"provider_result_open_{KNOWN_PROVIDER}").click()
        run_dashboard(self.app)
        self.assertTrue(self.profiles())


if __name__ == "__main__":
    unittest.main()
