"""Explicit criteria, traceability and non-misleading relationship states."""

from importlib import import_module
import sys
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from .test_dashboard_assistant_app import APP, run_dashboard

sys.path.append(str(APP.parent))
query = import_module("drill_through")
view = import_module("related_procedures_view")
A, B, C = "3101000001", "3101000002", "3101000003"
PROC = "número de procedimiento"


def fixture():
    return pd.DataFrame({
        PROC: ["P1", "P2", "P3", "P4"],
        "cedulas_prov": [A, "3-101-000001", B, C],
        "proveedores": ["ACME.*", "Nombre diferente", "ACME.*", "Otro"],
        "categoría": ["Obras", "Bienes", "Obras", "Servicios"],
        "tipo procedimiento": ["LA", "LD", "LD", "LA"],
        "Razón": ["A", "B", "B", "A"],
        "monto_total_crc": [0, 20, 30, 40],
        "fecha_adj": pd.to_datetime(["2024-01-01", "2025-02-01", "2020-01-01", "2025-03-01"]),
        "fuente relación": ["adjudicatarios"] * 4,
    }, index=[3, 5, 7, 9])


class CriteriaTests(unittest.TestCase):
    def test_provider_is_exact_normalized_identification_not_name_type_or_alert(self):
        original = fixture()
        before = original.copy(deep=True)
        result = query.related_procedure_result(" P1 ", original)
        self.assertEqual(result.state, query.RelatedState.AVAILABLE)
        self.assertEqual(result.rows[PROC].tolist(), ["P2"])
        self.assertEqual(result.rows["Identificación jurídica compartida"].tolist(), [A])
        self.assertIn(A, result.rows.iloc[0]["Razón de la relación"])
        self.assertIn("cedulas_prov", result.explanation)
        pd.testing.assert_frame_equal(original, before)

    def test_category_is_exact_and_does_not_require_same_type_or_similar_alert(self):
        result = query.related_procedure_result("P1", fixture(), "category")
        self.assertEqual(result.rows[PROC].tolist(), ["P3"])
        self.assertIn("Obras", result.rows.iloc[0]["Razón de la relación"])
        self.assertIn("clasificación automática", result.rows.iloc[0]["Razón de la relación"])

    def test_actual_global_filter_difference_is_preserved(self):
        self.assertEqual(query.related_procedure_result("P1", fixture(), allowed_procedures={"P4"}).state,
                         query.RelatedState.EMPTY)
        self.assertEqual(query.related_procedure_result("P1", fixture(), "category").rows[PROC].tolist(),
                         ["P3"])
        self.assertEqual(query.related_procedure_result("P1", fixture(), allowed_procedures={" P2 "}).rows[PROC].tolist(),
                         ["P2"])

    def test_multiple_providers_and_duplicate_lines_preserve_every_shared_id(self):
        frame = pd.DataFrame({
            PROC: ["P1", " P1 ", " P2 ", "P2", "P2", "P3"],
            "cedulas_prov": [A, B, A, B, B, C],
        })
        result = query.related_procedure_result("P1", frame)
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows.iloc[0]["Identificación jurídica compartida"], f"{A}, {B}")

    def test_unknown_reference_and_missing_procedure_key_are_not_zero(self):
        self.assertEqual(query.related_procedure_result("NO-EXISTE", fixture()).state,
                         query.RelatedState.INSUFFICIENT)
        with self.assertLogs("drill_through", level="ERROR"):
            self.assertEqual(query.related_procedure_result("P1", fixture().drop(columns=PROC)).state,
                             query.RelatedState.ERROR)

    def test_supplier_without_any_identification_is_not_a_successful_empty_search(self):
        for missing in (None, float("nan"), "", "null", "undefined", "123"):
            frame = fixture()
            frame.loc[3, "cedulas_prov"] = missing
            frame.loc[3, "proveedores"] = None
            with self.subTest(value=missing):
                result = query.related_procedure_result("P1", frame)
                self.assertEqual(result.state, query.RelatedState.UNIDENTIFIED)
                self.assertNotEqual(result.state, query.RelatedState.EMPTY)

    def test_supplier_name_without_legal_identification_is_insufficient(self):
        frame = fixture()
        frame.loc[3, "cedulas_prov"] = None
        self.assertEqual(query.related_procedure_result("P1", frame).state, query.RelatedState.INSUFFICIENT)
        with self.assertLogs("drill_through", level="WARNING"):
            self.assertEqual(query.related_procedure_result("P1", frame.drop(columns="cedulas_prov")).state,
                             query.RelatedState.INSUFFICIENT)

    def test_missing_conflicting_or_invalid_category_never_relates_unknowns(self):
        for missing in (None, float("nan"), "", "undefined", 42):
            frame = fixture().astype({"categoría": "object"})
            frame.loc[3, "categoría"] = missing
            self.assertEqual(query.related_procedure_result("P1", frame, "category").state,
                             query.RelatedState.INSUFFICIENT)
        frame = pd.concat([fixture(), fixture().assign(categoría="Servicios")])
        with self.assertLogs("drill_through", level="WARNING"):
            self.assertEqual(query.related_procedure_result("P1", frame, "category").state,
                             query.RelatedState.INSUFFICIENT)

    def test_successfully_queried_unique_reference_can_have_no_matches(self):
        for criterion in ("provider", "category"):
            result = query.related_procedure_result("P4", fixture(), criterion)
            self.assertEqual(result.state, query.RelatedState.EMPTY)

    def test_failed_source_and_unsupported_criteria_are_explicit(self):
        frame = fixture()
        frame.attrs["retrieval_error"] = True
        with self.assertLogs("drill_through", level="ERROR"):
            self.assertEqual(query.related_procedure_result("P1", frame).state, query.RelatedState.ERROR)
        for unsupported in ("institution", "type", "alerts"):
            with self.assertLogs("drill_through", level="ERROR"), self.assertRaises(ValueError):
                query.related_procedure_result("P1", fixture(), unsupported)

    def test_leading_zero_identifications_are_not_coerced_to_numbers(self):
        frame = pd.DataFrame({PROC: ["P1", "P2", "P3"],
                              "cedulas_prov": ["0101000001", "01-01-000001", "101000001"]})
        self.assertEqual(query.related_procedure_result("P1", frame).rows[PROC].tolist(), ["P2"])


