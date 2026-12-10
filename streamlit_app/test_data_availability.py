"""Availability evidence, privacy and real Streamlit presentation boundaries."""

from datetime import datetime
import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

sys.path.append(str(Path(__file__).parent))
availability = importlib.import_module("data_availability")
State = availability.DataAvailability


class AvailabilityTests(unittest.TestCase):
    def test_exact_seven_states_and_messages(self):
        self.assertEqual(len(State), 7)
        for state in State:
            result = availability.data_value("Proveedor válido" if state == State.AVAILABLE else None,
                                             missing_state=state)
            self.assertEqual(result.state, state)
            self.assertEqual(result.text, "Proveedor válido" if state == State.AVAILABLE
                             else availability.MESSAGES[state])
            self.assertNotIn(state.value.upper(), result.text)

    def test_invalid_scalars_are_unknown_not_source_absence_or_zero(self):
        for missing in (None, pd.NA, pd.NaT, float("nan"), float("inf"), "", " ", "null", "undefined", "NaN"):
            result = availability.data_value(missing)
            self.assertEqual(result.state, State.UNKNOWN)
            self.assertEqual(result.text, "Estado del dato desconocido")
            self.assertEqual(availability.DataValue(missing, State.AVAILABLE).state, State.UNKNOWN)
        for value in (0, False, 12.5, "0101000001", "IMPORTADORA A D NAT SOCIEDAD ANONIMA"):
            self.assertEqual(availability.data_value(value).state, State.AVAILABLE)
            self.assertEqual(availability.data_value(value).text, str(value))

    def test_explicit_evidence_and_error_precedence(self):
        self.assertEqual(availability.data_value(not_applicable=True).state, State.NOT_APPLICABLE)
        self.assertEqual(availability.data_value(pending=True).state, State.PENDING_UPDATE)
        self.assertEqual(availability.data_value(query_error=True, pending=True).state, State.QUERY_ERROR)
        self.assertEqual(availability.data_value("No aplica").state, State.NOT_APPLICABLE)
        self.assertEqual(availability.data_value("Información no disponible").state, State.UNKNOWN)

    def test_source_file_missing_is_not_a_claim_about_the_portal(self):
        rows = pd.DataFrame()
        self.assertEqual(availability.source_missing_state(None), State.UNKNOWN)
        self.assertEqual(availability.source_missing_state(rows), State.UNKNOWN)
        rows.attrs["source_available"] = True
        self.assertEqual(availability.source_missing_state(rows), State.NOT_AVAILABLE_AT_SOURCE)
        rows.attrs["source_available"] = False
        self.assertEqual(availability.source_missing_state(rows), State.UNKNOWN)
        rows.attrs["retrieval_error"] = True
        self.assertEqual(availability.source_missing_state(rows), State.QUERY_ERROR)

    def test_diagnostics_contain_safe_keys_type_and_consultation_time(self):
        with self.assertLogs("data_availability", level="ERROR") as logs:
            availability.log_status(State.QUERY_ERROR, source="SICOP", field="fecha adj firme",
                                    identifiers={"procedure": "P-1", "institution": "3014042058",
                                                 "supplier_id": "1234567890", "name": "Persona privada"},
                                    error_type="ValueError")
        detail = logs.records[0].data_availability
        self.assertEqual(detail["identifiers"], {"procedure": "P-1", "institution": "3014042058"})
        self.assertEqual(detail["source"], "SICOP")
        self.assertEqual(detail["field"], "fecha adj firme")
        self.assertEqual(detail["error_type"], "ValueError")
        self.assertIsNotNone(datetime.fromisoformat(detail["queried_at"]).tzinfo)
        self.assertNotIn("1234567890", str(detail))
        self.assertNotIn("Persona privada", str(detail))

    def test_dates_use_the_same_states_and_do_not_guess_pending(self):
        from procedure_timeline import DateState, read_event

        self.assertIs(DateState, State)
        rows = pd.DataFrame({"fecha": [None]})
        rows.attrs["source_available"] = True
        for missing_state in (State.NOT_AVAILABLE_AT_SOURCE, State.PENDING_UPDATE, State.NOT_APPLICABLE):
            event = read_event("Fecha", [("pliego", "fecha", rows)], missing_state)
            self.assertEqual(event.state, missing_state)
        rows.attrs["source_available"] = False
        self.assertEqual(read_event("Fecha", [("pliego", "fecha", rows)], State.PENDING_UPDATE).state,
                         State.UNKNOWN)
        rows.attrs["retrieval_error"] = True
        self.assertEqual(read_event("Fecha", [("pliego", "fecha", rows)]).state, State.QUERY_ERROR)

    def test_supplier_available_missing_name_unresolved_and_query_error(self):
        from supplier_relationships import supplier_value

        self.assertEqual(supplier_value("Empresa", "3-101-000001").state, State.AVAILABLE)
        self.assertEqual(supplier_value(None, "3101000001", reason="supplier_name_not_in_sources").state,
                         State.NOT_AVAILABLE_AT_SOURCE)
        self.assertEqual(supplier_value(None, None).state, State.RELATIONSHIP_NOT_RESOLVED)
        self.assertEqual(supplier_value(None, None, query_error=True).state, State.QUERY_ERROR)

    def test_related_empty_is_available_and_insufficient_is_not_source_absence(self):
        from drill_through import RelatedResult, RelatedState

        for outcome, state in ((RelatedState.EMPTY, State.AVAILABLE),
                               (RelatedState.UNIDENTIFIED, State.RELATIONSHIP_NOT_RESOLVED),
                               (RelatedState.INSUFFICIENT, State.UNKNOWN),
                               (RelatedState.ERROR, State.QUERY_ERROR)):
            self.assertEqual(RelatedResult(pd.DataFrame(), outcome, "").availability, state)

    def test_history_failed_source_and_missing_key_do_not_become_zero(self):
        from provider_history import build_awards, for_provider

        rows = pd.DataFrame()
        rows.attrs["retrieval_error"] = True
        with self.assertRaises(ValueError):
            build_awards(rows, pd.DataFrame(), "3014042058")
        with self.assertRaises(ValueError):
            for_provider(pd.DataFrame(), "undefined")

    def test_normative_basis_does_not_invent_a_law_or_claim_query_failure(self):
        from anomaly_rules import NORMATIVE_BASIS

        self.assertTrue(NORMATIVE_BASIS.startswith(availability.MESSAGES[State.NOT_AVAILABLE_AT_SOURCE]))
        self.assertIn("regla estadística", NORMATIVE_BASIS)


