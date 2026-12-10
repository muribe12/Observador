"""Regression coverage for the approved Medium/Low UX improvements."""

import ast
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from . import export_reporting as reports
from . import provider_history
from .dashboard_presentation import saved_filter_state
from .test_dashboard_assistant_app import APP, run_dashboard


HOME = "📌 Resumen Ejecutivo"
GASTO = "💰 Gasto"
ADJ = "📊 Adjudicaciones"
INSTITUTION = "Municipalidad de Montes de Oca (3014042053)"


class SavedViewsTests(unittest.TestCase):
    def setUp(self):
        # A file fixture avoids Windows directory locks from Streamlit's watcher.
        with tempfile.NamedTemporaryFile(prefix=".ux-views-", suffix=".json", delete=False) as handle:
            self.path = Path(handle.name)
        self.path.unlink()
        self.addCleanup(self.path.unlink, missing_ok=True)
        self.storage = patch.object(reports, "SAVED_VIEWS_FILE", self.path)
        self.storage.start()
        self.addCleanup(self.storage.stop)
        self.filters = {
            "institution": INSTITUTION, "years": [2025],
            "categories": [], "procedure_types": [], "include_unknown": False,
        }

    def test_roundtrip_description_overwrite_and_delete(self):
        self.assertEqual(reports.load_saved_views(), {})
        self.assertTrue(reports.save_view("Comparación", self.filters, "Descripción"))
        self.assertEqual(reports.get_view("Comparación")["description"], "Descripción")
        self.assertEqual(reports.get_view("Comparación")["filters"], self.filters)
        self.assertFalse(reports.save_view("Comparación", {}, overwrite=False))
        self.assertEqual(reports.get_view("Comparación")["filters"], self.filters)
        self.assertTrue(reports.save_view("Comparación", self.filters, overwrite=True))
        self.assertTrue(reports.delete_view("Comparación"))
        self.assertFalse(reports.delete_view("Comparación"))
        self.assertEqual(reports.load_saved_views(), {})

    def test_corruption_is_reported_and_not_overwritten(self):
        for content in ("[1]", "{", '{"bad":{"filters":[]}}'):
            with self.subTest(content=content):
                self.path.write_text(content, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "No fue posible leer"):
                    reports.load_saved_views()
                self.assertFalse(reports.save_view("New", self.filters))
                self.assertEqual(self.path.read_text(encoding="utf-8"), content)

    def test_atomic_failure_keeps_original_and_cleans_temporary(self):
        self.assertTrue(reports.save_view("Original", self.filters))
        before = self.path.read_bytes()
        with patch.object(reports.os, "replace", side_effect=PermissionError):
            self.assertFalse(reports.save_view("New", self.filters))
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(list(self.path.parent.glob(".saved_views-*.tmp")), [])

    def test_legacy_defaults_and_invalid_filters(self):
        legacy = {"institution": INSTITUTION, "years": [2025]}
        state = saved_filter_state(legacy, [INSTITUTION])
        self.assertTrue(state["dashboard_include_unknown"])
        self.assertEqual(state["dashboard_categories"], [])
        for field, value in (
            ("institution", []), ("institution", "Unavailable"), ("years", [True]),
            ("years", "2025"), ("categories", [7]), ("include_unknown", "yes"),
        ):
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValueError):
                    saved_filter_state({**legacy, field: value}, [INSTITUTION])


class FilterContractTests(unittest.TestCase):
    def test_actual_filter_function_handles_unknown_and_empty_years(self):
        tree = ast.parse(APP.read_text(encoding="utf-8"))
        function = next(node for node in tree.body
                        if isinstance(node, ast.FunctionDef) and node.name == "_apply_filters")
        namespace = {"include_unknown": True, "sel_years": [], "sel_tipos": [], "sel_categorias": [],
                     "provider_history": provider_history}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(APP), "exec"), namespace)
        frame = pd.DataFrame({
            "fecha_adj": pd.to_datetime(["2024-01-01", "2025-01-01", None, "2025-01-02"]),
            "tipo procedimiento": ["A", "A", "A", None], "categoría": ["X", "X", "X", "X"],
        })
        pd.testing.assert_frame_equal(namespace["_apply_filters"](frame), frame)
        namespace["sel_years"] = [2025]
        self.assertEqual(namespace["_apply_filters"](frame).index.tolist(), [1, 2, 3])
        namespace["include_unknown"] = False
        self.assertEqual(namespace["_apply_filters"](frame).index.tolist(), [1])
        self.assertTrue(frame["fecha_adj"].isna().iloc[2])


class RemainingDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = AppTest.from_file(str(APP), default_timeout=120).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])

    def setUp(self):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": INSTITUTION, "years": [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        run_dashboard(self.app, {"dashboard_active_page": HOME})
        self.assert_clean()

    def assert_clean(self):
        self.assertEqual([item.message for item in self.app.exception], [])

    def test_active_only_rendering_and_readable_chart_defaults(self):
        with patch("cgr_budget_view.render_cgr_budget_view") as cgr:
            with patch("plotly.express.treemap") as treemap:
                run_dashboard(self.app)
        self.assert_clean()
        cgr.assert_not_called()
        treemap.assert_not_called()
        self.assertEqual(len(self.app.get("plotly_chart")), 4)
        self.assertEqual(len(self.app.toggle), 0)
        for chart in self.app.get("plotly_chart"):
            layout = json.loads(chart.proto.spec)["layout"]
            self.assertGreaterEqual(layout["font"]["size"], 12)
            self.assertGreaterEqual(layout["legend"]["font"]["size"], 12)
        run_dashboard(self.app, {"dashboard_active_page": "📖 Glosario"})
        self.assert_clean()
        self.assertEqual(len(self.app.get("plotly_chart")), 0)

    def test_empty_years_mean_all_in_both_sources(self):
        full = next(metric.value for metric in self.app.metric if metric.label == "💰 Gasto")
        years = self.app.multiselect(key="dashboard_years")
        years.set_value(years.options)
        run_dashboard(self.app)
        self.assertEqual(next(metric.value for metric in self.app.metric if metric.label == "💰 Gasto"), full)
        self.app.multiselect(key="dashboard_years").set_value([])
        run_dashboard(self.app, {"dashboard_active_page": "🏦 CGR Presupuesto"})
        self.assert_clean()
        self.assertGreater(len(self.app.get("plotly_chart")), 0)
        self.assertTrue(any("2026" in item.value for item in self.app.markdown))
        self.assertTrue(any("todos los disponibles" in item.value for item in self.app.caption))

    def test_lazy_navigation_preserves_local_controls(self):
        run_dashboard(self.app, {"dashboard_active_page": GASTO, "dashboard_gasto_page": ADJ})
        self.app.toggle(key="anual_cat").set_value(True)
        run_dashboard(self.app)
        run_dashboard(self.app, {"dashboard_active_page": "📖 Glosario"})
        self.app.text_input(key="main_glossary_search").set_value("contrato")
        run_dashboard(self.app)
        run_dashboard(self.app, {"dashboard_active_page": GASTO})
        self.assert_clean()
        self.assertTrue(self.app.toggle(key="anual_cat").value)
        run_dashboard(self.app, {"dashboard_active_page": "📖 Glosario"})
        self.assert_clean()
        self.assertEqual(self.app.text_input(key="main_glossary_search").value, "contrato")

    def test_mobile_navigation_and_scoped_reset(self):
        self.app.multiselect(key="dashboard_years").set_value([2025])
        self.app.checkbox(key="dashboard_include_unknown").set_value(False)
        run_dashboard(self.app)
        self.app.selectbox(key="dashboard_page_shortcut").select("📖 Glosario")
        run_dashboard(self.app)
        self.assertEqual(self.app.session_state["dashboard_active_page"], "📖 Glosario")
        self.app.button(key="reset_shared_filters").click()
        run_dashboard(self.app)
        self.assert_clean()
        self.assertEqual(self.app.session_state["dashboard_institution"], INSTITUTION)
        self.assertEqual(self.app.multiselect(key="dashboard_years").value, [])
        self.assertTrue(self.app.checkbox(key="dashboard_include_unknown").value)
        self.assertTrue(any("Contexto del análisis" in item.proto.body for item in self.app.get("html")))

    def test_saved_view_button_really_restores_cross_institution_filters(self):
        institution = next(option for option in self.app.selectbox(key="dashboard_institution").options
                           if "Moravia" in option)
        saved = {"Review": {"filters": {
            "institution": institution, "years": [2025], "categories": [],
            "procedure_types": [], "include_unknown": False,
        }, "description": "Revisión"}}
        with patch("export_reporting.load_saved_views", return_value=saved):
            run_dashboard(self.app)
            action = next(widget for widget in self.app.radio if "Cargar vista guardada" in widget.options)
            action.set_value("Cargar vista guardada")
            run_dashboard(self.app)
            self.app.button(key="apply_saved_view").click()
            run_dashboard(self.app)
        self.assert_clean()
        self.assertEqual(self.app.selectbox(key="dashboard_institution").value, institution)
        self.assertEqual(self.app.multiselect(key="dashboard_years").value, [2025])
        self.assertFalse(self.app.checkbox(key="dashboard_include_unknown").value)

    def test_obsolete_saved_options_are_explained(self):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": INSTITUTION, "years": [1900], "categories": ["Unavailable"],
            "procedure_types": [],
        }
        run_dashboard(self.app)
        self.assert_clean()
        self.assertTrue(any("valores no disponibles" in item.value for item in self.app.warning))
        self.assertEqual(self.app.multiselect(key="dashboard_years").value, [])

    def test_selected_row_opens_real_detail_and_returns_without_filter_loss(self):
        self.app.multiselect(key="dashboard_years").set_value([2025])
        run_dashboard(self.app, {"dashboard_active_page": GASTO, "dashboard_gasto_page": ADJ})
        self.assertTrue(self.app.button(key="open_selected_procedure").disabled)
        run_dashboard(self.app, widget_events={
            "dashboard_procedure_table": json.dumps({"selection": {"rows": [0], "columns": []}}),
        })
        self.assert_clean()
        self.assertFalse(self.app.button(key="open_selected_procedure").disabled)
        self.app.button(key="open_selected_procedure").click()
        run_dashboard(self.app)
        self.assert_clean()
        self.assertEqual(len(self.app.get("dialog")), 1)
        self.assertTrue(any("Detalles de Procedimiento" in item.value for item in self.app.markdown))
        self.assertTrue(self.app.session_state["proc_lookup_input"])
        self.app.button(key="close_procedure_detail").click()
        run_dashboard(self.app)
        self.assert_clean()
        self.assertEqual(len(self.app.get("dialog")), 0)
        self.assertEqual(self.app.session_state["dashboard_active_page"], GASTO)
        self.assertEqual(self.app.multiselect(key="dashboard_years").value, [2025])
        self.assertEqual(self.app.session_state["proc_lookup_input"], "")

    def test_source_labels_and_no_placeholder_policy_link(self):
        text = "\n".join(item.value for item in self.app.markdown)
        self.assertNotIn('href="#"', text)
        self.assertIn("Consulta / corte local:", text)  # dates distinguish retrieval from source updates
        self.assertIn("no sustituye el expediente oficial", text)
        self.assertTrue(any("no es la fecha de actualización de la fuente" in item.value for item in self.app.markdown))
        self.assertTrue(any("no una auditoría" in item.value for item in self.app.caption))

    def test_summary_kpis_precede_downloads_and_provider_count_is_stable(self):
        elements = list(self.app.main)
        first_metric = next(i for i, item in enumerate(elements) if item.type == "metric")
        first_download = next(i for i, item in enumerate(elements) if item.type == "download_button")
        self.assertLess(first_metric, first_download)
        self.assertIn("Proveedores adjudicados únicos",
                      next(item.delta for item in self.app.metric if item.label == "🔎 Proveedores"))
        tree = ast.parse(APP.read_text(encoding="utf-8"))
        card = next(node for node in ast.walk(tree) if isinstance(node, ast.Call)
                    and ast.unparse(node.func) == "ek3.metric")
        self.assertEqual(ast.unparse(card.args[1]), "f'{n_prov:,}'")
