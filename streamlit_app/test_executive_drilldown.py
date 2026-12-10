"""Coverage for the Resumen Ejecutivo drill-through shortcuts."""

import ast
from pathlib import Path
import re
import sys
import unittest

from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard

HOME = nav.PAGE_SUMMARY
INSTITUTION = "Municipalidad de Montes de Oca (3014042053)"


def _drilldown_module():
    sys.path.append(str(Path(APP).parent))
    import executive_drilldown
    return executive_drilldown


class DrillTargetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dd = _drilldown_module()

    def test_every_target_points_to_existing_views(self):
        tree = ast.parse(Path(APP).read_text(encoding="utf-8"))
        literals = {
            value for node in ast.walk(tree) if isinstance(node, ast.List)
            for value in (
                ast.literal_eval(node) if all(isinstance(e, ast.Constant) for e in node.elts) else []
            ) if isinstance(value, str)
        }
        for target in (
            self.dd.build_target(self.dd.AWARDS), self.dd.build_target(self.dd.ANOMALIES),
            self.dd.build_target(self.dd.STAGE, "Recepción de ofertas"),
            self.dd.build_target(self.dd.NO_ORDER),
        ):
            self.assertIn(target.page, literals, target.kind)
            for view in (target.gasto_view, target.etapas_view):
                if view:
                    self.assertIn(view, literals, target.kind)

    def test_unknown_or_incomplete_targets_are_rejected(self):
        with self.assertRaises(ValueError):
            self.dd.build_target("providers")
        with self.assertRaises(ValueError):
            self.dd.build_target(self.dd.STAGE)

    def test_stage_filter_is_applied_through_existing_widget_keys(self):
        target = self.dd.build_target(self.dd.STAGE, "Desierto")
        self.assertEqual(target.presets["of_status"], "Desierto")
        self.assertEqual(target.presets["of_tipos"], [])
        self.assertEqual(target.scope, "institution")

    def test_current_drill_expires_when_user_moves_elsewhere(self):
        drill = {"kind": self.dd.ANOMALIES, "param": None, "focus": False, "seq": 1}
        state = {
            self.dd.STATE_KEY: drill, "dashboard_active_page": nav.PAGE_SPENDING,
            "dashboard_gasto_page": nav.SPENDING_ANOMALIES,
        }
        self.assertIsNotNone(self.dd.current_drill(state))
        state["dashboard_gasto_page"] = nav.SPENDING_SUPPLIERS
        self.assertIsNone(self.dd.current_drill(state))
        state["dashboard_gasto_page"] = nav.SPENDING_ANOMALIES
        state["dashboard_active_page"] = HOME
        self.assertIsNone(self.dd.current_drill(state))
        self.assertIsNone(self.dd.current_drill({}))

    def test_stage_drill_expires_when_local_filter_changes(self):
        state = {
            self.dd.STATE_KEY: {"kind": self.dd.STAGE, "param": "Desierto", "seq": 1},
            "dashboard_active_page": nav.PAGE_OPEN_STAGES,
            "dashboard_etapas_page": self.dd.ETAPAS_UNAWARDED,
            "of_status": "Desierto", "of_tipos": [], "of_cats": [],
        }
        self.assertIsNotNone(self.dd.current_drill(state))
        state["of_tipos"] = ["Licitación Abreviada"]
        self.assertIsNone(self.dd.current_drill(state))

    def test_counts_come_from_supplied_figures(self):
        counts = {"awards": 7, "anomalies": 3, "no_order": 2, "stage": {"Desierto": 5}}
        self.assertEqual(self.dd.count_for(self.dd.build_target(self.dd.AWARDS), counts), 7)
        self.assertEqual(self.dd.count_for(self.dd.build_target(self.dd.STAGE, "Desierto"), counts), 5)
        self.assertEqual(self.dd.count_for(self.dd.build_target(self.dd.STAGE, "Otro"), counts), 0)


class DrillAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.append(str(Path(APP).parent))
        cls.dd = _drilldown_module()
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])

    def setUp(self):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": INSTITUTION, "years": [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        self.app.session_state.filtered_state.pop(self.dd.STATE_KEY, None)
        run_dashboard(self.app, {"dashboard_active_page": HOME})
        self.assert_clean()

    def assert_clean(self):
        self.assertEqual([item.message for item in self.app.exception], [])

    def metric(self, label):
        return next(m.value for m in self.app.metric if m.label == label)

    def drill_buttons(self):
        return {
            b.key: b.label for b in self.app.button if b.key and b.key.startswith("drill_open_")
        }

    def click(self, key):
        self.app.button(key=key).click()
        run_dashboard(self.app)
        self.assert_clean()

    def banner(self):
        return [m.value for m in self.app.markdown if 'class="obs-drill-banner"' in m.value]

    def number(self, text):
        return int(re.search(r"([\d,]+)", text)[1].replace(",", ""))

    def test_summary_links_match_their_indicators_and_skip_unsupported_ones(self):
        buttons = self.drill_buttons()
        anomalies = self.number(self.metric("🚨 Anomalías"))
        self.assertEqual(self.number(buttons["drill_open_anomalies"]), anomalies)
        self.assertIn("drill_open_awards", buttons)
        self.assertTrue(any(key.startswith("drill_open_stage_") for key in buttons))
        # Suppliers and legal totals have no view whose records add up to the figure.
        self.assertFalse(any("provider" in key or "legal" in key for key in buttons))
        if self.metric("📢 Recepción de ofertas") == "0":
            self.assertNotIn("drill_open_receiving", buttons)

    def test_awards_opens_table_with_same_municipality_and_count(self):
        count = self.number(self.drill_buttons()["drill_open_awards"])
        self.click("drill_open_awards")
        state = self.app.session_state
        self.assertEqual(state["dashboard_active_page"], nav.PAGE_SPENDING)
        self.assertEqual(state["dashboard_gasto_page"], nav.SPENDING_AWARDS)
        self.assertEqual(state["dashboard_institution"], INSTITUTION)
        self.assertEqual(self.number(self.banner()[0].split("registros")[0].split("<strong>")[-1]), count)
        table = next(d.value for d in self.app.dataframe if "Procedimiento" in d.value.columns)
        self.assertEqual(len(table), count)

    def test_anomalies_open_the_records_that_explain_the_figure(self):
        count = self.number(self.metric("🚨 Anomalías"))
        self.click("drill_open_anomalies")
        self.assertEqual(self.app.session_state["dashboard_gasto_page"], nav.SPENDING_ANOMALIES)
        self.assertEqual(self.number(self.metric("Anomalías detectadas")), count)
        table = next(d.value for d in self.app.dataframe if "Razón" in d.value.columns)
        self.assertEqual(len(table), count)
        self.assertIn("Solo anomalías de monto", self.banner()[0])

    def test_stage_filters_existing_radio_and_matches_count(self):
        key, label = next(
            (k, v) for k, v in self.drill_buttons().items()
            if k.startswith("drill_open_stage_") and not v.startswith(self.dd.NO_ORDER_STAGE)
        )
        status, count = label.rsplit(": ", 1)
        self.click(key)
        self.assertEqual(self.app.session_state["of_status"], status)
        self.assertEqual(self.app.radio(key="of_status").value, status)
        self.assertIn(f"Estado: {status}", self.banner()[0])
        shown = next(c.value for c in self.app.caption if c.value.startswith("Mostrando"))
        self.assertEqual(self.number(shown), self.number(count))

    def test_clear_filter_and_back_keep_municipality_and_main_filters(self):
        self.app.multiselect(key="dashboard_years").set_value([2025])
        run_dashboard(self.app)
        key, label = next(
            (k, v) for k, v in self.drill_buttons().items() if k.startswith("drill_open_stage_")
            and not v.startswith(self.dd.NO_ORDER_STAGE)
        )
        self.click(key)
        self.click("drill_clear")
        self.assertEqual(self.app.session_state["of_status"], "Todos")
        self.assertEqual(self.banner(), [])
        self.assertEqual(self.app.session_state["dashboard_institution"], INSTITUTION)
        self.assertEqual(self.app.session_state["dashboard_years"], [2025])
        run_dashboard(self.app, {"dashboard_active_page": HOME})
        self.click(key)
        self.click("drill_back")
        state = self.app.session_state
        self.assertEqual(state["dashboard_active_page"], HOME)
        self.assertEqual(state["dashboard_institution"], INSTITUTION)
        self.assertEqual(state["dashboard_years"], [2025])
        self.assertEqual(state["of_status"], "Todos")
        self.assertNotIn(self.dd.STATE_KEY, state)

    def test_banner_disappears_after_manual_navigation(self):
        self.click("drill_open_anomalies")
        self.assertEqual(len(self.banner()), 1)
        run_dashboard(self.app, {"dashboard_gasto_page": nav.SPENDING_SUPPLIERS})
        self.assert_clean()
        self.assertEqual(self.banner(), [])

    def test_stale_status_shows_warning_instead_of_failing(self):
        app = AppTest.from_file(str(APP), default_timeout=180).run()
        run_dashboard(app, {
            "dashboard_active_page": nav.PAGE_OPEN_STAGES,
            "dashboard_etapas_page": self.dd.ETAPAS_UNAWARDED, "of_status": "Estado inexistente",
        })
        self.assertEqual([item.message for item in app.exception], [])
        self.assertTrue(any("ya no está disponible" in w.value for w in app.warning))
        self.assertEqual(app.session_state["of_status"], "Todos")


if __name__ == "__main__":
    unittest.main()
