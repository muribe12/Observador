"""Reports preserve context, validate input and never fake backend delivery."""

from dataclasses import replace
from datetime import datetime
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch

from streamlit.testing.v1 import AppTest

sys.path.append(str(Path(__file__).parent))
import data_reporting as reports
import analytical_context
from .test_dashboard_assistant_app import run_dashboard


def context():
    return reports.Context(
        "expediente", (("institution", "3014042058"), ("procedure", "P1")),
        "Municipalidad de San José", (2024, 2025), "2024, 2025",
        (("Categoría", "Servicios"),), "SICOP", "Consulta local",
    )


def problem():
    return reports.Problem("Monto incorrecto", "El importe difiere de la fuente.",
                           "Monto", "₡0", "SICOP")


class ReportContractTests(unittest.TestCase):
    def test_contract_categories_zero_timestamps_and_optional_version(self):
        self.assertEqual(len(reports.CATEGORIES), 7)
        report = reports.build_report(context(), problem())
        payload = json.loads(report.to_json())
        self.assertEqual(payload["schema_version"], 1)
        self.assertEqual(payload["context"]["years"], [2024, 2025])
        self.assertEqual(payload["problem"]["shown_value"], "₡0")
        self.assertIsNone(payload["context"]["app_version"])
        self.assertIsNotNone(datetime.fromisoformat(payload["created_at"]).tzinfo)
        self.assertEqual(reports.Field("Monto", 0, "SICOP").value, "0")

    def test_context_allowlists_public_ids_and_uses_effective_scope_only(self):
        scope = analytical_context.Scope("Municipalidad X", (2026,), "10/11/2026", "SICOP",
                                         (("Tipo", "Licitación"),))
        with patch.object(analytical_context, "get_scope", return_value=scope):
            ctx = reports.capture_context(
                "proveedor", {"supplier": "3101000001", "token": "secret", "email": "private"},
                source="Registro SICOP", filters=(("Página", "2"),),
            )
        self.assertEqual(ctx.identifiers, (("supplier", "3101000001"),))
        self.assertEqual(ctx.years, (2026,))
        self.assertEqual(ctx.filters, (("Tipo", "Licitación"), ("Página", "2")))
        self.assertNotIn("secret", reports._json(ctx.identifiers))
        self.assertNotIn("private", reports._json(ctx.identifiers))

    def test_record_year_can_differ_from_active_filters(self):
        with patch.object(analytical_context, "get_scope", return_value=analytical_context.Scope(
                "Municipalidad X", (2026,), "Consulta", "SICOP")):
            ctx = reports.capture_context("expediente", {"procedure": "P2020"},
                                          source="SICOP", years=(2020,))
        self.assertEqual(ctx.years, (2020,))
        self.assertEqual(ctx.period, "2020")

    def test_required_fields_and_lengths(self):
        for bad in (
            replace(problem(), category="inventado"), replace(problem(), description=" "),
            replace(problem(), field=""), replace(problem(), shown_value=""),
            replace(problem(), description="x" * 4001),
        ):
            self.assertTrue(reports.validate(context(), bad))
            with self.assertRaises(ValueError):
                reports.build_report(context(), bad)
        self.assertTrue(reports.validate(replace(context(), identifiers=()), problem()))
        self.assertFalse(reports.validate(context(), problem()))

    def test_idempotency_ignores_creation_time_but_not_problem_or_filters(self):
        first, second = (reports.build_report(context(), problem()) for _ in range(2))
        self.assertNotEqual(first.report_id, second.report_id)
        self.assertEqual(first.idempotency_key, second.idempotency_key)
        self.assertNotEqual(first.idempotency_key, reports.build_report(
            context(), replace(problem(), expected_value="₡10")).idempotency_key)
        self.assertNotEqual(first.idempotency_key, reports.build_report(
            replace(context(), years=(2026,)), problem()).idempotency_key)

    def test_success_and_duplicate_use_one_receiver_call(self):
        sender = Mock(return_value=reports.Receipt("TICKET-1", True))
        report, state = reports.build_report(context(), problem()), {}
        self.assertEqual(reports.deliver(report, sender, state), (reports.Receipt("TICKET-1", True), False))
        self.assertEqual(reports.deliver(report, sender, state)[1], True)
        sender.assert_called_once_with(report)

    def test_failure_does_not_log_payload_or_mark_sent_and_retry_keeps_key(self):
        report, state = reports.build_report(context(), problem()), {}
        sender = Mock(side_effect=[OSError("secret token / private description"), reports.Receipt("R1", True)])
        with self.assertLogs("data_reporting", "ERROR") as logged:
            with self.assertRaises(reports.DeliveryError):
                reports.deliver(report, sender, state)
        self.assertNotIn("secret", " ".join(logged.output))
        self.assertNotIn(problem().description, " ".join(logged.output))
        self.assertFalse(state)
        reports.deliver(report, sender, state)
        self.assertEqual(sender.call_args_list[0], sender.call_args_list[1])

    def test_negative_and_malformed_acknowledgements_are_not_success(self):
        for receipt in (None, True, reports.Receipt("", True), reports.Receipt("R1", False)):
            state = {}
            with self.assertLogs("data_reporting", "ERROR"), self.assertRaises(reports.DeliveryError):
                reports.deliver(reports.build_report(context(), problem()), Mock(return_value=receipt), state)
            self.assertFalse(state)

    def test_inflight_and_invalid_reports_do_not_reach_receiver(self):
        sender = Mock()
        report = reports.build_report(context(), problem())
        with self.assertLogs("data_reporting", "WARNING"), self.assertRaises(reports.DeliveryError):
            reports.deliver(report, sender, {f"_data_report_busy_{report.idempotency_key}": True})
        with self.assertLogs("data_reporting", "ERROR"), self.assertRaises(reports.DeliveryError):
            reports.deliver(replace(report, problem=replace(problem(), description="")), sender, {})
        sender.assert_not_called()


