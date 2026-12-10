"""Regression coverage for technical missing values at actual rendering boundaries."""

import ast
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from streamlit.testing.v1 import AppTest

from . import display_values as values

APP_DIR = Path(__file__).parent
sys.path.append(str(APP_DIR))


class ScalarPresentationTests(unittest.TestCase):
    def test_missing_scalars_and_exact_tokens(self):
        for value in (np.nan, None, pd.NA, pd.NaT, "", " \xa0 ",
                      "NaN", " null ", "undefined", "NONE", "<NA>", "NaT",
                      np.inf, -np.inf, "Infinity"):
            with self.subTest(value=repr(value)):
                self.assertIsNone(values.normalize_scalar(value))
                self.assertEqual(values.display_text(value), values.MissingReason.UNKNOWN.value)

    def test_valid_numbers_zero_false_identifiers_and_supplier_names(self):
        for value, expected in ((0, "0"), (12.5, "12.5"), (False, "False"),
                                ("0000123", "0000123"), ("Proveedor S.A.", "Proveedor S.A."),
                                ("Null Solutions S.A.", "Null Solutions S.A.")):
            with self.subTest(value=value):
                self.assertEqual(values.display_text(value), expected)
        self.assertEqual(values.normalize_scalar(0), 0)
        self.assertEqual(values.format_number(0, prefix="₡"), "₡0")

    def test_context_is_explicit_not_inferred_from_absence(self):
        for reason in values.MissingReason:
            self.assertEqual(values.display_text(None, reason), reason.value)

    def test_numeric_columns_and_totals_do_not_invent_zero(self):
        cleaned = values.normalize_numeric_series(
            pd.Series([None, "undefined", "bad amount", np.inf, "0", "12.5"]), field="amount",
        )
        self.assertTrue(cleaned.iloc[:4].isna().all())
        self.assertEqual(cleaned.iloc[4], 0)
        self.assertEqual(cleaned.iloc[5], 12.5)
        self.assertTrue(pd.isna(values.sum_available(cleaned.iloc[:4])))
        self.assertEqual(values.sum_available(cleaned.iloc[[4]]), 0)

    def test_invalid_inputs_are_logged_without_raw_contents(self):
        values._warn_invalid.cache_clear()
        with self.assertLogs(values.logger, level="WARNING") as captured:
            values.display_text("undefined", field="supplier")
            values.display_text({"private": "do not log"}, field="supplier")
            values.format_number("not a number", field="amount")
        self.assertTrue(any("Invalid display input" in line for line in captured.output))
        self.assertTrue(any("queried_at" in line for line in captured.output))
        self.assertNotIn("do not log", " ".join(captured.output))
        self.assertNotIn("not a number", " ".join(captured.output))

    def test_currency_and_expediente_helpers_preserve_zero(self):
        from dashboard_presentation import fmt_crc, fmt_crc_millions
        from procedure_detail import days_text, money_text
        for invalid in (np.nan, None, pd.NA, "", "undefined", np.inf, -np.inf):
            with self.subTest(invalid=repr(invalid)):
                for formatter in (fmt_crc, fmt_crc_millions):
                    self.assertEqual(formatter(invalid), values.MissingReason.UNKNOWN.value)
                self.assertIsNone(days_text(invalid))
                self.assertIsNone(money_text(invalid))
        self.assertEqual(fmt_crc(0), "₡0")
        self.assertEqual(days_text(0), "0 días")


