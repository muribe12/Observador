"""Task destinations, active location and shared-filter navigation checks."""

import ast
from pathlib import Path
import sys
import unittest

from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard


class NavigationModelTests(unittest.TestCase):
    def test_primary_tasks_are_listed_in_order(self):
        self.assertEqual(
            [item.label for item in nav.PRIMARY_DESTINATIONS],
            [
                "Analizar presupuesto", "Revisar contrataciones",
                "Investigar proveedores", "Explorar anomalías",
            ],
        )
        self.assertEqual(len({item.key for item in nav.DESTINATIONS}), len(nav.DESTINATIONS))
        for item in nav.DESTINATIONS:
            self.assertTrue(item.description.endswith("."), item.key)
            self.assertLessEqual(len(item.description), 90, item.key)
            self.assertTrue(item.icon.startswith(":material/"), item.key)

    def test_supporting_routes_do_not_duplicate_primary_tasks(self):
        self.assertEqual(
            set(nav.SUPPORTING_PAGES),
            {nav.PAGE_SUMMARY, nav.PAGE_DURATION, nav.PAGE_LEGAL_CONTEXT,
             nav.PAGE_OPEN_STAGES, nav.PAGE_LEGAL_LINKS, nav.PAGE_GLOSSARY},
        )
        self.assertFalse(
            set(nav.SUPPORTING_PAGES).intersection(item.page for item in nav.PRIMARY_DESTINATIONS)
        )

    def test_targets_exist_in_dashboard_routes(self):
        tree = ast.parse(Path(APP).read_text(encoding="utf-8"))
        literals = {
            value
            for node in ast.walk(tree) if isinstance(node, ast.List)
            for value in (
                ast.literal_eval(node) if all(isinstance(e, ast.Constant) for e in node.elts) else []
            ) if isinstance(value, str)
        }
        for item in nav.DESTINATIONS:
            self.assertIn(item.page, literals, item.key)
            if item.spending_view:
                self.assertIn(item.spending_view, literals, item.key)

    def test_active_destination_follows_current_view(self):
        cases = [
            (nav.PAGE_SUMMARY, None, "summary"),
            (nav.PAGE_SPENDING, None, "awards"),
            (nav.PAGE_SPENDING, nav.SPENDING_AWARDS, "awards"),
            (nav.PAGE_SPENDING, nav.SPENDING_ANOMALIES, "anomalies"),
            (nav.PAGE_SPENDING, nav.SPENDING_SUPPLIERS, "suppliers"),
            (nav.PAGE_SPENDING, "📨 Oferentes", "awards"),
            (nav.PAGE_DURATION, None, "duration"),
            (nav.PAGE_LEGAL_CONTEXT, None, "legal"),
            (nav.PAGE_LEGAL_LINKS, None, "legal"),
            (nav.PAGE_BUDGET, None, "budget"),
            (nav.PAGE_OPEN_STAGES, None, "awards"),
            ("📖 Glosario", None, None),
        ]
        for page, spending_view, expected in cases:
            with self.subTest(page=page, spending_view=spending_view):
                self.assertEqual(nav.active_destination(page, spending_view), expected)

    def test_exact_view_distinguishes_related_views(self):
        awards = next(item for item in nav.DESTINATIONS if item.key == "awards")
        self.assertTrue(nav.is_exact_view(awards, nav.PAGE_SPENDING, None))
        self.assertFalse(nav.is_exact_view(awards, nav.PAGE_SPENDING, "📨 Oferentes"))
        self.assertFalse(nav.is_exact_view(awards, nav.PAGE_OPEN_STAGES, None))

    def test_current_view_text_is_readable(self):
        self.assertEqual(nav.current_view_text(nav.PAGE_SUMMARY), "Resumen Ejecutivo")
        self.assertEqual(
            nav.current_view_text(nav.PAGE_SPENDING, nav.SPENDING_ANOMALIES), "Gasto › Anomalías"
        )
        self.assertEqual(nav.current_view_text(nav.PAGE_DURATION), "Duración de Procesos")

    def test_location_identifies_task_and_deeper_views(self):
        cases = [
            (nav.PAGE_BUDGET, None, "Inicio › Analizar presupuesto"),
            (nav.PAGE_SPENDING, nav.SPENDING_SUPPLIERS, "Inicio › Investigar proveedores"),
            (nav.PAGE_SPENDING, nav.SPENDING_ANOMALIES, "Inicio › Explorar anomalías"),
            (nav.PAGE_SPENDING, "📨 Oferentes", "Inicio › Revisar contrataciones › Oferentes"),
            (nav.PAGE_OPEN_STAGES, None,
             "Inicio › Revisar contrataciones › Adjudicaciones abiertas por etapa"),
            (nav.PAGE_LEGAL_LINKS, None,
             "Inicio › Marco legal y contexto › Correlaciones Legales"),
            (nav.PAGE_GLOSSARY, None, "Inicio › Glosario"),
        ]
        for page, spending_view, expected in cases:
            with self.subTest(page=page, spending_view=spending_view):
                self.assertEqual(nav.location_text(page, spending_view), expected)


class NavigationAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.append(str(Path(APP).parent))
        cls.app = AppTest.from_file(str(APP), default_timeout=120).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])

    def assert_clean(self):
        self.assertEqual([item.message for item in self.app.exception], [])

    def go(self, key):
        destination = next(item for item in nav.DESTINATIONS if item.key == key)
        if destination in nav.PRIMARY_DESTINATIONS:
            self.app.button(key=f"nav_{key}").click()
        else:
            self.app.selectbox(key="dashboard_page_shortcut").select(destination.page)
        run_dashboard(self.app)
        self.assert_clean()

    def kinds(self):
        return {
            item.key: self.app.button(key=f"nav_{item.key}").proto.type
            for item in nav.PRIMARY_DESTINATIONS
        }

    def test_four_tasks_are_rendered_with_description(self):
        self.assertEqual(
            [self.app.button(key=f"nav_{item.key}").label for item in nav.PRIMARY_DESTINATIONS],
            [item.label for item in nav.PRIMARY_DESTINATIONS],
        )
        text = " ".join(item.value for item in self.app.markdown)
        for item in nav.PRIMARY_DESTINATIONS:
            self.assertIn(item.description, text)
        other = self.app.selectbox(key="dashboard_page_shortcut")
        self.assertEqual(other.label, "Otras vistas")
        self.assertEqual(other.options, [nav.plain_label(page) for page in nav.SUPPORTING_PAGES])

    def test_shortcuts_open_existing_routes_and_mark_active(self):
        expected = {
            "summary": (nav.PAGE_SUMMARY, None),
            "anomalies": (nav.PAGE_SPENDING, nav.SPENDING_ANOMALIES),
            "awards": (nav.PAGE_SPENDING, nav.SPENDING_AWARDS),
            "duration": (nav.PAGE_DURATION, None),
            "suppliers": (nav.PAGE_SPENDING, nav.SPENDING_SUPPLIERS),
            "legal": (nav.PAGE_LEGAL_CONTEXT, None),
            "budget": (nav.PAGE_BUDGET, None),
        }
        for key, (page, spending_view) in expected.items():
            with self.subTest(key=key):
                self.go(key)
                self.assertEqual(self.app.session_state["dashboard_active_page"], page)
                if spending_view:
                    self.assertEqual(self.app.session_state["dashboard_gasto_page"], spending_view)
                kinds = self.kinds()
                if key in kinds:
                    self.assertEqual(kinds.pop(key), "primary")
                self.assertTrue(all(kind == "secondary" for kind in kinds.values()), kinds)
                status = [m.value for m in self.app.markdown if 'class="obs-nav-status"' in m.value]
                self.assertEqual(len(status), 1)
                self.assertIn("Ubicación actual:", status[0])
                self.assertIn(nav.location_text(page, spending_view), status[0])
                self.assertIn(f'data-active-destination="{key}"', status[0])

    def test_all_supporting_views_remain_reachable(self):
        for page in nav.SUPPORTING_PAGES:
            with self.subTest(page=page):
                self.app.selectbox(key="dashboard_page_shortcut").select(page)
                run_dashboard(self.app)
                self.assert_clean()
                self.assertEqual(self.app.session_state["dashboard_active_page"], page)
                status = next(m.value for m in self.app.markdown if 'class="obs-nav-status"' in m.value)
                self.assertIn(nav.location_text(page), status)
                self.assertEqual(self.app.selectbox(key="dashboard_page_shortcut").value, page)

    def test_spending_submodules_keep_routes_and_active_parent(self):
        self.go("awards")
        for view in (
            nav.SPENDING_AWARDS, nav.SPENDING_ANOMALIES, nav.SPENDING_SUPPLIERS,
            "📨 Oferentes", "📋 Adjudicado sin Contrato",
        ):
            with self.subTest(view=view):
                run_dashboard(self.app, {"dashboard_gasto_page": view})
                self.assert_clean()
                self.assertEqual(self.app.session_state["dashboard_active_page"], nav.PAGE_SPENDING)
                self.assertEqual(self.app.session_state["dashboard_gasto_page"], view)
                self.assertEqual(self.kinds()[nav.active_destination(nav.PAGE_SPENDING, view)], "primary")
                status = next(m.value for m in self.app.markdown if 'class="obs-nav-status"' in m.value)
                self.assertIn(nav.location_text(nav.PAGE_SPENDING, view), status)

    def test_filters_persist_between_tasks_and_supporting_views(self):
        institution = self.app.session_state["dashboard_institution"]
        filters = {
            "institution": institution, "years": [2024, 2025],
            "categories": [self.app.multiselect(key="dashboard_categories").options[0]],
            "procedure_types": [self.app.multiselect(key="dashboard_types").options[0]],
            "include_unknown": False,
        }
        self.app.session_state["_pending_saved_filters"] = filters
        run_dashboard(self.app)
        self.assert_clean()
        expected = {
            "dashboard_institution": institution, "dashboard_years": filters["years"],
            "dashboard_categories": filters["categories"], "dashboard_types": filters["procedure_types"],
            "dashboard_include_unknown": False,
        }
        try:
            for key in ("budget", "awards", "suppliers", "anomalies", "summary", "duration", "legal", "budget"):
                with self.subTest(destination=key):
                    self.go(key)
                    for field, value in expected.items():
                        self.assertEqual(self.app.session_state[field], value, field)
                    if key == "budget":
                        text = " ".join(item.value for item in self.app.caption)
                        self.assertIn("No aplican tipo ni categoría SICOP", text)
                        scope = self.app.session_state["_obs_analysis_bar"]
                        self.assertFalse(any(label in {"Categorías", "Tipos", "Sin fecha/dimensión"}
                                             for label, _ in scope.filters))
        finally:
            self.app.session_state["_pending_saved_filters"] = {
                **filters, "years": [], "categories": [], "procedure_types": [], "include_unknown": True,
            }
            run_dashboard(self.app)


if __name__ == "__main__":
    unittest.main()