APP = """
import streamlit as st
from data_reporting import Context, Field, Receipt, render
def receive(report):
    st.session_state['calls'] = st.session_state.get('calls', 0) + 1
    if st.session_state.get('fail'):
        raise OSError('credential must not appear')
    return Receipt('TEST-1', True)
ctx = Context('expediente', (('procedure', st.session_state.get('record', 'P1')),),
              'Municipalidad X', (2025,), '2025', (('Tipo', 'Licitación'),), 'SICOP', 'Consulta')
render(ctx, (Field('Monto', '₡0', 'Órdenes SICOP'), Field('Fecha', 'No disponible en la fuente', 'Pliego SICOP')),
       key='test', sender=receive if st.session_state.get('transport') else None, embedded=True)
"""


class ReportFormTests(unittest.TestCase):
    def app(self, transport=False):
        app = AppTest.from_string(APP)
        app.session_state["transport"] = transport
        return app.run()

    def fill(self, app):
        app.selectbox[1].set_value("Monto incorrecto")
        app.text_area[0].set_value("Importe por verificar")

    def submit(self, app, label):
        next(button for button in app.button if button.label == label).click().run()
        self.assertFalse(app.exception, [e.message for e in app.exception])

    def test_pending_interface_and_validation_never_claim_delivery(self):
        app = self.app()
        self.assertTrue(any("integración pendiente" in item.value for item in app.info))
        self.assertTrue(next(b for b in app.button if b.label == "Enviar reporte").disabled)
        self.submit(app, "Preparar reporte")
        self.assertTrue(app.error)
        self.assertFalse(app.success)
        self.fill(app)
        self.submit(app, "Preparar reporte")
        self.assertFalse(app.error)
        self.assertFalse(app.success)
        self.assertTrue(app.get("download_button"))
        draft = next(v for k, v in app.session_state.filtered_state.items() if k.endswith("_draft"))
        self.assertEqual(draft.context.identifiers, (("procedure", "P1"),))
        self.assertEqual(draft.problem.shown_value, "₡0")
        self.assertEqual(draft.problem.field_source, "Órdenes SICOP")

    def test_changing_field_updates_readonly_value_and_source(self):
        app = self.app()
        app.selectbox[0].set_value("Fecha").run()
        self.assertEqual(app.text_area[1].value, "No disponible en la fuente")
        self.assertTrue(app.text_area[1].disabled)
        self.fill(app)
        self.submit(app, "Preparar reporte")
        draft = next(v for k, v in app.session_state.filtered_state.items() if k.endswith("_draft"))
        self.assertEqual(draft.problem.field_source, "Pliego SICOP")

    def test_success_confirmation_and_duplicate_protection(self):
        app = self.app(transport=True)
        self.fill(app)
        self.submit(app, "Enviar reporte")
        self.assertEqual(len(app.success), 1)
        self.assertEqual(app.session_state["calls"], 1)
        self.submit(app, "Enviar reporte")
        self.assertFalse(app.success)
        self.assertTrue(app.warning)
        self.assertEqual(app.session_state["calls"], 1)

    def test_error_retains_draft_and_retry_never_exposes_exception(self):
        app = self.app(transport=True)
        app.session_state["fail"] = True
        self.fill(app)
        with self.assertLogs("data_reporting", "ERROR"):
            self.submit(app, "Enviar reporte")
        self.assertFalse(app.success)
        self.assertTrue(app.error)
        self.assertNotIn("credential", app.error[0].value)
        draft = next(v for k, v in app.session_state.filtered_state.items() if k.endswith("_draft"))
        app.session_state["fail"] = False
        self.submit(app, "Enviar reporte")
        self.assertTrue(app.success)
        self.assertEqual(next(v for k, v in app.session_state.filtered_state.items()
                              if k.endswith("_draft")).report_id, draft.report_id)

    def test_other_field_requires_name_and_value(self):
        app = self.app()
        app.selectbox[0].set_value("Otro campo").run()
        self.fill(app)
        self.submit(app, "Preparar reporte")
        self.assertTrue(app.error)
        app.text_input[0].set_value("Enlace oficial")
        app.text_area[1].set_value("Enlace ausente")
        self.submit(app, "Preparar reporte")
        self.assertFalse(app.error)

    def test_different_record_cannot_download_previous_draft(self):
        app = self.app()
        self.fill(app)
        self.submit(app, "Preparar reporte")
        app.session_state["record"] = "P2"
        app.run()
        self.assertFalse(app.get("download_button"))
        self.assertEqual(app.text_area[0].value, "")

    def test_action_is_native_expandable_and_lazy(self):
        app = AppTest.from_string(APP.replace("embedded=True", "embedded=False")).run()
        self.assertFalse(app.text_area)
        self.assertEqual(app.expander[0].label, reports.ACTION)
        key = next(k for k in app.session_state.filtered_state if k.endswith("_open"))
        run_dashboard(app, widget_events={key: True})
        self.assertFalse(app.exception)
        self.assertTrue(app.text_area)

    def test_row_selection_preserves_exact_record_and_resets_with_results(self):
        app = AppTest.from_string("""
import streamlit as st
import pandas as pd
from data_reporting import render_rows
render_rows(pd.DataFrame({'Procedimiento': ['P1', st.session_state.get('second', 'P2')],
                         'Monto': ['₡0', '₡20']}),
            module='adjudicacion', identifiers={'procedure':'Procedimiento'}, source='SICOP', key='rows')
""").run()
        key = next(k for k in app.session_state.filtered_state if k.startswith("report_rows_"))
        run_dashboard(app, widget_events={key: True})
        app.selectbox[0].set_value(1)
        run_dashboard(app, widget_events={key: True})
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox[1].value, "Procedimiento")
        self.assertEqual(app.text_area[1].value, "P2")
        app.session_state["second"] = "P3"
        run_dashboard(app)
        self.assertFalse(app.text_area)