class PresentationTests(unittest.TestCase):
    def test_available_groups_show_reason_in_preview_and_complete_download(self):
        for criterion, expected in (("provider", "identificación jurídica"), ("category", "categoría")):
            with patch.object(view, "st") as ui, patch.object(view, "render_dataframe") as grid:
                view.render_group("P1", fixture(), criterion, "Municipalidad X")
                self.assertIn(expected, ui.markdown.call_args_list[0].args[0])
                shown = grid.call_args.args[0]
                self.assertEqual(shown.columns[:2].tolist(), ["Procedimiento", "Razón de la relación"])
                self.assertIn("Razón de la relación", shown)
                self.assertEqual(shown["Institución"].tolist(), ["Municipalidad X"])
                self.assertIn(b"Raz", ui.download_button.call_args.args[1])
                self.assertIn("sin filtros globales" if criterion == "category" else "filtros globales",
                              ui.caption.call_args_list[0].args[0])

    def test_every_non_result_state_is_visible_without_a_false_supplier_zero(self):
        for state, widget, label in (
            (query.RelatedState.EMPTY, "info", "Sin procedimientos relacionados"),
            (query.RelatedState.UNIDENTIFIED, "warning", "Proveedor no identificado"),
            (query.RelatedState.INSUFFICIENT, "info", "Información insuficiente"),
            (query.RelatedState.ERROR, "error", "No se pudo consultar la información"),
        ):
            result = query.RelatedResult(fixture().iloc[:0], state, "Explicación verificable")
            with patch.object(view, "st") as ui, patch.object(view, "render_dataframe") as grid, \
                    patch.object(view, "related_procedure_result", return_value=result):
                view.render_group("P1", fixture(), "provider", "Municipalidad X")
                self.assertIn(label, getattr(ui, widget).call_args.args[0])
                grid.assert_not_called()
                ui.download_button.assert_not_called()
                self.assertNotIn("No hay otros procedimientos de este proveedor", str(ui.method_calls))

    def test_failed_relationship_source_and_query_exception_are_errors_not_empty_results(self):
        with patch.object(view, "st") as ui, patch.object(view, "related_procedure_result") as lookup, \
                self.assertLogs("related_procedures_view", level="ERROR"):
            view.render_group("P1", fixture(), "provider", "Municipalidad X", failed_sources=("adjudicatarios",))
            lookup.assert_not_called()
            ui.error.assert_called_once()
        with patch.object(view, "st") as ui, \
                patch.object(view, "related_procedure_result", side_effect=KeyError("missing")), \
                self.assertLogs("related_procedures_view", level="ERROR"):
            view.render_group("P1", fixture(), "category", "Municipalidad X")
            ui.error.assert_called_once()
            ui.info.assert_not_called()

    def test_preview_limit_never_limits_the_total_or_export(self):
        frame = pd.DataFrame({PROC: [f"P{i}" for i in range(32)], "cedulas_prov": [A] * 32})
        with patch.object(view, "st") as ui, patch.object(view, "render_dataframe") as grid:
            view.render_group("P0", frame, "provider", "Municipalidad X")
            self.assertEqual(len(grid.call_args.args[0]), 10)
            self.assertIn("31 procedimientos", ui.markdown.call_args.args[0])
            self.assertEqual(len(ui.download_button.call_args.args[1].decode("utf-8-sig").splitlines()), 32)


class RelatedAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from supplier_relationships import supplier_key
        raw = pd.read_parquet(APP.parent / "data" / "3014042058_adjudicatarios.parquet")
        cls.number = str(raw.loc[raw["cédula proveedor"].map(supplier_key).eq("3101047695"), PROC].iloc[0])
        cls.app = AppTest.from_file(str(APP), default_timeout=180)
        cls.app.query_params["institucion"] = "3014042058"
        cls.app.query_params["procedimiento"] = cls.number
        cls.app.session_state["_pending_saved_filters"] = {
            "institution": "Municipalidad de San José (3014042058)", "years": [2024, 2025],
            "categories": [], "procedure_types": [], "include_unknown": True,
        }
        cls.app.run()
        if cls.app.exception:
            raise AssertionError([e.message for e in cls.app.exception])

    def test_a_actual_groups_show_their_distinct_scope_and_row_reason(self):
        text = "\n".join(m.value for m in self.app.markdown)
        self.assertIn("Del mismo proveedor", text)
        self.assertIn("De la misma categoría", text)
        captions = "\n".join(c.value for c in self.app.caption)
        self.assertIn("Histórico institucional", captions)
        self.assertIn("3101047695", captions)
        groups = [d.value for d in self.app.dataframe if "Razón de la relación" in d.value]
        self.assertTrue(groups)
        provider = next(d for d in groups if "Identificación jurídica compartida" in d)
        self.assertTrue(provider["Razón de la relación"].str.startswith("Misma identificación jurídica:").all())
        self.assertEqual(self.app.session_state["dashboard_years"], [2024, 2025])

    def test_b_unidentified_supplier_does_not_hide_category_or_claim_no_other_procedures(self):
        lookup = view.related_procedure_result

        def unidentified(number, frame, criterion, allowed=None):
            if criterion == "provider":
                return query.RelatedResult(frame.iloc[:0], query.RelatedState.UNIDENTIFIED,
                                           "No existe una identificación jurídica recuperable.")
            return lookup(number, frame, criterion, allowed)

        with patch.object(view, "related_procedure_result", side_effect=unidentified):
            run_dashboard(self.app)
        self.assertEqual([e.message for e in self.app.exception], [])
        self.assertTrue(any("Proveedor no identificado" in e.value for e in self.app.warning))
        self.assertFalse(any("No hay otros procedimientos de este proveedor" in e.value for e in self.app.info))
        self.assertIn("De la misma categoría", "\n".join(m.value for m in self.app.markdown))
        self.assertEqual(self.app.session_state["dashboard_years"], [2024, 2025])


if __name__ == "__main__":
    unittest.main()
