"""Procedure (expediente) detail: integrity of the record and the navigation around it."""

from pathlib import Path
import sys
import unittest

import pandas as pd
from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard

APP_DIR = Path(APP).parent
INSTITUTION = "Municipalidad de Montes de Oca (3014042053)"
INSTITUTION_ID = "3014042053"
ACCUSATORY = ("corrupción", "fraude", "culpable", "delito", "ilegal ")


def _pd():
    sys.path.append(str(APP_DIR))
    import procedure_detail
    return procedure_detail


def synthetic_tables():
    number = "2025LA-000001-0003400001"
    return number, {
        "adjudicaciones": pd.DataFrame([{
            "no sicop": "20250100001", "número de procedimiento": number, "no acto": "1",
            "fecha comunicación": "2025-03-10 10:00:00", "fecha adj firme": "2025-03-20 10:00:00",
            "permite recursos": "Si", "fecha maxima recursos": "2025-03-15 10:00:00", "desierto": "N",
            "descripción api": None, "tipo procedimiento api": None, "monto adjudicado api": 0.0,
        }]),
        "adjudicatarios": pd.DataFrame([{
            "número de procedimiento": number, "cédula proveedor": "3101000001",
            "nombre proveedor": "PROVEEDOR UNO S.A.", "monto adjudicado crc": 0.0,
        }]),
        "detalle_pliego": pd.DataFrame([{
            "número sicop": "20250100001", "fecha publicación": "2025-02-01 08:00:00",
            "número procedimiento": number, "nombre unidad compra": "Unidad X",
            "tipo procedimiento": "Licitación Abreviada", "modalidad procedimiento": "Cantidad definida",
            "descripción": "Compra\xa0de\xa0prueba", "fecha inicio recepción": "2025-02-02 08:00:00",
            "fecha cierre recepción": "2025-02-20 10:00:00", "fecha apertura": "2025-02-20 10:00:00",
        }]),
        "estados_concurso": pd.DataFrame([{
            "número procedimiento": number, "estado concurso": "Contrato",
            "fecha apertura": "2025-02-20 10:00:00",
        }]),
        "contratos": pd.DataFrame([{
            "nro contrato": "C1", "nro procedimiento": number, "fecha notificación": "2025-04-01 10:00:00",
            "vigencia contrato": "1", "unidad vigencia": "Año", "tipo modificacion": None,
            "contrato modificado": "Base",
        }]),
        "ordenes_pedido": pd.DataFrame([
            {"número procedimiento": number, "no orden pedido": "OP1", "linea orden pedido": "1"},
            {"número procedimiento": number, "no orden pedido": "OP1", "linea orden pedido": "2"},
        ]),
        "ofertas": pd.DataFrame([{"número de procedimiento": number}] * 3),
    }, pd.DataFrame([{
        "número de procedimiento": number, "descripción": "Compra de prueba", "etapa": "Completo",
        "tipo procedimiento": "Licitación Abreviada", "categoría": None,
        "fecha_adj": pd.Timestamp("2025-03-20"), "fecha_publicacion": pd.Timestamp("2025-02-01"),
        "plazo_proceso_dias": 0.0, "ventana_ofertas_dias": float("nan"), "monto_total_crc": 0.0,
    }])


