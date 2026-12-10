"""Source lineage and links are preserved, not reconstructed from record keys."""

from importlib import import_module
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

sys.path.append(str(Path(__file__).parent))
provenance = import_module("data_provenance")
Kind = provenance.DataKind


class SourceMetadataTests(unittest.TestCase):
    def test_complete_metadata_preserves_distinct_dates_ids_and_supplied_link(self):
        item = provenance.Metadata(
            "Adjudicación", "SICOP", Kind.TRANSFORMED,
            (("cédula proveedor", "3-101-000001"), ("procedimiento", "p-1")),
            provenance.SICOP_URL, False, "2026-10-01", "2026-11-10", "2026-11-11",
            fields=("cédula proveedor",), method="Normalización de identificación", period="2024, 2025",
        )
        html = provenance.metadata_html([item])
        for value in ("Actualización del sistema fuente: 2026-10-01", "Consulta/descarga: 2026-11-10",
                      "Archivo local: 2026-11-11", "3-101-000001", "p-1",
                      "Dato transformado", "Normalización de identificación", "2024, 2025"):
            self.assertIn(value, html)
        self.assertIn("consulta general", html)
        self.assertNotIn("Abrir registro oficial", html)
        self.assertEqual(item.official_url, provenance.SICOP_URL)

    def test_incomplete_metadata_explains_missing_dates_and_never_invents_a_link(self):
        item = provenance.Metadata("Expediente", "SICOP", original_ids=(("procedimiento", "P1"),))
        html = provenance.metadata_html([item])
        self.assertIn("Estado del dato desconocido", html)
        self.assertIn("enlace oficial no suministrado", html)
        self.assertNotIn("href=", html)
        self.assertNotIn("procedimiento=P1", html)
        self.assertNotRegex(html, r">\s*(?:NaN|null|undefined|None)\s*<")

    def test_all_four_classifications_are_explicit(self):
        self.assertEqual(len(Kind), 4)
        for kind in Kind:
            self.assertIn(kind.value, provenance.metadata_html([
                provenance.Metadata("Dato", "Fuente", kind),
            ]))

    def test_untrusted_and_malformed_links_are_omitted_and_safely_logged(self):
        for url in ("javascript:alert(1)", "https://sicop.go.cr.example.com/x",
                    "https://user:secret@www.sicop.go.cr/x", "//www.sicop.go.cr/x",
                    "https://www.sicop.go.cr:bad/x", "https://www.sicop.go.cr/\nfoo"):
            with self.assertLogs("data_availability", level="WARNING") as logs:
                item = provenance.Metadata("Dato", "Fuente", official_url=url)
            self.assertIsNone(item.official_url)
            self.assertNotIn(url, str(logs.output))
            self.assertNotIn("secret", str(logs.output))
            self.assertNotIn("href=", provenance.metadata_html([item]))

    def test_supplied_record_links_remain_exact_and_different_from_portals(self):
        url = "https://nexuspj.poder-judicial.go.cr/document/123"
        rows = pd.DataFrame({"numero": ["123"], "url_nexus": [url]})
        items = provenance.row_metadata("Caso", "nexus", rows, ("numero",), period="2025")
        self.assertEqual(items[0].official_url, url)
        self.assertTrue(items[0].record_link)
        self.assertIn("Abrir registro oficial", provenance.metadata_html(items))
        self.assertEqual(items[0].original_ids, (("numero", "123"),))

    def test_cgr_source_page_is_not_presented_as_an_individual_record(self):
        url = "https://cgrweb.cgr.go.cr/apex/f?p=150220:2::::::"
        rows = pd.DataFrame({"source_url": [url], "retrieval_date": ["2026-10-01"],
                             "account_code": ["5.01"]})
        info = provenance.Info("cgr_presupuesto", updated_text="2026-11-15",
                               origin="Fecha de consulta registrada en los datos (solo fecha)")
        item = provenance.row_metadata("Cuenta", "cgr_presupuesto", rows,
                                       ("account_code",), info=info, period="2025")[0]
        self.assertFalse(item.record_link)
        self.assertEqual(item.retrieved, "2026-10-01")  # this account, not the newest global cut
        self.assertIsNone(item.source_updated)
        self.assertIn("consulta general", provenance.metadata_html([item]))

    def test_missing_sicop_row_link_uses_only_the_existing_general_portal(self):
        rows = pd.DataFrame({"número de procedimiento": ["P1"], "no sicop": ["0001"],
                             "cédula proveedor": ["3-101-000001"]})
        snapshot = rows.copy(deep=True)
        item = provenance.row_metadata("Adjudicación", "adjudicatarios", rows,
                                       tuple(rows.columns), period="2025")[0]
        self.assertEqual(item.official_url, provenance.SICOP_URL)
        self.assertFalse(item.record_link)
        self.assertIn(("cédula proveedor", "3-101-000001"), item.original_ids)
        self.assertNotIn("P1", item.official_url)
        pd.testing.assert_frame_equal(rows, snapshot)

    def test_invalid_row_url_is_not_replaced_with_a_fabricated_record_url(self):
        rows = pd.DataFrame({"número de procedimiento": ["P1"], "url_oficial": ["undefined"]})
        item = provenance.row_metadata("Procedimiento", "adjudicaciones", rows)[0]
        self.assertFalse(item.record_link)
        self.assertEqual(item.official_url, provenance.SICOP_URL)

    def test_download_and_file_time_do_not_become_source_update_time(self):
        for origin, expected in (
            ("Registrada al descargar los datos", "retrieved"),
            ("Fecha del archivo, registrada al preparar el repositorio", "local_updated"),
            ("Fecha de modificación del archivo local", "local_updated"),
        ):
            item = provenance.dataset_metadata(provenance.Info(
                "adjudicaciones", updated_text="2026-11-10", origin=origin,
            ))
            self.assertEqual(getattr(item, expected), "2026-11-10")
            self.assertIsNone(item.source_updated)

    def test_derived_metrics_include_fields_scope_and_no_confirmation_of_irregularity(self):
        items = provenance.methods_for("gasto_anomalias", "2024, 2025")
        self.assertTrue(any(item.kind == Kind.CALCULATED for item in items))
        self.assertTrue(any(item.kind == Kind.INFERRED for item in items))
        self.assertTrue(all(item.fields and item.method and item.period == "2024, 2025" for item in items))
        self.assertIn("no confirmación de irregularidad", provenance.metadata_html(items))

    def test_procedure_keeps_original_trace_ids_and_own_year(self):
        from .test_procedure_detail import synthetic_tables
        from procedure_detail import build_record

        number, tables, enriched = synthetic_tables()
        tables["adjudicatarios"]["cédula proveedor"] = "3-101-000001"
        tables["adjudicaciones"]["url_oficial"] = provenance.SICOP_URL
        record = build_record(number, tables, enriched, "X", "3014042058", None)
        original = [item for item in record.provenance if item.kind == Kind.ORIGINAL]
        self.assertTrue(original)
        self.assertTrue(any(("Identificación original", "3-101-000001") in item.original_ids for item in original))
        self.assertTrue(all(item.period == "2025" for item in record.provenance))
        # A supplied URL is preserved even when identifiers come from a separate trace frame.
        award = next(item for item in record.provenance if item.label == "Adjudicaciones en firme")
        self.assertEqual(award.official_url, provenance.SICOP_URL)
        self.assertFalse(award.record_link)


