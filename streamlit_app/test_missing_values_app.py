"""Verify missing-data presentation using the real application and local San Jose data."""

import ast
from html import unescape
import json
from pathlib import Path
import re
import sys
import unittest

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from . import display_values as values
from . import supplier_relationships
from .procurement_status import parse_sicop_dates
from .test_dashboard_assistant_app import APP, run_dashboard

sys.path.append(str(APP.parent))
TOKEN = re.compile(r"^(?:nan|null|undefined|none|<na>|nat|[+-]?inf(?:inity)?)$", re.I)
# NaT is a datetime sentinel; NAT also occurs inside valid supplier names.
VISIBLE_TOKEN = re.compile(r"(?<![\w-])(?:(?i:NaN|null|undefined|None|<NA>)|NaT)(?![\w-])")


class PreparedMissingAmountsTests(unittest.TestCase):
    def test_supplier_acronyms_are_not_datetime_missing_values(self):
        name = "IMPORTADORA A D NAT SOCIEDAD ANONIMA"
        self.assertIsNone(VISIBLE_TOKEN.search(name))
        self.assertEqual(values.display_text(name), name)
        for token in ("NaT", "NaN", "nan", "null", "undefined", "None"):
            self.assertIsNotNone(VISIBLE_TOKEN.search(f"Valor: {token}"))
            self.assertIsNotNone(TOKEN.fullmatch(token))

    def test_actual_preparation_keeps_missing_money_and_zero_distinct(self):
        names = {"prepare_data", "_join_unique_text"}
        nodes = [node for node in ast.parse(APP.read_text(encoding="utf-8")).body
                 if isinstance(node, ast.FunctionDef) and node.name in names]
        namespace = {
            "pd": pd, "np": np, "normalize_numeric_series": values.normalize_numeric_series,
            "supplier_relationships": supplier_relationships,
            "normalize_text_series": values.normalize_text_series, "parse_sicop_dates": parse_sicop_dates,
            "categorize_description": lambda _description: "Otra",
            "add_cgr_subaccount": lambda frame: frame,
            "reassign_other_categories": lambda frame: frame,
        }
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(APP), "exec"), namespace)
        numbers = ["missing", "zero", "unknown-fx", "api"]
        tables = {name: pd.DataFrame() for name in (
            "adjudicaciones", "contratos", "ordenes_pedido", "detalle_pliego",
            "proveedores", "adjudicatarios",
        )}
        tables["adjudicaciones"] = pd.DataFrame({
            "número de procedimiento": numbers, "fecha adj firme": ["2025-01-10"] * 4,
            "monto adjudicado api": [None, 100, None, 45],
        })
        tables["ordenes_pedido"] = pd.DataFrame({
            "número procedimiento": numbers, "monto orden pedido": [None, 0, 10, None],
            "tipo moneda": ["CRC", "CRC", "USD", "CRC"], "tipo cambio crc": [None] * 4,
        })
        snapshots = {name: frame.copy(deep=True) for name, frame in tables.items()}
        prepared, *_ = namespace["prepare_data"](tables)
        amounts = prepared.set_index("número de procedimiento")["monto_total_crc"]
        self.assertTrue(pd.isna(amounts["MISSING"]))
        self.assertTrue(pd.isna(amounts["UNKNOWN-FX"]))
        self.assertEqual(amounts["ZERO"], 0)
        self.assertEqual(amounts["API"], 45)
        for name, original in snapshots.items():
            pd.testing.assert_frame_equal(tables[name], original)

    def test_real_supplier_gaps_have_an_explicit_display_reason(self):
        path = APP.parent / "data" / "3014042058_adjudicatarios.parquet"
        awards = pd.read_parquet(path)
        gaps = awards[awards["nombre proveedor"].isna()]
        import provider_profile
        registry = provider_profile.load_registry(APP.parent / "data")
        named = provider_profile.attach(gaps, registry)
        available = gaps["cédula proveedor"].map(registry["nombre proveedor"]).notna()
        self.assertTrue(named.loc[available, "nombre proveedor"].notna().all())
        for _, row in gaps.iterrows():
            reason = (values.MissingReason.SOURCE
                      if values.normalize_scalar(row.get("cédula proveedor")) is None
                      else values.MissingReason.RELATION)
            self.assertEqual(values.display_text(row["nombre proveedor"], reason), reason.value)


class SanJoseVisibleValuesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])
        widget = next(item for item in cls.app.selectbox if item.label == "Institución")
        widget.select(next(option for option in widget.options if "3014042058" in option))
        run_dashboard(cls.app)

    def assert_visible_values(self):
        app = self.app
        self.assertFalse(app.exception, [item.message for item in app.exception])
        self.assertFalse(app.error, [item.value for item in app.error])
        for item in (*app.markdown, *app.caption, *app.metric):
            text = str(item.value)
            text = re.sub(r"<(?:script|style)\b[^>]*>.*?</(?:script|style)>", "", text, flags=re.S | re.I)
            text = unescape(re.sub(r"<[^>]*>", " ", text))
            self.assertIsNone(VISIBLE_TOKEN.search(text), text[:200])
        for widget in (*app.selectbox, *app.multiselect):
            for label in widget.options:
                for part in str(label).split(" · "):
                    self.assertIsNone(TOKEN.fullmatch(part.strip()), str(label))
        for table in app.dataframe:
            self.assertEqual(table.proto.placeholder, values.MissingReason.UNKNOWN.value)
            shown = table.value
            for column in shown:
                bad = shown[column].map(
                    lambda value: isinstance(value, str) and bool(TOKEN.fullmatch(value.strip()))
                )
                self.assertFalse(bad.any(), f"Table {column}: invalid visible cells")
        for chart in app.get("plotly_chart"):
            spec = json.loads(chart.proto.spec)

            def check_text(value):
                if isinstance(value, str):
                    self.assertIsNone(TOKEN.fullmatch(value.strip()), value)
                elif isinstance(value, (list, tuple)):
                    for child in value:
                        check_text(child)
            for trace in spec.get("data", []):
                for field in ("name", "text", "hovertext", "labels", "customdata"):
                    check_text(trace.get(field))

    def test_published_awardee_wins_in_the_actual_case_detail(self):
        number = "2025LD-000003-0015499999"
        awards = pd.read_parquet(APP.parent / "data" / "3014042058_adjudicatarios.parquet")
        contracts = pd.read_parquet(APP.parent / "data" / "3014042058_contratos.parquet")
        expected = set(awards.loc[awards["número de procedimiento"].eq(number), "cédula proveedor"].dropna())
        contractual = set(contracts.loc[contracts["nro procedimiento"].eq(number), "cédula proveedor"].dropna())
        self.assertTrue(expected)
        self.assertTrue(expected - contractual)
        self.app.text_input(key="proc_lookup_input").set_value(number)
        run_dashboard(self.app)
        try:
            self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
            supplier = next(item.value for item in self.app.markdown
                            if "Proveedor adjudicado" in item.value and "<table" in item.value)
            for identifier in expected:
                self.assertIn(identifier, supplier)
            for identifier in contractual - expected:
                self.assertNotIn(identifier, supplier)
            self.assert_visible_values()
        finally:
            self.app.button(key="procedure_back_top").click()
            run_dashboard(self.app)

    def test_principal_views_transmit_no_technical_missing_labels(self):
        views = [
            {"dashboard_active_page": nav.PAGE_SUMMARY},
            {"dashboard_active_page": nav.PAGE_SPENDING, "dashboard_gasto_page": nav.SPENDING_AWARDS},
            {"dashboard_active_page": nav.PAGE_SPENDING, "dashboard_gasto_page": nav.SPENDING_ANOMALIES},
            {"dashboard_active_page": nav.PAGE_SPENDING, "dashboard_gasto_page": nav.SPENDING_SUPPLIERS},
            {"dashboard_active_page": nav.PAGE_DURATION},
            {"dashboard_active_page": nav.PAGE_OPEN_STAGES},
            {"dashboard_active_page": nav.PAGE_BUDGET},
            {"dashboard_active_page": nav.PAGE_LEGAL_LINKS},
        ]
        for view in views:
            with self.subTest(view=view):
                run_dashboard(self.app, view)
                self.assert_visible_values()


if __name__ == "__main__":
    unittest.main()