class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pdm = _pd()
        cls.number, cls.tables, cls.enriched = synthetic_tables()

    def record(self, number=None, tables=None, enriched=None):
        return self.pdm.build_record(
            number or self.number, tables or self.tables,
            self.enriched if enriched is None else enriched, "Municipalidad X", INSTITUTION_ID, "2026-11-10",
        )

    def item(self, record, label):
        return next(i for section in (record.identification, record.status, record.dates, record.money)
                    for i in section if i.label == label)

    def test_zero_is_not_confused_with_missing(self):
        record = self.record()
        self.assertEqual(self.item(record, "Monto adjudicado").value, "₡0")
        self.assertEqual(self.item(record, "Monto según la adjudicación publicada").value, "₡0")
        self.assertEqual(self.item(record, "Duración del proceso").value, "0 días")
        self.assertEqual(self.item(record, "Ventana de ofertas").value, "18 días, 2 horas")
        self.assertIsNone(self.item(record, "Categoría de compra").value)

    def test_available_fields_come_from_the_sources(self):
        record = self.record()
        self.assertEqual(self.item(record, "Número de cartel SICOP").value, "20250100001")
        self.assertEqual(self.item(record, "Descripción de la compra").value, "Compra de prueba")
        self.assertEqual(self.item(record, "Fecha de publicación").value, "2025-02-01 08:00:00")
        self.assertEqual(self.item(record, "Fecha de apertura").value, "2025-02-20 10:00:00")
        self.assertEqual(self.item(record, "Adjudicación en firme").value, "2025-03-20 10:00:00")
        self.assertEqual(self.item(record, "Ofertas recibidas").value, "3")
        self.assertEqual(self.item(record, "Estado oficial del concurso").value, "Contrato")
        self.assertEqual(record.suppliers[0]["Cédula"], "3101000001")
        self.assertEqual(record.contracts[0]["Vigencia"], "1 Año")

    def test_every_item_names_its_source(self):
        record = self.record()
        for section in (record.identification, record.status, record.dates, record.money):
            for item in section:
                self.assertTrue(item.source.strip(), item.label)

    def test_fields_the_sources_do_not_have_are_listed_not_invented(self):
        record = self.record()
        self.assertEqual(set(record.missing), {"Fuente de recursos", "Documentos del expediente"})
        labels = [i.label for s in (record.identification, record.status, record.dates, record.money) for i in s]
        for absent in record.missing:
            self.assertNotIn(absent, labels)

    def test_supplier_legal_kind_comes_from_the_registry_never_from_the_name(self):
        registry = pd.DataFrame(
            {"tipo proveedor (SICOP)": ["Nacional Jurídico"]},
            index=pd.Index(["3101000001"], name="cédula proveedor"),
        )
        with_registry = self.pdm.build_record(
            self.number, self.tables, self.enriched, "X", INSTITUTION_ID, None, registry,
        )
        self.assertEqual(with_registry.suppliers[0]["Naturaleza jurídica"], "Persona jurídica nacional")
        # The synthetic name ends in "S.A."; without a registry entry nothing is deduced from it.
        without = self.record()
        self.assertEqual(without.suppliers[0]["Naturaleza jurídica"], "No identificado")

    def test_timeline_is_chronological_and_undated_events_come_last(self):
        record = self.record()
        dated = [e.when for e in record.timeline if e.when is not None]
        self.assertEqual(dated, sorted(dated))
        self.assertIsNone(record.timeline[-1].when)
        self.assertIn("Órdenes de pedido registradas: 1", record.timeline[-1].label)
        self.assertIn("no incluye la fecha", record.timeline[-1].detail)

    def test_unawarded_and_unknown_procedures(self):
        number, tables, _ = synthetic_tables()
        tables = dict(tables)
        tables["adjudicaciones"] = pd.DataFrame()
        pending = self.pdm.build_record(number, tables, pd.DataFrame(), "X", INSTITUTION_ID, None)
        self.assertEqual(pending.kind, "sin_adjudicar")
        self.assertEqual(self.item(pending, "Etapa").value, "Sin adjudicar")
        self.assertIsNone(pending.updated)
        missing = self.record("NO-EXISTE")
        self.assertFalse(missing.found)

    def test_sources_report_their_state(self):
        sources = dict(self.record().sources)
        self.assertEqual(sources["Contratos (SICOP)"], "Con registros")
        _, tables, _ = synthetic_tables()
        tables = dict(tables, contratos=pd.DataFrame(columns=["nro procedimiento"]))
        self.assertEqual(
            dict(self.record(tables=tables).sources)["Contratos (SICOP)"], "Estado del dato desconocido: tabla no cargada"
        )
        tables = dict(tables, contratos=pd.DataFrame([{"nro procedimiento": "otro"}]))
        self.assertEqual(
            dict(self.record(tables=tables).sources)["Contratos (SICOP)"],
            "Sin registros para este procedimiento",
        )

    def test_html_shows_unavailable_text_and_escapes(self):
        record = self.record()
        html = self.pdm.items_html("Fechas y duración", record.dates)
        self.assertIn("No disponible en la fuente", html)  # hitos no publicados
        self.assertIn("0 días", html)
        evil = self.pdm.Item("x", "<script>alert(1)</script>", "SICOP")
        self.assertNotIn("<script>", self.pdm.items_html("t", [evil]))
        for word in ACCUSATORY:
            self.assertNotIn(word, html.lower())

    def test_deep_link_format(self):
        self.assertEqual(
            self.pdm.deep_link(INSTITUTION_ID, self.number),
            f"?institucion={INSTITUTION_ID}&procedimiento={self.number}",
        )


class DetailNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.append(str(APP_DIR))
        cls.pdm = _pd()
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([e.message for e in cls.app.exception])
        run_dashboard(cls.app, {
            "dashboard_active_page": nav.PAGE_SPENDING, "dashboard_gasto_page": nav.SPENDING_ANOMALIES,
        })
        table = next(d.value for d in cls.app.dataframe if "Razón" in d.value.columns)
        cls.flagged = str(table.iloc[0]["Procedimiento"])

    def setUp(self):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": INSTITUTION, "years": [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        run_dashboard(self.app, {
            "dashboard_active_page": nav.PAGE_SPENDING, "dashboard_gasto_page": nav.SPENDING_ANOMALIES,
        })
        close = [b for b in self.app.button if b.key == "close_procedure_detail"]
        if close:
            close[0].click()
            run_dashboard(self.app)
        for kind in ("monto", "plazo"):
            c = [b for b in self.app.button if b.key == f"anomaly_explain_{kind}_close"]
            if c:
                c[0].click()
                run_dashboard(self.app)

    def text(self):
        return "\n".join(m.value for m in self.app.markdown)

    def detail_text(self):
        markers = ("obs-detail", "obs-explain", "obs-timeline", "obs-na")
        return "\n".join(m.value for m in self.app.markdown if any(k in m.value for k in markers))

    def clean(self):
        self.assertEqual([e.message for e in self.app.exception], [])

    def test_direct_url_opens_the_detail_with_the_right_municipality(self):
        app = AppTest.from_file(str(APP), default_timeout=180)
        app.query_params["institucion"] = INSTITUTION_ID
        app.query_params["procedimiento"] = self.flagged
        app.run()
        self.assertEqual([e.message for e in app.exception], [])
        self.assertEqual(len(app.get("dialog")), 1)
        self.assertEqual(app.session_state["dashboard_institution"], INSTITUTION)
        text = "\n".join(m.value for m in app.markdown)
        self.assertIn(self.flagged, text)
        self.assertIn("Llegó desde: enlace directo", text)
        self.assertIn("Fuente de recursos: No disponible en la fuente", text)

    def test_unknown_institution_in_url_is_ignored(self):
        app = AppTest.from_file(str(APP), default_timeout=180)
        app.query_params["institucion"] = "9999999999"
        app.run()
        self.assertEqual([e.message for e in app.exception], [])
        self.assertEqual(app.session_state["dashboard_institution"], INSTITUTION)

    def test_source_read_error_is_visible_and_never_becomes_an_offer_window(self):
        import streamlit as st
        from unittest.mock import patch

        reader = pd.read_parquet

        def fail_pliego(path, *args, **kwargs):
            if Path(path).name == "3014042058_detalle_pliego.parquet":
                raise ValueError("Parquet unreadable in source recovery regression")
            return reader(path, *args, **kwargs)

        st.cache_data.clear()
        app = AppTest.from_file(str(APP), default_timeout=180)
        app.query_params["institucion"] = "3014042058"
        app.query_params["procedimiento"] = "2020LN-000001-0015499999"
        try:
            with patch("pandas.read_parquet", side_effect=fail_pliego) as mocked_reader:
                app.run()
            self.assertTrue(any(Path(call.args[0]).name == "3014042058_detalle_pliego.parquet"
                                for call in mocked_reader.call_args_list))
            self.assertEqual([e.message for e in app.exception], [])
            self.assertTrue(any("detalle_pliego" in e.value for e in app.error))
            timeline = "\n".join(m.value for m in app.markdown if "obs-timeline" in m.value)
            self.assertIn("No se pudo consultar la información", timeline)
            self.assertIn("No calculable", timeline)
            self.assertNotIn("38 días, 19 horas", timeline)
        finally:
            st.cache_data.clear()

    def test_alert_opens_detail_and_back_returns_to_the_same_results(self):
        self.app.multiselect(key="dashboard_years").set_value([])
        self.app.button(key="anomaly_explain_monto_button").click()
        run_dashboard(self.app)
        self.app.button(key="anomaly_explain_monto_open").click()
        run_dashboard(self.app)
        self.clean()
        number = self.app.session_state["proc_lookup_input"]
        self.assertEqual(len(self.app.get("dialog")), 1)
        text = self.text()
        self.assertIn("Llegó desde: Gasto › Anomalías", text)
        self.assertRegex(text, r"Alertas: \d tipo\(s\) de alerta estadística")
        self.assertIn("Este registro fue señalado porque", text)  # explanation inside the detail
        comparison_period = self.app.session_state["_obs_analysis_bar"].period
        panels = [item.value for item in self.app.markdown if 'class="obs-explain"' in item.value]
        self.assertTrue(panels)
        self.assertTrue(all(comparison_period in panel for panel in panels))
        self.assertEqual(self.app.query_params["procedimiento"], [number])
        self.app.button(key="procedure_back_top").click()
        run_dashboard(self.app)
        self.clean()
        self.assertEqual(len(self.app.get("dialog")), 0)
        state = self.app.session_state
        self.assertEqual(state["dashboard_active_page"], nav.PAGE_SPENDING)
        self.assertEqual(state["dashboard_gasto_page"], nav.SPENDING_ANOMALIES)
        self.assertEqual(state["dashboard_institution"], INSTITUTION)
        self.assertEqual(state["proc_lookup_input"], "")
        self.assertNotIn("procedimiento", self.app.query_params)

    def test_unawarded_procedure_opens_from_its_table(self):
        run_dashboard(self.app, {
            "dashboard_active_page": nav.PAGE_OPEN_STAGES,
            "dashboard_etapas_page": "📢 Sin Adjudicar",
        })
        self.clean()
        self.app.button(key="sin_adjudicar_open").click()
        run_dashboard(self.app)
        self.clean()
        text = self.text()
        self.assertEqual(len(self.app.get("dialog")), 1)
        self.assertIn("Etapa: Sin adjudicar", text)
        self.assertIn("No aplica: aún sin adjudicación", text)
        self.assertIn("Llegó desde:", text)

    def test_detail_sections_show_availability_and_sources(self):
        self.app.text_input(key="proc_lookup_input").set_value(self.flagged)
        run_dashboard(self.app)
        self.clean()
        text = self.text()
        for fragment in (
            "Identificación", "Estado y etapa", "Fechas y duración", "Monto", "Fuente: SICOP",
            "Proveedor adjudicado", "Naturaleza jurídica", "Fecha de actualización de los datos",
            "Datos que las fuentes cargadas no incluyen",
            "Enlace directo a esta plataforma",
        ):
            self.assertIn(fragment, text)
        lowered = self.detail_text().lower()
        self.assertIn("obs-detail", lowered)
        for word in ACCUSATORY:
            self.assertNotIn(word, lowered)


if __name__ == "__main__":
    unittest.main()