class MetadataInterfaceTests(unittest.TestCase):
    def test_compact_expander_and_all_classifications_in_streamlit(self):
        app = AppTest.from_string("""
import streamlit as st
from data_provenance import Metadata, DataKind, render_metadata
render_metadata([Metadata("Campo", "SICOP", kind, method="Método verificado", period="2025")
                 for kind in DataKind])
""").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.expander[0].label, "Fuente y actualización")
        text = "\n".join(m.value for m in app.markdown)
        self.assertTrue(all(kind.value in text for kind in Kind))
        self.assertNotIn("href=", text)

    def test_view_distinguishes_coverage_from_applied_scope(self):
        import analytical_context

        info = provenance.Info("adjudicaciones", period="2020 a 2026",
                               metadata=(provenance.Metadata("Corte", "SICOP", period="2020 a 2026"),))
        with patch.object(provenance, "st") as ui, \
                patch.object(provenance, "get_context", return_value=provenance.Context({"adjudicaciones": info})), \
                patch.object(analytical_context, "get_scope", return_value=analytical_context.Scope(
                    "Municipalidad X", (2024, 2025), "2026-11-10", "SICOP",
                )):
            provenance.render("gasto_adjudicaciones")
        html = "\n".join(call.args[0] for call in ui.markdown.call_args_list)
        self.assertIn("Cobertura del corte", html)
        self.assertIn("2020 a 2026", html)
        method_table = next(call.args[0] for call in ui.markdown.call_args_list
                            if "Procedencia, transformación" in call.args[0])
        self.assertNotIn("2020 a 2026", method_table)
        self.assertIn("2024", method_table)
        self.assertIn("2025", method_table)

    def test_anomaly_panel_keeps_warning_and_classifies_the_result(self):
        from anomaly_explainer import explanation_html

        html = explanation_html([], [], metadata=(
            provenance.Metadata("Alerta", "Plataforma", Kind.CALCULATED,
                                fields=("monto_total_crc",), method="Regla existente", period="2025"),
        ))
        self.assertIn("no es una confirmación de irregularidad", html)
        self.assertIn("no dato original", html)
        self.assertIn("<summary>Fuente y actualización de esta alerta", html)
        self.assertIn("2025", html)


if __name__ == "__main__":
    unittest.main()
