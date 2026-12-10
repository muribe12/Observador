"""Integration checks against the actual dashboard and its local snapshots."""

from pathlib import Path
import re
import sys
import unittest

import pandas as pd
from streamlit.testing.v1 import AppTest


APP = Path(__file__).with_name("streamlit_app.py")


def run_dashboard(app, selections=None, widget_events=None):
    # AppTest 1.58 omits tab containers from its widget-state serializer.
    # Send the real frontend string-value events, including on subsequent actions.
    states = app._tree.get_widget_states()
    for key, value in (selections or {}).items():
        if app.session_state._state._key_id_mapper.get_id_from_key(key, None) is None:
            app.session_state[key] = value
    tab_keys = [
        key for key in app.session_state.filtered_state
        if key in {
            "dashboard_active_page", "dashboard_gasto_page",
            "dashboard_etapas_page", "dashboard_legal_page",
        } or key.startswith("dashboard_cgr_page_")
    ]
    for key in tab_keys:
        widget_id = app.session_state._state._key_id_mapper.get_id_from_key(key, None)
        if widget_id is None:
            continue  # Lazy views have no native widget until first rendered.
        value = (selections or {}).get(key, app.session_state[key])
        states.widgets.add(id=widget_id, string_value=value)
    for key in app.session_state.filtered_state:
        if key.startswith("cgr_account_expand_"):
            widget_id = app.session_state._state._key_id_mapper.get_id_from_key(key, None)
            if widget_id is not None and key not in (widget_events or {}):
                states.widgets.add(id=widget_id, bool_value=app.session_state[key])
    for key, value in (widget_events or {}).items():
        widget_id = app.session_state._state._key_id_mapper.get_id_from_key(key, None)
        if widget_id is None:
            raise AssertionError(f"Native widget ID missing: {key}")
        if isinstance(value, bool):
            states.widgets.add(id=widget_id, bool_value=value)
        else:
            states.widgets.add(id=widget_id, string_value=value)
    app._run(widget_state=states)
    return app


class DashboardAssistantAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.append(str(APP.parent))
        cls.app = AppTest.from_file(str(APP), default_timeout=120).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])
        cls.app.button(key="dashboard_assistant_open").click()
        run_dashboard(cls.app)

    def assert_clean(self):
        self.assertEqual([item.message for item in self.app.exception], [])

    def page(self, label, subkey=None, sublabel=None):
        selections = {"dashboard_active_page": label}
        if subkey is not None:
            selections[subkey] = sublabel
        run_dashboard(self.app, selections)
        self.assert_clean()

    def ask(self, question):
        self.app.chat_input(key="dashboard_assistant_question").set_value(question)
        run_dashboard(self.app)
        self.assert_clean()
        return self.app.session_state["dashboard_assistant_messages"][-1][1]

    def test_a_real_kpi_filters_and_repeated_answer(self):
        self.page("📌 Resumen Ejecutivo")
        result = self.ask("gasto")
        amount = float(re.search(r"₡([\d,]+\.\d{2})", result)[1].replace(",", ""))
        displayed = next(item.value for item in self.app.metric if item.label == "💰 Gasto")
        expected = f"₡{amount / 1_000_000:,.1f}M" if amount >= 1_000_000 else f"₡{amount:,.0f}"
        self.assertEqual(displayed, expected)
        self.assertEqual(result, self.ask("gasto"))
        years = next(widget for widget in self.app.multiselect if widget.label == "Año(s)")
        years.set_value([2025])
        run_dashboard(self.app)
        self.assertEqual(self.app.session_state["dashboard_assistant_messages"], [])
        filtered = self.ask("gasto")
        self.assertIn("Anos principales: 2025", filtered)
        self.assertNotEqual(result, filtered)
        institution = next(widget for widget in self.app.selectbox if widget.label == "Institución")
        moravia = next(option for option in institution.options if "Moravia" in option)
        institution.select(moravia)
        run_dashboard(self.app)
        self.assert_clean()
        self.assertEqual(self.app.session_state["dashboard_assistant_messages"], [])
        self.assertIn("Moravia", self.ask("registros"))
        institution = next(widget for widget in self.app.selectbox if widget.label == "Institución")
        institution.select(next(option for option in institution.options if "Montes de Oca" in option))
        run_dashboard(self.app)

    def test_b_chart_share_ranking_and_annualization(self):
        self.page("💰 Gasto", "dashboard_gasto_page", "📊 Adjudicaciones")
        table = next(
            item.value for item in self.app.dataframe
            if "Categoría" in item.value.columns and "% del Total" in item.value.columns
        )
        category = table.iloc[0]["Categoría"]
        share = table.iloc[0]["% del Total"]
        result = self.ask(f"porcentaje categoria {category}")
        self.assertIn(f"{float(share):,.1f}%", result)
        self.assertIn(category, result)
        self.assertIn("top 5", self.ask("top 5 categorias por monto"))
        self.assertIn("serie descriptiva", self.ask("tendencia gasto"))
        self.app.toggle(key="anual_cat").set_value(True)
        run_dashboard(self.app)
        self.assertEqual(self.app.session_state["dashboard_assistant_messages"], [])
        result = self.ask(f"porcentaje categoria {category}")
        self.assertIn("Anualizado: True", result)

    def test_c_cgr_units_freshness_and_local_detail(self):
        self.page("🏦 CGR Presupuesto")
        years = next(widget for widget in self.app.multiselect if widget.label == "Año(s)")
        if years.value != [2025]:
            years.set_value([2025])
            run_dashboard(self.app)
        result = self.ask("presupuesto")
        data = pd.read_parquet(APP.parent / "data" / "cgr_budget_execution_2020_2026.parquet")
        record = data[
            data["institution_id"].eq("3014042053") & data["fiscal_year"].eq(2025)
        ].iloc[0]
        self.assertIn(f"₡{record['expense_presupuestado_million_crc']:,.2f} millones", result)
        self.assertIn(str(record["retrieval_date"]), result)
        self.page(
            "🏦 CGR Presupuesto", "dashboard_cgr_page_3014042053", "📋 Detalle por cuenta"
        )
        result = self.ask("cuentas")
        self.assertIn("Jerarquia", result)
        self.app.text_input(key="cgr_account_search_3014042053").set_value("NO_ACCOUNT_MATCH_123")
        run_dashboard(self.app)
        self.assertEqual(self.app.session_state["dashboard_assistant_messages"], [])
        self.assertIn("0 registros", self.ask("cuentas"))

    def test_d_page_isolation_legal_filters_and_clear(self):
        self.page("⚖️ Correlaciones Legales", "dashboard_legal_page", "⚖️ Casos (Nexus)")
        result = self.ask("registros")
        self.assertIn("Nueve municipalidades: False", result)
        self.assertIn("NO aplican anos", result)
        self.app.toggle(key="legal_cases_all").set_value(True)
        run_dashboard(self.app)
        self.assertEqual(self.app.session_state["dashboard_assistant_messages"], [])
        self.assertIn("Nueve municipalidades: True", self.ask("registros"))
        self.assertIn("cannot determine", self.ask("gasto"))
        self.app.button(key="dashboard_assistant_clear").click()
        run_dashboard(self.app)
        self.assertEqual(self.app.session_state["dashboard_assistant_messages"], [])

    def test_e_all_main_and_analytical_subpages_render(self):
        for label in (
            "📌 Resumen Ejecutivo", "🏦 CGR Presupuesto", "💰 Gasto", "📊 Marco Legal y Contexto",
            "⏱️ Duración de Procesos", "📢 Adjudicaciones abiertas por etapa",
            "⚖️ Correlaciones Legales", "📖 Glosario",
        ):
            with self.subTest(page=label):
                self.page(label)
                self.assertIn(label, self.ask("¿Que informacion se muestra actualmente?"))
        for label in (
            "📊 Adjudicaciones", "🚨 Anomalías", "🔎 Proveedores",
            "📨 Oferentes", "📋 Adjudicado sin Contrato",
        ):
            with self.subTest(subpage=label):
                self.page("💰 Gasto", "dashboard_gasto_page", label)
                result = self.ask("informacion")
                self.assertIn(label, result)
        self.page("📢 Adjudicaciones abiertas por etapa", "dashboard_etapas_page", "📢 Sin Adjudicar")
        self.assertIn("NO aplica anos", self.ask("registros"))
        self.page(
            "📢 Adjudicaciones abiertas por etapa", "dashboard_etapas_page",
            "📝 Contrato sin Orden de Pedido",
        )
        self.assertIn("Contrato sin orden", self.ask("registros"))


if __name__ == "__main__":
    unittest.main()
