import unittest

from streamlit.testing.v1 import AppTest


APP_SOURCE = """
import streamlit as st
from dashboard_assistant import Catalog
from dashboard_assistant_ui import (
    _close_assistant_dialog,
    render_assistant_launcher,
)

institution = st.selectbox("Institution", ["One", "Two"])
catalog = Catalog(freshness="Fixture snapshot")
catalog.metric(
    "spending", "Gasto", 100 if institution == "One" else 200, "CRC",
    ("gasto", "spending"), "Dashboard KPI", "Current selection", "Existing total.",
)
context = catalog.context("Executive", (("Institution", institution),), "2026-11")
render_assistant_launcher(context)
st.button("Simulate native dismiss callback", key="dismiss", on_click=_close_assistant_dialog)
"""


class DashboardAssistantUITests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_string(APP_SOURCE, default_timeout=30).run()
        self.assert_clean()

    def assert_clean(self):
        self.assertEqual([item.message for item in self.app.exception], [])

    def open(self):
        self.app.button(key="dashboard_assistant_open").click().run()
        self.assert_clean()
        self.assertEqual(len(self.app.get("dialog")), 1)
        self.assertEqual(len(self.app.chat_input), 1)

    def ask(self, question):
        self.app.chat_input(key="dashboard_assistant_question").set_value(question).run()
        self.assert_clean()
        return self.app.session_state["dashboard_assistant_messages"][-1][1]

    def test_click_opens_a_dialog_with_input_and_suggestions(self):
        self.assertEqual(len(self.app.chat_input), 0)
        self.open()
        self.assertTrue(self.app.session_state["dashboard_assistant_visible"])
        self.assertIn("Escribe tu pregunta", self.app.info[0].value)
        self.assertTrue(self.app.selectbox(key="dashboard_assistant_suggestion").options)

    def test_typed_question_and_clear_keep_panel_open(self):
        self.open()
        response = self.ask("gasto")
        self.assertIn("100.00", response)
        self.assertIn("Dashboard KPI", response)
        self.assertEqual(len(self.app.chat_message), 2)
        self.app.button(key="dashboard_assistant_clear").click().run()
        self.assert_clean()
        self.assertEqual(self.app.session_state["dashboard_assistant_messages"], [])
        self.assertEqual(len(self.app.chat_input), 1)

    def test_suggested_question_answers_inside_the_dialog(self):
        self.open()
        self.app.button(key="dashboard_assistant_ask_suggestion").click().run()
        self.assert_clean()
        self.assertIn(
            "Resultados disponibles",
            self.app.session_state["dashboard_assistant_messages"][-1][1],
        )

    def test_unsupported_question_has_localized_recovery(self):
        self.open()
        response = self.ask("¿Qué tiempo hará mañana?")
        self.assertIn("I cannot determine this", response)
        self.assertIn("Usa una pregunta sugerida", response)
        self.assertIn("No se consultaron fuentes externas", response)
        self.assertEqual(self.app.button(key="dashboard_assistant_open").label, "Preguntar al dashboard")

    def test_dismiss_and_reopen_preserve_history(self):
        self.open()
        self.ask("gasto")
        history = list(self.app.session_state["dashboard_assistant_messages"])
        self.app.button(key="dismiss").click().run()
        self.assert_clean()
        self.assertFalse(self.app.session_state["dashboard_assistant_visible"])
        self.assertEqual(len(self.app.chat_input), 0)
        self.open()
        self.assertEqual(history, self.app.session_state["dashboard_assistant_messages"])

    def test_reopening_after_filter_change_uses_new_context(self):
        self.open()
        self.ask("gasto")
        self.app.button(key="dismiss").click().run()
        self.app.selectbox[0].select("Two").run()
        self.open()
        self.assertEqual(self.app.session_state["dashboard_assistant_messages"], [])
        response = self.ask("gasto")
        self.assertIn("200.00", response)
        self.assertIn("Institution: Two", response)


if __name__ == "__main__":
    unittest.main()
