"""Data provenance: manifest dates, per-view source blocks, recorded differences and the notice."""

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from datetime import datetime

import pandas as pd
from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard

APP_DIR = Path(APP).parent
DATA_DIR = APP_DIR / "data"
INSTITUTION = "Municipalidad de Montes de Oca (3014042053)"
CEDULA = "3014042053"
GLOSSARY = "📖 Glosario"


def _mods():
    sys.path.append(str(APP_DIR))
    import data_manifest
    import data_provenance
    return data_manifest, data_provenance


class ManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dm, _ = _mods()

    def test_stamp_records_a_timezone_aware_time_and_is_read_back(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = Path(folder) / "x.parquet"
            path.write_bytes(b"1")
            moment = datetime(2026, 11, 10, 15, 30, tzinfo=self.dm.COSTA_RICA)
            self.dm.stamp(path, when=moment)
            when, method = self.dm.updated(Path(folder), "x.parquet")
            self.assertEqual(when, moment)
            self.assertEqual(method, self.dm.METHOD_DOWNLOAD)
            content = json.loads((Path(folder) / self.dm.MANIFEST_FILE).read_text(encoding="utf-8"))
            self.assertTrue(content["x.parquet"]["updated_at"].endswith("-06:00"))

    def test_without_an_entry_the_file_time_is_used_and_labelled(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            (Path(folder) / "y.csv").write_text("a", encoding="utf-8")
            when, method = self.dm.updated(Path(folder), "y.csv")
            self.assertIsNotNone(when)
            self.assertEqual(method, self.dm.METHOD_FILE_TIME)
            self.assertEqual(self.dm.updated(Path(folder), "missing.csv"), (None, None))

    def test_seed_only_adds_missing_files_and_stamp_never_raises(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            (Path(folder) / "a.csv").write_text("a", encoding="utf-8")
            (Path(folder) / "b.csv").write_text("b", encoding="utf-8")
            self.dm.stamp(Path(folder) / "a.csv")
            self.assertEqual(self.dm.seed_from_file_times(Path(folder)), ["b.csv"])
            self.assertEqual(self.dm.load(Path(folder))["b.csv"]["method"], self.dm.METHOD_SNAPSHOT)
            self.dm.stamp(Path(folder) / "no-such-dir" / "z.csv")  # must not raise

    def test_repository_manifest_covers_the_data_files(self):
        manifest = self.dm.load(DATA_DIR)
        files = [p.name for p in DATA_DIR.iterdir() if p.is_file() and p.suffix in {".parquet", ".csv"}]
        self.assertTrue(files)
        self.assertEqual([name for name in files if name not in manifest], [])


class InfoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dm, cls.dp = _mods()

    def build(self, tables, cgr=None):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            data = Path(folder)
            for name in ("adjudicaciones", "ordenes_pedido"):
                (data / f"{CEDULA}_{name}.parquet").write_bytes(b"1")
            self.dm.stamp(data / f"{CEDULA}_adjudicaciones.parquet",
                          when=datetime(2026, 11, 10, 15, 0, tzinfo=self.dm.COSTA_RICA))
            self.dm.stamp(data / f"{CEDULA}_ordenes_pedido.parquet",
                          when=datetime(2026, 6, 15, 10, 0, tzinfo=self.dm.COSTA_RICA))
            return self.dp.build_infos(
                CEDULA, data, tables, pd.Series(["2024-03-01", "2025-07-09"]), cgr_rows=cgr,
            )

    def test_dates_and_periods_are_derived_not_typed(self):
        tables = {
            "adjudicaciones": pd.DataFrame({"a": [1, 2]}),
            "ordenes_pedido": pd.DataFrame({"a": [1]}),
            "detalle_pliego": pd.DataFrame({"fecha publicación": ["2025-01-02 08:00:00", "2025-03-04 08:00:00"]}),
            "contratos": pd.DataFrame(),
        }
        infos = self.build(tables)
        self.assertEqual(infos["adjudicaciones"].updated_text, "10/11/2026 15:00 (hora de Costa Rica)")
        self.assertEqual(infos["adjudicaciones"].period, "01/03/2024 a 09/07/2025")
        self.assertEqual(infos["adjudicaciones"].records, 2)
        self.assertEqual(infos["ordenes_pedido"].updated_text, "15/06/2026 10:00 (hora de Costa Rica)")
        self.assertIsNone(infos["ordenes_pedido"].period)  # the source has no dates: say so, do not invent
        self.assertEqual(infos["detalle_pliego"].period, "02/01/2025 a 04/03/2025")
        self.assertFalse(infos["contratos"].loaded)
        self.assertEqual(infos["sinalevi"].updated_text, "Estado del dato desconocido")

    def test_freshness_shows_the_oldest_and_the_newest_dataset(self):
        infos = self.build({"adjudicaciones": pd.DataFrame({"a": [1]}), "ordenes_pedido": pd.DataFrame({"a": [1]})})
        text = self.dp.freshness_text(infos, ("adjudicaciones", "ordenes_pedido"))
        self.assertIn("15/06/2026 (la más antigua)", text)
        self.assertIn("10/11/2026 15:00", text)
        self.assertEqual(self.dp.freshness_text(infos, ("referencias",)), "Estado del dato desconocido")

    def test_cgr_uses_its_own_retrieval_dates_and_flags_the_partial_year(self):
        cgr = pd.DataFrame({
            "fiscal_year": [2025, 2026], "retrieval_date": ["2026-09-28", "2026-11-10"],
            "period_status": ["completed_year", "current_year_to_date"],
        })
        info = self.build({}, cgr)["cgr_presupuesto"]
        self.assertEqual(info.updated_text, "10/11/2026")
        self.assertIn("consultas del 28/09/2026 al 10/11/2026", info.origin)
        self.assertEqual(info.period, "años fiscales 2025 a 2026 (parcial: 2026)")

    def test_no_update_date_is_hardcoded_in_the_module(self):
        source = (APP_DIR / "data_provenance.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\b20\d\d-\d\d-\d\d\b|\b\d\d/\d\d/20\d\d\b", source))


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dm, cls.dp = _mods()

    def test_notice_states_the_required_points(self):
        text = self.dp.NOTICE
        for fragment in ("instrumento de consulta y aproximación", "no sustituye el expediente oficial",
                         "SICOP", "Contraloría General de la República", "expedientes oficiales de cada municipalidad"):
            self.assertIn(fragment, text)

    def test_every_view_uses_catalogued_datasets_with_a_source(self):
        for view, keys in self.dp.VIEWS.items():
            for key in keys:
                self.assertIn(key, self.dp.DATASETS, f"{view}: {key}")
        for dataset in self.dp.DATASETS.values():
            self.assertTrue(dataset.source.strip())
            self.assertTrue(dataset.date_column or dataset.no_period or dataset.key == "adjudicaciones"
                            or dataset.key == "cgr_presupuesto", dataset.key)

    def test_every_main_view_renders_the_block(self):
        source = (APP_DIR / "streamlit_app.py").read_text(encoding="utf-8") + (
            APP_DIR / "procedure_detail.py").read_text(encoding="utf-8")
        used = set(re.findall(r'data_provenance\.render\("([a-z_]+)"', source))
        self.assertEqual(used - set(self.dp.VIEWS), set())
        for view in ("resumen", "presupuesto", "gasto_adjudicaciones", "gasto_anomalias", "gasto_proveedores",
                     "gasto_oferentes", "gasto_sin_contrato", "marco", "duracion", "etapas", "legal",
                     "detalle", "todas"):
            self.assertIn(view, used)


class FindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.dp = _mods()

    def test_amount_discrepancy_lists_both_sources_and_does_not_choose(self):
        frame = pd.DataFrame({
            "monto adjudicado api": [100.0, 200.0, 300.0, 0.0],
            "monto_total_crc": [100.0, 250.0, 350.0, 50.0],
        })
        finding = self.dp.amount_discrepancy(frame)
        self.assertIn("2 de 3 procedimientos", finding.detail)
        values = dict(finding.values)
        self.assertEqual(values["SICOP · órdenes de pedido"], "₡600")
        self.assertEqual(values["SICOP · adjudicación publicada"], "₡500")
        self.assertIn("No se determina cuál cifra es la correcta", finding.note)
        self.assertIsNone(self.dp.amount_discrepancy(frame.iloc[:1]))

    def test_provider_and_registry_findings(self):
        gap = self.dp.provider_amount_gap(3, 10)
        self.assertIn("3 de 10 procedimientos", gap.detail)
        self.assertIsNone(self.dp.provider_amount_gap(0, 10))
        quality = self.dp.registry_gap(5, 50, "15/06/2026")
        self.assertEqual(quality.kind, "calidad")
        self.assertIn("5 de 50 proveedores", quality.detail)
        self.assertIn("15/06/2026", quality.detail)


class ProvenanceAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dm, cls.dp = _mods()
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([e.message for e in cls.app.exception])

    def use(self, page, **extra):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": INSTITUTION, "years": [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        run_dashboard(self.app, {"dashboard_active_page": page, **extra})
        self.assertEqual([e.message for e in self.app.exception], [])

    def text(self):
        return "\n".join(m.value for m in self.app.markdown)

    def test_every_view_shows_sources_date_notice_and_expandable_detail(self):
        views = [
            (nav.PAGE_SUMMARY, {}), (nav.PAGE_BUDGET, {}), (nav.PAGE_LEGAL_CONTEXT, {}),
            (nav.PAGE_DURATION, {}), (nav.PAGE_OPEN_STAGES, {}), (nav.PAGE_LEGAL_LINKS, {}), (GLOSSARY, {}),
        ] + [(nav.PAGE_SPENDING, {"dashboard_gasto_page": view}) for view in (
            nav.SPENDING_AWARDS, nav.SPENDING_ANOMALIES, nav.SPENDING_SUPPLIERS)]
        for page, extra in views:
            with self.subTest(page=page, extra=extra):
                self.use(page, **extra)
                text = self.text()
                self.assertIn('class="obs-prov"', text)
                self.assertIn("<strong>Fuentes:</strong>", text)
                self.assertIn("<strong>Consulta / corte local:</strong>", text)
                self.assertIn("no sustituye el expediente oficial", text)
                self.assertTrue(any(e.label.startswith("Fuente y actualización") for e in self.app.expander))
                self.assertIn("Nota metodológica", text)

    def test_dates_shown_come_from_the_manifest(self):
        self.use(nav.PAGE_SUMMARY)
        manifest = self.dm.load(DATA_DIR)
        for name in ("adjudicaciones", "ordenes_pedido", "detalle_pliego"):
            moment = datetime.fromisoformat(manifest[f"{CEDULA}_{name}.parquet"]["updated_at"])
            self.assertIn(f"{moment:%d/%m/%Y %H:%M} (hora de Costa Rica)", self.text(), name)

    def test_periods_and_per_source_dates_differ_where_the_data_differs(self):
        self.use(nav.PAGE_SUMMARY)
        text = self.text()
        self.assertIn("Las fuentes cargadas no incluyen la fecha de las órdenes de pedido.", text)
        self.assertIn("la más antigua", text)

    def test_recorded_differences_show_both_sources(self):
        self.use(nav.PAGE_SUMMARY)
        text = self.text()
        if "Monto: órdenes de pedido frente a la adjudicación publicada" in text:
            self.assertIn("SICOP · órdenes de pedido", text)
            self.assertIn("SICOP · adjudicación publicada", text)
            self.assertIn("No se determina cuál cifra es la correcta", text)
        self.assertIn("Diferencias registradas entre fuentes", text)

    def test_supplier_view_reports_the_registry_gap(self):
        self.use(nav.PAGE_SPENDING, dashboard_gasto_page=nav.SPENDING_SUPPLIERS)
        self.assertIn("no figuran en el registro de proveedores", self.text())

    def test_glossary_lists_every_catalogued_source_with_links(self):
        self.use(GLOSSARY)
        text = self.text()
        for dataset in self.dp.DATASETS.values():
            self.assertIn(dataset.label, text)
        self.assertIn('href="https://nexuspj.poder-judicial.go.cr"', text)

    def test_sidebar_summary_and_status_badge_use_the_same_dates(self):
        self.use(nav.PAGE_SUMMARY)
        self.assertIn("Datos SICOP actualizados entre el", self.text())
        sidebar = "\n".join(m.value for m in self.app.sidebar.markdown)
        self.assertIn("Adjudicaciones en firme", sidebar)
        self.assertIn("Actualización:", sidebar)

    def test_leon_cortes_reports_missing_tables_instead_of_inventing_dates(self):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": "Municipalidad de León Cortés (3014042052)", "years": [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        run_dashboard(self.app, {"dashboard_active_page": nav.PAGE_DURATION})
        self.assertEqual([e.message for e in self.app.exception], [])
        text = self.text()
        self.assertIn("Archivo no cargado", text)
        self.assertIn("el archivo no está cargado", text)


if __name__ == "__main__":
    unittest.main()
