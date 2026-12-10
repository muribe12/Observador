"""Timeline regressions using real field names and immutable source snapshots."""

from importlib import import_module
import unittest

import pandas as pd

from .test_procedure_detail import _pd, synthetic_tables, APP_DIR


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.detail = _pd()
        self.model = import_module("procedure_timeline")
        self.number, self.tables, self.enriched = synthetic_tables()

    def record(self):
        for rows in self.tables.values():
            rows.attrs.setdefault("source_available", True)
        return self.detail.build_record(
            self.number, self.tables, self.enriched, "Municipalidad X", "3014042058", "2026-11-10",
        )

    def event(self, record, label):
        return next(e for e in record.timeline if e.label == label)

    def test_complete_available_sources_and_original_clock_precision(self):
        self.tables["detalle_pliego"]["fecha invitación"] = "2025-02-01 08:00:01"
        self.tables["ofertas"]["fecha presenta oferta"] = [
            "2025-02-19 08:10:00", "2025-02-20 09:30:00", "2025-02-20 09:30:00",
        ]
        record = self.record()
        self.assertEqual(record.offer_window.value, "18 días, 2 horas")
        self.assertIn("fecha inicio recepción", self.event(record, "Inicio de recepción de ofertas").source)
        firm = self.event(record, "Adjudicación en firme")
        self.assertEqual(firm.when, pd.Timestamp("2025-03-20 10:00:00"))
        notice = next(e for e in record.timeline if e.label.startswith("Contrato notificado"))
        self.assertEqual(notice.when, pd.Timestamp("2025-04-01 10:00:00"))
        self.assertEqual(self.event(record, "Última presentación de ofertas registrada").when,
                         pd.Timestamp("2025-02-20 09:30:00"))
        for label in ("Recomendación", "Adjudicación (fecha del acto)", "Firma del contrato",
                      "Inicio de ejecución", "Fin de ejecución"):
            self.assertEqual(self.event(record, label).state, self.model.DateState.MISSING)
        dated = [e.when for e in record.timeline if e.when is not None]
        self.assertEqual(dated, sorted(dated))
        self.assertEqual(record.chronology_issues, [])

    def test_missing_sentinels_never_become_zero_or_visible_technical_values(self):
        for missing in (None, float("nan"), float("inf"), "", "null", "undefined", "NaT"):
            with self.subTest(missing=missing):
                self.tables["detalle_pliego"]["fecha inicio recepción"] = missing
                record = self.record()
                self.assertIsNone(record.offer_window.value)
                event = self.event(record, "Inicio de recepción de ofertas")
                self.assertEqual(event.state, self.model.DateState.MISSING)
                html = self.detail.timeline_html(record.timeline) + self.detail.offer_window_html(record)
                self.assertNotRegex(html, r">\s*(?:NaN|null|undefined|NaT)\s*<")
                self.assertIn("No disponible en la fuente", html)

    def test_invalid_dates_are_logged_and_window_is_not_calculated(self):
        for invalid in ("2025-02-30 10:00:00", "12/31/2025 10:00:00", "not a date", 0):
            with self.subTest(invalid=invalid):
                self.tables["detalle_pliego"]["fecha cierre recepción"] = invalid
                with self.assertLogs("procedure_timeline", level="WARNING"):
                    record = self.record()
                self.assertEqual(self.event(record, "Cierre de recepción de ofertas").state,
                                 self.model.DateState.ERROR)
                self.assertIsNone(record.offer_window.value)
                self.assertEqual(record.offer_window.state, self.model.DateState.ERROR)

    def test_reversed_dates_are_preserved_sorted_warned_and_not_a_negative_window(self):
        self.tables["detalle_pliego"]["fecha cierre recepción"] = "2025-02-01 10:00:00"
        with self.assertLogs("procedure_timeline", level="WARNING"):
            record = self.record()
        self.assertIsNone(record.offer_window.value)
        self.assertTrue(record.chronology_issues)
        dated = [e.when for e in record.timeline if e.when is not None]
        self.assertEqual(dated, sorted(dated))
        self.assertEqual(self.event(record, "Cierre de recepción de ofertas").when,
                         pd.Timestamp("2025-02-01 10:00:00"))

    def test_open_procedure_pending_dates_do_not_get_invented(self):
        self.tables["estados_concurso"]["estado concurso"] = "Recepción de ofertas"
        self.tables["adjudicaciones"] = self.tables["adjudicaciones"].iloc[:0]
        self.tables["contratos"] = self.tables["contratos"].iloc[:0]
        self.enriched = self.enriched.iloc[:0]
        self.tables["detalle_pliego"]["fecha cierre recepción"] = None
        record = self.record()
        for label in ("Cierre de recepción de ofertas", "Adjudicación en firme", "Notificación de contrato"):
            self.assertEqual(self.event(record, label).state, self.model.DateState.PENDING)
            self.assertIsNone(self.event(record, label).when)
        self.assertEqual(record.offer_window.state, self.model.DateState.PENDING)
        self.assertIsNone(record.offer_window.value)

    def test_future_published_date_is_not_claimed_as_completed(self):
        self.tables["detalle_pliego"]["fecha cierre recepción"] = "2090-02-20 10:00:00"
        record = self.record()
        closing = self.event(record, "Cierre de recepción de ofertas")
        self.assertEqual(closing.state, self.model.DateState.AVAILABLE)
        self.assertIn("no certifica", closing.detail)
        self.assertNotIn("Completado", self.detail.timeline_html(record.timeline))

    def test_not_applicable_requires_explicit_source_evidence(self):
        self.tables["adjudicaciones"]["permite recursos"] = "No"
        self.tables["adjudicaciones"]["fecha maxima recursos"] = None
        self.tables["detalle_pliego"]["fecha apertura"] = "No aplica"
        record = self.record()
        self.assertEqual(self.event(record, "Fecha máxima para presentar recursos").state,
                         self.model.DateState.NOT_APPLICABLE)
        self.assertEqual(self.event(record, "Apertura de ofertas").state,
                         self.model.DateState.NOT_APPLICABLE)
        self.assertIsNone(self.event(record, "Apertura de ofertas").when)

    def test_retrieval_failure_survives_relationship_integration(self):
        self.tables["detalle_pliego"] = pd.DataFrame()
        self.tables["detalle_pliego"].attrs["retrieval_error"] = True
        record = self.record()
        self.assertEqual(self.event(record, "Inicio de recepción de ofertas").state,
                         self.model.DateState.ERROR)
        self.assertEqual(dict(record.sources)["Pliego del procedimiento (SICOP)"], "No se pudo consultar la información")
        self.assertIn("fuente alternativa", self.event(record, "Publicación del procedimiento").detail)
        self.assertIsNone(record.offer_window.value)

    def test_missing_file_is_not_treated_as_a_pending_event(self):
        self.tables["contratos"] = pd.DataFrame()
        self.tables["contratos"].attrs["source_available"] = False
        self.tables["estados_concurso"]["estado concurso"] = "En evaluación"
        self.tables["adjudicaciones"] = self.tables["adjudicaciones"].iloc[:0]
        self.enriched = self.enriched.iloc[:0]
        record = self.record()
        self.assertEqual(self.event(record, "Notificación de contrato").state, self.model.DateState.UNKNOWN)
        self.assertEqual(record.contract_status.state, self.model.DateState.UNKNOWN)

    def test_zero_duration_is_valid(self):
        self.tables["detalle_pliego"]["fecha cierre recepción"] = "2025-02-02 08:00:00"
        record = self.record()
        self.assertEqual(record.offer_window.value, "0 segundos")
        self.assertEqual(record.offer_window.state, self.model.DateState.AVAILABLE)

    def test_day_first_offsets_date_only_and_minute_precision(self):
        self.tables["detalle_pliego"]["fecha inicio recepción"] = "02/02/2025 08:00:00"
        self.tables["detalle_pliego"]["fecha cierre recepción"] = "2025-02-20T16:00:00Z"
        record = self.record()
        self.assertEqual(record.offer_window.value, "18 días, 2 horas")
        self.assertIn('datetime="2025-02-20T10:00:00-06:00"', self.detail.timeline_html(record.timeline))
        self.tables["detalle_pliego"]["fecha inicio recepción"] = "2025-02-02"
        self.tables["detalle_pliego"]["fecha cierre recepción"] = "2025-02-20"
        record = self.record()
        self.assertEqual(record.offer_window.value, "18 días entre fechas publicadas")
        self.assertIn("Hora no disponible", self.model.event_text(self.event(record, "Inicio de recepción de ofertas")))
        self.assertNotIn("00:00:00", self.model.event_text(self.event(record, "Inicio de recepción de ofertas")))
        self.tables["detalle_pliego"]["fecha inicio recepción"] = "2025-02-02 08:00"
        self.tables["detalle_pliego"]["fecha cierre recepción"] = "2025-02-02 08:15"
        self.assertEqual(self.record().offer_window.value, "≈ 15 minutos")

    def test_conflicting_source_rows_are_not_arbitrarily_combined(self):
        extra = self.tables["detalle_pliego"].copy()
        extra["fecha inicio recepción"] = "2025-02-03 08:00:00"
        self.tables["detalle_pliego"] = pd.concat([self.tables["detalle_pliego"], extra], ignore_index=True)
        with self.assertLogs("procedure_timeline", level="WARNING"):
            record = self.record()
        self.assertEqual(self.event(record, "Inicio de recepción de ofertas").state, self.model.DateState.ERROR)
        self.assertIsNone(record.offer_window.value)

    def test_compatible_duplicate_formats_keep_the_verified_clock(self):
        extra = self.tables["detalle_pliego"].copy()
        extra["fecha inicio recepción"] = "02/02/2025 08:00"
        day_only = extra.copy()
        day_only["fecha inicio recepción"] = "2025-02-02"
        self.tables["detalle_pliego"] = pd.concat(
            [self.tables["detalle_pliego"], extra, day_only], ignore_index=True,
        )
        record = self.record()
        self.assertEqual(record.offer_window.value, "18 días, 2 horas")
        self.assertEqual(self.event(record, "Inicio de recepción de ofertas").precision, "second")

    def test_duplicate_contract_lines_do_not_hide_versions_or_repeat_notices(self):
        first = self.tables["contratos"].copy()
        second = first.copy()
        second["secuencia"] = "2"
        second["fecha notificación"] = "2025-04-02 11:30:00"
        self.tables["contratos"] = pd.concat([first, first, second, second], ignore_index=True)
        record = self.record()
        notices = [e for e in record.timeline if e.label.startswith("Contrato notificado")]
        self.assertEqual(len(notices), 2)
        self.assertEqual(notices[-1].when, pd.Timestamp("2025-04-02 11:30:00"))
        self.assertIn("versión 2", notices[-1].label)

    def test_html_has_semantic_groups_machine_dates_sources_and_safe_text(self):
        record = self.record()
        html = self.detail.timeline_html(record.timeline)
        self.assertIn("<ol", html)
        self.assertIn("<ul", html)
        self.assertIn("<time datetime=", html)
        self.assertIn("Hitos sin fecha verificable", html)
        self.assertIn("Desde el hito anterior con fecha", html)
        evil = self.model.Event(None, "<script>bad</script>", "<script>source</script>")
        self.assertNotIn("<script>", self.detail.timeline_html([evil]))
        self.assertIn('aria-label="Ventana de recepción de ofertas"', self.detail.offer_window_html(record))

    def test_real_san_jose_sources_match_displayed_window_without_source_mutation(self):
        tables = {
            name: pd.read_parquet(APP_DIR / "data" / f"3014042058_{name}.parquet")
            for name in ("detalle_pliego", "adjudicaciones", "contratos", "ofertas", "estados_concurso",
                         "ordenes_pedido", "adjudicatarios")
        }
        pliego = tables["detalle_pliego"]
        row = pliego.iloc[0]
        number = str(row["número procedimiento"])
        before = pliego.copy(deep=True)
        record = self.detail.build_record(number, tables, pd.DataFrame(), "San José", "3014042058", None)
        delta = pd.Timestamp(row["fecha cierre recepción"]) - pd.Timestamp(row["fecha inicio recepción"])
        self.assertEqual(record.offer_window.value, self.model.duration_text(delta.total_seconds()))
        self.assertEqual(self.event(record, "Inicio de recepción de ofertas").when,
                         pd.Timestamp(row["fecha inicio recepción"]))
        pd.testing.assert_frame_equal(before, pliego)


if __name__ == "__main__":
    unittest.main()
