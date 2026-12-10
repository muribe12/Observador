"""Regression coverage limited to the assessment's implemented High findings."""

import ast
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest
import streamlit as st

APP = Path(__file__).with_name("streamlit_app.py")
sys.path.append(str(APP.parent))

from dashboard_presentation import LEGAL_COLUMNS, fmt_crc, fmt_crc_millions, load_legal_sources
from drill_through import extract_procedure_details
from export_reporting import generate_audit_report_text
from timeline_analysis import calculate_cycle_times
from streamlit_app.test_dashboard_assistant_app import run_dashboard


class HighPriorityHelperTests(unittest.TestCase):
    def test_lookup_raw_and_normalized_keys_preserve_records(self):
        adj = pd.DataFrame({"número de procedimiento": ["P1"], "fecha_adj": [pd.Timestamp("2025-01-10")]})
        for key in ("nro procedimiento", "número procedimiento", "número de procedimiento"):
            contracts = pd.DataFrame({key: ["P1", "P2"], "id": [1, 2]})
            original = contracts.copy(deep=True)
            details = extract_procedure_details(
                "P1", adj, contracts, pd.DataFrame({"número procedimiento": ["P1"]}),
                pd.DataFrame({"número procedimiento": ["P1"]}),
            )
            self.assertTrue(details["found"])
            self.assertEqual(details["contratos"], [{key: "P1", "id": 1}])
            self.assertEqual(details["status"], "✅ Completo")
            pd.testing.assert_frame_equal(contracts, original)
        self.assertFalse(extract_procedure_details("UNKNOWN", adj)["found"])

    def test_lookup_missing_and_incompatible_sources_are_not_no_match(self):
        adj = pd.DataFrame({"número de procedimiento": ["P1"]})
        missing = extract_procedure_details("P1", adj)
        self.assertEqual(missing["sources"]["Contratos"], "No disponible")
        self.assertIn("no determinado", missing["status"])
        with self.assertLogs("drill_through", level="ERROR"):
            invalid = extract_procedure_details("P1", adj, pd.DataFrame({"wrong": [1]}))
        self.assertIn("Esquema no compatible", invalid["sources"]["Contratos"])
        with self.assertRaises(ValueError):
            extract_procedure_details("P1", pd.DataFrame())

    def test_export_reuses_results_and_preserves_zero(self):
        text = generate_audit_report_text(
            "Fixture", pd.DataFrame({"value": [10, 20]}),
            {"n_total": 2, "total_monto": 30, "anomaly_count": 1, "anomaly_pct": 50.0},
            concentration=0.0,
            top_procedures=pd.DataFrame(
                {"Número Procedimiento": ["P1"], "Monto": [30], "Proveedor": ["Supplier"]},
                index=[42],
            ),
            reporting_context={"FILTROS Y PERIODO": "2025; categoría A"},
        )
        self.assertIn("Procedimientos Anómalos: 1 (50.0%)", text)
        self.assertIn("1. P1 - ₡30 - Supplier", text)
        self.assertIn("Top 10 Proveedores): 0.0%", text)
        self.assertIn("FILTROS Y PERIODO: 2025; categoría A", text)

    def test_export_unavailable_and_invalid_shape(self):
        text = generate_audit_report_text("Fixture", pd.DataFrame(), {})
        self.assertIn("Procedimientos Anómalos: No evaluado o no disponible", text)
        self.assertNotIn("Procedimientos Anómalos: 0", text)
        with self.assertRaises(ValueError):
            generate_audit_report_text(
                "Fixture", pd.DataFrame(), {},
                top_procedures=pd.DataFrame({"wrong": ["P1"]}),
            )
        legacy = generate_audit_report_text(
            "Fixture", pd.DataFrame({"value": [1, 2]}), {}, anomalies=pd.DataFrame({"value": [1]}),
        )
        self.assertIn("Procedimientos Anómalos: 1 (50.0%)", legacy)

    def test_zero_and_missing_currency(self):
        for formatter in (fmt_crc, fmt_crc_millions):
            self.assertEqual(formatter(0), "₡0")
            for value in (None, float("nan"), pd.NA):
                self.assertEqual(formatter(value), "Estado del dato desconocido")
        self.assertEqual(fmt_crc_millions(2_000_000), "₡2.0M")

    def test_legal_failure_is_explicit_and_schemas_remain_renderable(self):
        with patch("dashboard_presentation.pd.read_csv", side_effect=FileNotFoundError("private path")):
            with self.assertLogs("dashboard_presentation", level="ERROR") as logged:
                laws, cases, audit, error = load_legal_sources(Path("."), "cases.csv", "I1")
        self.assertIn("no disponibles", error)
        self.assertNotIn("private path", error + " ".join(logged.output))
        for frame, columns in zip((laws, cases, audit), LEGAL_COLUMNS):
            self.assertTrue(frame.empty)
            self.assertTrue(set(columns).issubset(frame.columns))

    def test_legal_success_and_malformed_schema(self):
        frames = [pd.DataFrame(columns=columns) for columns in LEGAL_COLUMNS]
        with patch("dashboard_presentation.pd.read_csv", side_effect=frames):
            *_, error = load_legal_sources(Path("."), "cases.csv", "I1")
        self.assertIsNone(error)
        with patch("dashboard_presentation.pd.read_csv", return_value=pd.DataFrame({"wrong": []})):
            with self.assertLogs("dashboard_presentation", level="ERROR"):
                *_, error = load_legal_sources(Path("."), "cases.csv", "I1")
        self.assertIsNotNone(error)

    def test_existing_cycle_endpoint_is_contract_not_order(self):
        cycles = calculate_cycle_times(
            pd.DataFrame({"número de procedimiento": ["P1"], "fecha adj firme": ["2025-01-11"]}),
            pd.DataFrame({"nro procedimiento": ["P1"], "fecha notificación": ["2025-01-21"]}),
            pd.DataFrame({"número procedimiento": ["P1"], "no orden pedido": ["O1"]}),
            pd.DataFrame({
                "número procedimiento": ["P1"], "fecha publicación": ["2025-01-01"],
                "tipo procedimiento": ["Directa"],
            }),
        )
        self.assertEqual(cycles.iloc[0]["dias_total"], 20)
        self.assertTrue(cycles["fecha_orden_pedido"].isna().all())
        source = APP.read_text(encoding="utf-8")
        self.assertIn("Días (Pliego → Notificación de Contrato)", source)
        self.assertNotIn("Línea roja = plazo máximo legal", source)

    def test_muted_token_contrast_and_constant_language_script(self):
        source = APP.read_text(encoding="utf-8")
        foreground = re.search(r"--obs-muted: #(\w{6});", source)[1]

        def luminance(color):
            rgb = [int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
            return sum(c * v for c, v in zip((.2126, .7152, .0722), linear))

        for background in ("FFFFFF", "F5F5FA", "EFEDFF"):
            a, b = luminance(foreground), luminance(background)
            self.assertGreaterEqual((max(a, b) + .05) / (min(a, b) + .05), 4.5)
        tree = ast.parse(source)
        html_call = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "html" and node.args
            and isinstance(node.args[0], ast.Constant)
            and 'document.documentElement.lang = "es"' in str(node.args[0].value)
        )
        self.assertTrue(next(k.value.value for k in html_call.keywords if k.arg == "unsafe_allow_javascript"))

    def test_insufficient_sample_uses_actual_preparation_and_card(self):
        tree = ast.parse(APP.read_text(encoding="utf-8"))
        start = next(i for i, n in enumerate(tree.body) if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == "summary_with_amounts" for t in n.targets))
        stop = next(i for i, n in enumerate(tree.body) if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "summary_top10_share" for t in n.targets))
        card = next(n for n in ast.walk(tree) if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Attribute) and n.func.attr == "metric"
                    and isinstance(n.func.value, ast.Name) and n.func.value.id == "ek2")
        preparation = ast.unparse(ast.Module(body=tree.body[start:stop], type_ignores=[]))
        for count in (0, 3, 10):
            script = (
                "import pandas as pd\nimport streamlit as st\nimport help_ui\n"
                f"proc_summary = pd.DataFrame({{'monto_total_crc':[10]*{count}, "
                f"'tipo procedimiento':['Directa']*{count}}})\n"
                + preparation + "\nek2 = st\n" + ast.unparse(card)
            )
            app = AppTest.from_string(script).run()
            self.assertEqual(list(app.exception), [])
            self.assertEqual(app.metric[0].value, "No evaluado" if count < 10 else "0")


class HighPriorityDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = AppTest.from_file(str(APP), default_timeout=120).run()
        if cls.app.exception:
            raise AssertionError([e.message for e in cls.app.exception])

    def test_lookup_and_return_to_overview(self):
        adj = pd.read_parquet(APP.parent / "data" / "3014042053_adjudicaciones.parquet")
        number = adj["número de procedimiento"].dropna().iloc[0]
        self.app.text_input(key="proc_lookup_input").set_value(number)
        run_dashboard(self.app)
        self.assertEqual([e.message for e in self.app.exception], [])
        self.assertTrue(any("Detalles de Procedimiento" in m.value for m in self.app.markdown))
        self.app.text_input(key="proc_lookup_input").set_value("UNKNOWN_PROCEDURE")
        run_dashboard(self.app)
        self.assertEqual([e.message for e in self.app.exception], [])
        self.assertTrue(any("No se encontró procedimiento" in e.value for e in self.app.error))
        self.app.text_input(key="proc_lookup_input").set_value("")
        run_dashboard(self.app)

    def test_legal_failure_and_retry_keep_dashboard_available(self):
        read_csv = pd.read_csv

        def fail_legal(path, *args, **kwargs):
            if Path(path).name == "sinalevi_sample.csv":
                raise FileNotFoundError("sensitive path must not reach UI")
            return read_csv(path, *args, **kwargs)

        st.cache_data.clear()
        with patch("dashboard_presentation.pd.read_csv", side_effect=fail_legal):
            with self.assertLogs("dashboard_presentation", level="ERROR"):
                run_dashboard(self.app)
        self.assertEqual([e.message for e in self.app.exception], [])
        self.assertEqual(next(m.value for m in self.app.metric if m.label == "⚖️ Legal"), "N/D")
        self.assertTrue(any("Fuentes legales no disponibles" in e.value for e in self.app.error))
        self.assertFalse(any("sensitive path" in e.value for e in self.app.error))
        self.app.button(key="retry_legal_sources").click()
        run_dashboard(self.app)
        self.assertEqual([e.message for e in self.app.exception], [])
        self.assertNotEqual(next(m.value for m in self.app.metric if m.label == "⚖️ Legal"), "N/D")

    def test_filtered_export_matches_cards_and_scope(self):
        years = next(w for w in self.app.multiselect if w.label == "Año(s)")
        years.set_value([2025])
        with patch("export_reporting.generate_audit_report_text", wraps=generate_audit_report_text) as exported:
            run_dashboard(self.app)
        self.assertEqual([e.message for e in self.app.exception], [])
        arguments = exported.call_args.kwargs
        metrics = {m.label: m.value for m in self.app.metric}
        self.assertEqual(metrics["💰 Gasto"], fmt_crc_millions(arguments["kpis"]["total_monto"]))
        self.assertEqual(metrics["🚨 Anomalías"], f"{arguments['kpis']['anomaly_count']:,}")
        report = generate_audit_report_text(**arguments)
        self.assertIn("Años SICOP: 2025", report)
        self.assertTrue({"Número Procedimiento", "Monto", "Proveedor"}.issubset(arguments["top_procedures"].columns))
        captions = "\n".join(c.value for c in self.app.caption)
        self.assertIn("No aplican los filtros principales de año", captions)
        self.assertIn("Denominador:", captions)
        self.assertIn("alcance", captions.lower())


if __name__ == "__main__":
    unittest.main()