class AvailabilityInterfaceTests(unittest.TestCase):
    def test_every_state_in_real_streamlit_fields_and_notifications(self):
        app = AppTest.from_string("""
import streamlit as st
from data_availability import DataAvailability, render_status
from procedure_detail import Item, items_html
for state in DataAvailability:
    st.markdown(items_html("Disponibilidad", [
        Item("Campo", "Proveedor válido" if state == DataAvailability.AVAILABLE else None,
             "Fuente de prueba", state=state),
    ]), unsafe_allow_html=True)
    render_status(state)
""").run()
        self.assertFalse(app.exception, [e.message for e in app.exception])
        html = "\n".join(m.value for m in app.markdown)
        for state in State:
            self.assertIn("Proveedor válido" if state == State.AVAILABLE else availability.MESSAGES[state], html)
        self.assertNotRegex(html, r">\s*(?:null|undefined|NaN)\s*<")
        self.assertEqual(app.error[0].value, availability.MESSAGES[State.QUERY_ERROR])
        self.assertEqual(app.warning[0].value, availability.MESSAGES[State.RELATIONSHIP_NOT_RESOLVED])
        self.assertEqual(len(app.info), 5)
        self.assertTrue(any("reporte" in c.value for c in app.caption))

    def test_failed_history_has_no_success_shaped_counter(self):
        app = AppTest.from_string("""
import pandas as pd
import streamlit as st
from provider_history import render_history
rows = pd.DataFrame()
rows.attrs["retrieval_error"] = True
render_history(rows, (), "Municipalidad X", lambda number: None)
""").run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.metric), 0)
        self.assertEqual(app.error[0].value, availability.MESSAGES[State.QUERY_ERROR])

    def test_related_query_error_uses_central_message(self):
        import related_procedures_view as view

        with patch.object(view, "st") as ui:
            view.render_group("P1", pd.DataFrame(), "provider", "X", failed_sources=("adjudicatarios",))
            self.assertIn(availability.MESSAGES[State.QUERY_ERROR], ui.error.call_args.args[0])
            self.assertNotIn("Sin procedimientos", ui.error.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