class BoundaryTests(unittest.TestCase):
    def test_legacy_legal_lists_normalize_each_visible_item(self):
        source = APP_DIR.parent / "observador" / "app.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        items = [None, np.nan, pd.NA, "null", "undefined", "", 0, "Ley 123"]
        expected = ", ".join([values.MissingReason.UNKNOWN.value] * 6 + ["0", "Ley 123"])
        for label in ("**Etiquetas:** ", "**Leyes citadas:** "):
            expression = next(
                node for node in ast.walk(tree)
                if isinstance(node, ast.JoinedStr) and any(
                    isinstance(part, ast.Constant) and part.value == label
                    for part in node.values
                )
            )
            code = compile(ast.Expression(body=expression), str(source), "eval")
            namespace = {"display_text": values.display_text, "d": {"tags": items}, "tags": items}
            self.assertEqual(eval(code, namespace), label + expected)
            namespace.update(d={"tags": "undefined"}, tags=["undefined"])
            self.assertEqual(eval(code, namespace), label + values.MissingReason.UNKNOWN.value)

    def test_source_normalization_does_not_stringify_missing_or_damage_ids(self):
        original = pd.DataFrame({
            "supplier": pd.Series([" null ", None, "  ACME\xa0S.A.  ", "undefined"], dtype="string"),
            "id": ["001", "002", "003", "004"], "amount": [0., np.nan, 3., 4.],
        })
        snapshot = original.copy(deep=True)
        cleaned = values.normalize_source_frame(original)
        self.assertTrue(cleaned["supplier"].iloc[[0, 1, 3]].isna().all())
        self.assertEqual(cleaned["supplier"].iloc[2], "ACME S.A.")
        pd.testing.assert_series_equal(cleaned["id"], original["id"])
        pd.testing.assert_series_equal(cleaned["amount"], original["amount"])
        pd.testing.assert_frame_equal(original, snapshot)

    def test_etl_cleaner_recognizes_nullable_string_columns(self):
        from src.transform import SICOPTransformer
        transformer = object.__new__(SICOPTransformer)
        frame = pd.DataFrame({
            "supplier": pd.Series(["null", "undefined", None, "ACME"], dtype="string"),
            "identifier": ["0001", "0002", "0003", "0004"],
        })
        cleaned = transformer.clean_strings(frame)
        self.assertTrue(cleaned["supplier"].iloc[:3].isna().all())
        self.assertEqual(cleaned["supplier"].iloc[3], "ACME")
        self.assertEqual(cleaned["identifier"].iloc[0], "0001")
        amounts = transformer.convert_numerics(pd.DataFrame({
            "monto_contrato": ["1,200", None, "undefined", "bad amount", "0", "inf"],
        }), "contratos")["monto_contrato"]
        self.assertEqual(amounts.iloc[0], 1200)
        self.assertEqual(amounts.iloc[4], 0)
        self.assertTrue(amounts.iloc[[1, 2, 3, 5]].isna().all())

    def test_human_report_normalizes_missing_values_and_keeps_real_zero(self):
        from export_reporting import generate_audit_report_text
        text = generate_audit_report_text(
            "Municipalidad", pd.DataFrame(), {"total_monto": np.nan},
            top_procedures=pd.DataFrame({
                "Número Procedimiento": ["P1", "P2"], "Monto": [np.nan, 0],
                "Proveedor": ["undefined", "Proveedor válido"],
            }),
        )
        self.assertIn(values.MissingReason.UNKNOWN.value, text)
        self.assertIn("P2 - ₡0 - Proveedor válido", text)
        self.assertNotIn("undefined", text)
        self.assertNotIn("₡nan", text)

    def test_exact_registry_fallback_never_overwrites_a_published_supplier(self):
        import provider_profile
        registry = pd.DataFrame({"nombre proveedor": ["Referencia uno", "Referencia dos"]},
                                index=["3101000001", "3101000002"])
        frame = pd.DataFrame({
            "cédula proveedor": ["3101000001", "3101000002", None],
            "nombre proveedor": [None, "Nombre publicado", None], "monto_crc": [0., 25., np.nan],
        })
        snapshot = frame.copy(deep=True)
        out = provider_profile.attach(frame, registry)
        self.assertEqual(out["nombre proveedor"].iloc[0], "Referencia uno")
        self.assertEqual(out["nombre proveedor"].iloc[1], "Nombre publicado")
        self.assertEqual(out["nombre proveedor"].iloc[2], values.MissingReason.SUPPLIER_RELATION.value)
        pd.testing.assert_series_equal(out["monto_crc"], frame["monto_crc"])
        pd.testing.assert_frame_equal(frame, snapshot)
        procedures = pd.DataFrame({
            "cedulas_prov": ["3101000001 | 3101000002", "3101000002", None],
            "proveedores": [None, "Nombre publicado", None],
        })
        named = provider_profile.resolve_procedure_names(procedures, registry)
        self.assertEqual(named["proveedores"].iloc[0], "Referencia dos | Referencia uno")
        self.assertEqual(named["proveedores"].iloc[1], "Nombre publicado")
        self.assertTrue(pd.isna(named["proveedores"].iloc[2]))

    def test_supplier_anomaly_fields_and_html_never_stringify_nulls(self):
        from anomaly_explainer import explanation_html, record_fields
        for invalid in (np.nan, None, pd.NA, "", "NaN", "null", "undefined"):
            with self.subTest(invalid=repr(invalid)):
                row = pd.Series({"proveedores": invalid, "cedulas_prov": "001", "monto": 0})
                fields = dict(record_fields(row, "monto"))
                self.assertEqual(fields["Proveedor(es)"], values.MissingReason.RELATION.value)
                self.assertEqual(fields["Monto adjudicado"], "₡0")
                html = explanation_html(list(fields.items()), [])
                for token in (">nan<", ">NaN<", ">null<", ">undefined<", ">None<", "><NA><"):
                    self.assertNotIn(token, html)

    def test_expediente_html_handles_source_gaps_and_numeric_zero(self):
        from procedure_detail import Item, items_html, table_html
        html = items_html("Datos", [Item("Proveedor", pd.NA, "SICOP"), Item("Cantidad", 0, "SICOP")])
        html += table_html("Proveedores", [{"Nombre": "undefined", "Cédula": "0001", "Monto": np.inf}])
        self.assertIn(values.MissingReason.UNKNOWN.value, html)
        self.assertIn(">0", html)
        self.assertIn("0001", html)
        self.assertNotIn("undefined", html)
        self.assertNotIn(">inf<", html)

    def test_chart_hover_gaps_do_not_format_as_nan_or_change_valid_numbers(self):
        figure = go.Figure(go.Bar(
            x=["NaN", "Proveedor S.A."], y=[0, 12],
            customdata=[[None, "0001"], [25, "0002"]],
            hovertemplate="%{x}: %{customdata[0]:,.0f} (%{customdata[1]})",
        ))
        values.sanitize_figure(figure)
        trace = figure.data[0]
        self.assertEqual(list(trace.y), [0, 12])
        self.assertEqual(trace.x[0], values.MissingReason.UNKNOWN.value)
        self.assertNotIn("%{customdata[0]", trace.hovertemplate[0])
        self.assertIn(values.MissingReason.UNKNOWN.value, trace.hovertemplate[0])
        self.assertEqual(trace.customdata[1][1], "0002")
        self.assertEqual(trace.customdata[1][0], 25)

    def test_missing_gauge_never_displays_nan_or_invents_zero(self):
        figure = go.Figure(go.Indicator(mode="number+gauge", value=np.nan))
        values.sanitize_figure(figure)
        values.sanitize_figure(figure)
        self.assertIs(figure.data[0].visible, False)
        self.assertTrue(pd.isna(figure.data[0].value))
        self.assertEqual(len(figure.layout.annotations), 1)
        self.assertEqual(figure.layout.annotations[0].text, values.MissingReason.UNKNOWN.value)

    def test_streamlit_table_transmits_readable_cells_and_retains_numeric_zero(self):
        source = f"""
import sys
sys.path.insert(0, {str(APP_DIR)!r})
import pandas as pd
import streamlit as st
from display_values import render_dataframe
frame = pd.DataFrame({{"Proveedor": ["NaN", None, "ACME"],
                       "Monto": [float("nan"), 0., 25.]}})
render_dataframe(frame, column_config={{"Monto": st.column_config.NumberColumn(format="%.2f")}},
                 on_select="rerun", selection_mode="single-row")
"""
        app = AppTest.from_string(source).run()
        self.assertFalse(app.exception)
        table = app.dataframe[0]
        self.assertEqual(table.proto.placeholder, values.MissingReason.UNKNOWN.value)
        self.assertTrue(pd.isna(table.value.iloc[0, 0]))
        self.assertTrue(pd.isna(table.value.iloc[0, 1]))
        self.assertEqual(table.value["Monto"].iloc[1], 0)
        self.assertEqual(table.value["Proveedor"].iloc[2], "ACME")

    def test_every_dashboard_table_uses_the_shared_boundary(self):
        root = APP_DIR.parent
        for relative in (
            r"streamlit_app\streamlit_app.py", r"streamlit_app\procedure_detail.py",
            r"streamlit_app\cgr_budget_view.py", "dashboard.py", "dashboard_adjudicaciones.py",
            r"observador\app.py", r"observador\explorador_sicop.py",
        ):
            tree = ast.parse((root / relative).read_text(encoding="utf-8"))
            direct = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Call)
                      and isinstance(node.func, ast.Attribute)
                      and isinstance(node.func.value, ast.Name) and node.func.value.id == "st"
                      and node.func.attr == "dataframe"]
            self.assertEqual(direct, [], relative)


if __name__ == "__main__":
    unittest.main()
