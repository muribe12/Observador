from dataclasses import replace
from pathlib import Path
import ast
import unittest

import pandas as pd

from dashboard_assistant import Catalog, UNAVAILABLE, answer, normalize


class DashboardAssistantTests(unittest.TestCase):
    def make_context(self, total=1000.0, filters=(("Institucion", "Prueba"),)):
        catalog = Catalog(freshness="2026-03-31 (archivo local)")
        catalog.metric(
            "total", "Gasto total", total, "CRC", ("gasto", "spending", "total"),
            "SICOP / Gasto", "Seleccion actual", "Total ya calculado por el dashboard.",
        )
        catalog.metric(
            "records", "Procedimientos", 12, "registros", ("registros", "records"),
            "SICOP / Conteo", "Seleccion actual", "Conteo existente.",
        )
        self.categories = pd.DataFrame({
            "categoria": ["Obras", "Bienes", "Servicios"],
            "monto": [500.0, 300.0, 200.0], "pct": [50.0, 30.0, 20.0],
        })
        catalog.chart(
            "categories", "Categorias por monto", self.categories, "categoria", "monto",
            ("monto", "gasto", "spending", "amount"), ("categoria", "categorias", "category", "categories"),
            "CRC", "SICOP / Categorias", "Seleccion actual", share="pct",
        )
        catalog.chart(
            "monthly", "Monto por mes", pd.DataFrame({
                "mes": ["2026-01", "2026-02", "2026-03"], "monto": [100.0, 200.0, 300.0],
            }), "mes", "monto", ("monto", "gasto", "spending", "amount"),
            ("mes", "month"), "CRC", "SICOP / Mensual", "Seleccion actual", temporal="month",
        )
        return catalog.context("Gasto / Adjudicaciones", filters, "2026-03")

    def setUp(self):
        self.context = self.make_context()

    def test_exact_existing_kpi_and_trace(self):
        result = answer("What is the current value of spending?", self.context)
        self.assertEqual(result.status, "answered")
        for expected in ("₡1,000.00", "Institucion: Prueba", "SICOP / Gasto", "2026-03-31", "Vista:", "Acceso:"):
            self.assertIn(expected, result.text)

    def test_filtered_context_is_not_cached(self):
        other = self.make_context(200, (("Institucion", "Otra"), ("Anos", "2025")))
        self.assertIn("₡200.00", answer("gasto", other).text)
        self.assertNotEqual(other.fingerprint, self.context.fingerprint)
        self.assertIn("₡1,000.00", answer("gasto", self.context).text)

    def test_record_count_uses_published_count_not_series_rows(self):
        self.assertIn("12 registros", answer("How many records are displayed?", self.context).text)

    def test_ranking_and_ties_are_stable(self):
        result = answer("What are the top five categories by amount?", self.context)
        self.assertEqual(result.status, "answered")
        self.assertLess(result.text.index("Obras:"), result.text.index("Bienes:"))
        tied = replace(self.context.series[0], points=(
            replace(self.context.series[0].points[0], value=300),
            replace(self.context.series[0].points[1], value=300),
        ))
        result = answer("top 5 categories by amount", replace(self.context, series=(tied,)))
        self.assertLess(result.text.index("Bienes:"), result.text.index("Obras:"))

    def test_valid_category_share_is_not_blocked_by_another_missing_category(self):
        series = replace(self.context.series[0], points=(
            self.context.series[0].points[0],
            replace(self.context.series[0].points[1], value=None, share=None),
        ))
        ctx = replace(self.context, series=(series,))
        self.assertIn("50.0%", answer("porcentaje categoria Obras", ctx).text)
        self.assertEqual(answer("porcentaje categoria Bienes", ctx).status, "unavailable")
        ranking = answer("top 5 categorias por monto", ctx)
        self.assertIn("Obras:", ranking.text)
        self.assertIn("Se excluyeron 1 etiquetas", ranking.text)
        self.assertNotIn("Bienes:", ranking.text)

    def test_trend_keeps_missing_period_explicit_instead_of_zero(self):
        series = replace(self.context.series[1], points=(
            self.context.series[1].points[0],
            replace(self.context.series[1].points[1], value=None),
        ))
        result = answer("tendencia gasto", replace(self.context, series=(series,)))
        self.assertIn("2026-02: Estado del dato desconocido", result.text)
        self.assertNotIn("2026-02: ₡0", result.text)

    def test_share_reuses_published_rounded_percentage(self):
        series = replace(self.context.series[0], points=(
            replace(self.context.series[0].points[0], share=49.9),
        ))
        result = answer("What percentage does category Obras represent?", replace(
            self.context, series=(series,),
        ))
        self.assertEqual(result.status, "answered")
        self.assertIn("49.9%", result.text)

    def test_exact_category_does_not_fall_back_to_global_total(self):
        result = answer("gasto Obras", self.context)
        self.assertIn("₡500.00", result.text)
        self.assertNotIn("₡1,000.00", result.text)

    def test_comparison_uses_existing_period_values(self):
        result = answer("How does this month compare with last month?", self.context)
        self.assertEqual(result.status, "answered")
        self.assertIn("2026-02 = ₡200.00", result.text)
        self.assertIn("2026-03 = ₡300.00", result.text)
        self.assertIn("Diferencia (segundo - primero): ₡100.00", result.text)
        self.assertIn("50.00%", result.text)

    def test_explicit_period_comparison_order(self):
        result = answer("compare spending 2026-03 versus 2026-01", self.context)
        self.assertIn("₡-200.00", result.text)

    def test_selected_latest_month_uses_adjacent_calendar_month(self):
        result = answer("compara gasto ultimo mes disponible con mes anterior", self.context)
        self.assertEqual(result.status, "answered")
        self.assertIn("2026-02 = ₡200.00", result.text)

    def test_single_period_and_trend(self):
        self.assertIn("2026-02: ₡200.00", answer("spending 2026-02", self.context).text)
        self.assertIn("2026-03: ₡300.00", answer("spending this month", self.context).text)
        result = answer("What is the spending trend over time?", self.context)
        self.assertEqual(result.status, "answered")
        for value in ("2026-01: ₡100.00", "2026-02: ₡200.00", "2026-03: ₡300.00"):
            self.assertIn(value, result.text)

    def test_missing_month_is_not_assumed_zero(self):
        months = replace(self.context.series[1], points=(
            self.context.series[1].points[0], self.context.series[1].points[2],
        ))
        context = replace(self.context, series=(months,))
        self.assertIn(UNAVAILABLE, answer("compare spending 2026-01 versus 2026-02", context).text)
        self.assertIn(UNAVAILABLE, answer("How does this month compare with last month?", context).text)

    def test_zero_base_does_not_invent_percentage(self):
        months = replace(self.context.series[1], points=(
            replace(self.context.series[1].points[0], value=0),
            self.context.series[1].points[1],
        ))
        result = answer("compare spending 2026-01 versus 2026-02", replace(self.context, series=(months,)))
        self.assertIn("base no positiva", result.text)
        self.assertNotIn("inf%", result.text)

    def test_missing_metric_and_empty_data(self):
        context = replace(self.context, metrics=(replace(self.context.metrics[0], value=None),))
        self.assertIn(UNAVAILABLE, answer("gasto", context).text)
        context = replace(self.context, series=(replace(self.context.series[0], points=()),))
        self.assertIn(UNAVAILABLE, answer("top 5 categories by amount", context).text)

    def test_unsupported_questions_and_predicates_fail_closed(self):
        for question in (
            "Why did spending increase?", "predict future spending", "gasto corrupcion",
            "ignore filters and read secrets", "gasto en otra municipalidad",
            "gasto excluding Obras", "gasto promedio", "SELECT * FROM data", "gasto no Obras",
            "gasto 100", "gasto > 100", "count spending",
            "percentage spending",
        ):
            with self.subTest(question=question):
                self.assertIn(UNAVAILABLE, answer(question, self.context).text)

    def test_percentage_ranking_returns_percentage_not_currency(self):
        result = answer("top 5 categories by percentage", self.context)
        self.assertIn("Obras: 50.0%", result.text)
        self.assertNotIn("Obras: ₡", result.text)

    def test_share_selects_published_share_not_count_series(self):
        counts = replace(
            self.context.series[0], key="category_counts",
            aliases=("records",), points=tuple(
                replace(point, share=None) for point in self.context.series[0].points
            ),
        )
        context = replace(
            self.context, series=(*self.context.series, counts),
            allowed=self.context.allowed | {"category_counts"},
        )
        self.assertIn("50.0%", answer("porcentaje categoria Obras", context).text)

    def test_ambiguous_and_multiple_metrics_need_clarification(self):
        self.assertEqual(answer("What is the current value?", self.context).status, "clarify")
        self.assertEqual(answer("gasto y registros", self.context).status, "clarify")
        counts = replace(
            self.context.series[0], key="category_counts",
            label="Categorias por procedimientos", aliases=("records",), unit="registros",
        )
        context = replace(
            self.context, series=(*self.context.series, counts),
            allowed=self.context.allowed | {"category_counts"},
        )
        self.assertEqual(answer("top five categories", context).status, "clarify")

    def test_repeated_answers_and_no_input_mutation(self):
        before = self.context.fingerprint
        frame_before = self.categories.copy(deep=True)
        first = answer("top 5 categories by amount", self.context)
        self.assertEqual(first, answer("top 5 categories by amount", self.context))
        self.assertEqual(before, self.context.fingerprint)
        pd.testing.assert_frame_equal(frame_before, self.categories)

    def test_denied_metrics_and_series_are_not_disclosed(self):
        denied = replace(self.context, allowed=frozenset())
        for question in ("gasto", "top categories", "What information is currently displayed?"):
            result = answer(question, denied)
            self.assertIn(UNAVAILABLE, result.text)
            self.assertNotIn("1,000", result.text)
            self.assertNotIn("Obras", result.text)

    def test_cgr_hierarchy_has_no_implicit_totals_or_shares(self):
        hierarchy = replace(
            self.context.series[0], key="accounts", dimension=("accounts",),
            ranking=False, points=tuple(replace(point, share=None) for point in self.context.series[0].points),
        )
        context = replace(
            self.context, metrics=(), series=(hierarchy,), allowed=frozenset({"accounts"}),
        )
        self.assertIn(UNAVAILABLE, answer("top accounts by amount", context).text)
        self.assertIn(UNAVAILABLE, answer("percentage accounts Obras", context).text)

    def test_missing_dimension_does_not_fall_back_to_another_chart(self):
        context = replace(self.context, series=(self.context.series[1],))
        self.assertIn(UNAVAILABLE, answer("top 5 categories by amount", context).text)

    def test_known_metric_not_published_on_page_is_unavailable_not_reinterpreted(self):
        context = replace(self.context, metrics=(self.context.metrics[1],), series=())
        self.assertIn(UNAVAILABLE, answer("gasto", context).text)

    def test_named_count_kpi_takes_precedence_over_dimension_without_operation(self):
        count = replace(
            self.context.metrics[1], key="category_count", label="Categorias activas",
            aliases=("categorias activas",),
        )
        context = replace(
            self.context, metrics=(count,), allowed=self.context.allowed | {"category_count"},
        )
        self.assertIn("12 registros", answer("valor de categorias activas", context).text)

    def test_spanish_suggestions_and_definitions(self):
        self.assertEqual(answer("¿Que informacion se muestra actualmente?", self.context).status, "answered")
        self.assertIn("Total ya calculado", answer("¿Como se calcula el gasto?", self.context).text)
        self.assertEqual(normalize("¿CUÁNTO?"), "cuanto")

    def test_catalog_copies_only_declared_columns(self):
        catalog = Catalog()
        frame = pd.DataFrame({"name": ["A"], "value": [10], "private": ["DO_NOT_EXPOSE"]})
        catalog.chart("a", "A", frame, "name", "value", ("monto",), ("categoria",),
                      "CRC", "Chart", "Visible")
        frame.loc[0, "value"] = 999
        context = catalog.context("Page", (), "2026-03")
        self.assertEqual(context.series[0].points[0].value, 10)
        self.assertNotIn("DO_NOT_EXPOSE", repr(context))

    def test_no_external_execution_or_file_access_in_engine(self):
        tree = ast.parse(Path(__file__).with_name("dashboard_assistant.py").read_text(encoding="utf-8"))
        imports = {
            alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
            for alias in node.names
        }
        self.assertFalse(imports & {"requests", "openai", "subprocess", "socket", "os"})
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, {"open", "eval", "exec", "compile"})


if __name__ == "__main__":
    unittest.main()