class ReportSurfaceTests(unittest.TestCase):
    def test_procedure_report_uses_displayed_supplier_label_and_own_period(self):
        import pandas as pd
        import procedure_detail
        import data_provenance

        record = procedure_detail.Record(
            "P2020", institution="Municipalidad X", institution_id="3014042058",
            suppliers=[{"Proveedor": "Empresa publicada", "Origen de la relación": "contratos: cartel"}],
            provenance=[data_provenance.Metadata("Contrato", "SICOP", period="2020")],
        )
        with patch.object(procedure_detail, "st") as ui, \
                patch.object(procedure_detail.data_provenance, "render"), \
                patch.object(procedure_detail.anomaly_rules, "signals_for_procedure",
                             return_value={"in_scope": False, "monto": None, "plazo": None}), \
                patch.object(procedure_detail.anomaly_explainer, "procedure_section"), \
                patch.object(procedure_detail.duration_review, "reviewed", return_value=pd.DataFrame()), \
                patch.object(procedure_detail.duration_review, "detail_items", return_value=[]), \
                patch.object(reports, "render") as rendered, \
                patch.object(analytical_context, "get_scope", return_value=analytical_context.Scope(
                    "Municipalidad X", (2026,), "Consulta", "SICOP")):
            ui.tabs.return_value = [MagicMock() for _ in range(5)]
            procedure_detail.render_record(record, None, "Filtros de origen: 2026", pd.DataFrame())
        ctx, fields = rendered.call_args.args
        self.assertEqual(ctx.years, (2020,))
        self.assertIn(("procedure", "P2020"), ctx.identifiers)
        self.assertEqual(fields[-1].label, "Proveedor relacionado según contrato")
        self.assertEqual(fields[-1].value, "Empresa publicada")

    def test_anomaly_report_retains_procedure_context_without_whole_row(self):
        import pandas as pd
        import anomaly_explainer

        row = pd.Series({"número de procedimiento": "P1", "monto_total_crc": 0,
                         "proveedores": "Empresa", "cedulas_prov": "3101000001",
                         "private_token": "must not be copied"})
        with patch.object(reports, "render") as rendered:
            anomaly_explainer._report(row, "monto_total_crc", "monto")
        ctx, fields = rendered.call_args.args
        self.assertEqual(ctx.identifiers, (("procedure", "P1"),))
        self.assertEqual(next(field.value for field in fields if field.label == "Monto adjudicado"), "₡0")
        self.assertNotIn("must not be copied", str(ctx) + str(fields))


if __name__ == "__main__":
    unittest.main()
